"""Cancellation-risk models, time-based validation and evaluation metrics.

Validation design
- Hold-out test: arrivals from `config.TEST_START` onwards (later period than all training rows).
- Model selection: forward-chaining cross-validation inside the training period (each fold trains
  on all earlier arrivals and validates on the next calendar quarter).
- Identical duplicate rows share an arrival date, so they never straddle a train/validation
  boundary; this is asserted in the tests.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (average_precision_score, brier_score_loss, log_loss,
                             roc_auc_score)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder, StandardScaler

from . import config
from .features import check_no_leakage

MIN_CATEGORY_FREQUENCY = 200  # categories rarer than this in training are pooled
CV_QUARTERS = ["2016Q1", "2016Q2", "2016Q3", "2016Q4"]


# --------------------------------------------------------------------------------------------
# Splits
# --------------------------------------------------------------------------------------------
def time_split(df: pd.DataFrame, test_start: str = config.TEST_START):
    is_test = df["arrival_date"] >= pd.Timestamp(test_start)
    return df.loc[~is_test].copy(), df.loc[is_test].copy()


def forward_chaining_folds(train: pd.DataFrame, quarters=CV_QUARTERS):
    """Yield (quarter, train_index, validation_index) with training = all earlier arrivals."""
    q = train["arrival_date"].dt.to_period("Q").astype(str)
    for quarter in quarters:
        start = pd.Period(quarter).start_time
        tr = train.index[train["arrival_date"] < start]
        va = train.index[q == quarter]
        yield quarter, tr, va


# --------------------------------------------------------------------------------------------
# Models
# --------------------------------------------------------------------------------------------
def make_preprocessor(numeric, categorical) -> ColumnTransformer:
    check_no_leakage(numeric, categorical)
    num = Pipeline([("impute", SimpleImputer(strategy="median")), ("scale", StandardScaler())])
    cat = OneHotEncoder(handle_unknown="infrequent_if_exist",
                        min_frequency=MIN_CATEGORY_FREQUENCY, sparse_output=False)
    return ColumnTransformer([("num", num, list(numeric)), ("cat", cat, list(categorical))])


def make_logistic(numeric, categorical, C: float = 1.0) -> Pipeline:
    return Pipeline([
        ("prep", make_preprocessor(numeric, categorical)),
        ("model", LogisticRegression(C=C, max_iter=5000)),
    ])


def make_gradient_boosting(numeric, categorical) -> Pipeline:
    check_no_leakage(numeric, categorical)
    cat = OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1,
                         encoded_missing_value=-1, min_frequency=MIN_CATEGORY_FREQUENCY)
    prep = ColumnTransformer([("num", "passthrough", list(numeric)),
                              ("cat", cat, list(categorical))])
    is_cat = [False] * len(numeric) + [True] * len(categorical)
    model = HistGradientBoostingClassifier(categorical_features=is_cat, learning_rate=0.1,
                                           max_iter=300, max_leaf_nodes=31,
                                           early_stopping=False, random_state=config.SEED)
    return Pipeline([("prep", prep), ("model", model)])


class MajorityBaseline:
    """Predicts the training cancellation rate for every booking (no ranking ability)."""

    def fit(self, X, y):
        self.rate_ = float(np.mean(y))
        return self

    def predict_proba(self, X):
        p = np.full(len(X), self.rate_)
        return np.column_stack([1 - p, p])


class RateLookupBaseline:
    """A rule a revenue analyst could keep in a spreadsheet: the historical cancellation rate of
    each hotel x deposit type x lead-time band cell, shrunk towards the hotel rate when a cell is
    small (pseudo-count `prior_weight`)."""

    def __init__(self, keys=("hotel", "deposit_type", "lead_time_band"), prior_weight: float = 50):
        self.keys = list(keys)
        self.prior_weight = prior_weight

    def fit(self, X: pd.DataFrame, y):
        d = X[self.keys].copy()
        d["y"] = np.asarray(y)
        self.global_ = d["y"].mean()
        self.hotel_ = d.groupby("hotel")["y"].mean()
        cells = d.groupby(self.keys, observed=True)["y"].agg(["sum", "count"]).reset_index()
        prior = cells["hotel"].map(self.hotel_)
        cells["rate"] = (cells["sum"] + self.prior_weight * prior) / (cells["count"]
                                                                      + self.prior_weight)
        self.table_ = cells
        return self

    def predict_proba(self, X: pd.DataFrame):
        d = X[self.keys].copy()
        d["lead_time_band"] = d["lead_time_band"].astype(str)
        table = self.table_.copy()
        table["lead_time_band"] = table["lead_time_band"].astype(str)
        merged = d.merge(table[self.keys + ["rate"]], on=self.keys, how="left")
        p = merged["rate"].fillna(d["hotel"].map(self.hotel_)).fillna(self.global_).to_numpy()
        return np.column_stack([1 - p, p])


# --------------------------------------------------------------------------------------------
# Metrics
# --------------------------------------------------------------------------------------------
def evaluate(y, p) -> dict:
    y = np.asarray(y)
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    return {
        "n": len(y), "observed_rate": float(y.mean()), "mean_predicted": float(p.mean()),
        "roc_auc": float(roc_auc_score(y, p)) if len(np.unique(y)) > 1 else np.nan,
        "pr_auc": float(average_precision_score(y, p)),
        "brier": float(brier_score_loss(y, p)),
        "log_loss": float(log_loss(y, p)),
    }


def cluster_bootstrap_ci(y, p, clusters, metric=roc_auc_score, n_boot: int = 300,
                         seed: int = config.SEED) -> tuple[float, float]:
    """Percentile interval for a metric, resampling whole booking batches with replacement.
    Implemented with frequency weights (each row weighted by how often its batch was drawn)."""
    y, p = np.asarray(y), np.asarray(p)
    codes, uniques = pd.factorize(np.asarray(clusters))
    g = len(uniques)
    rng = np.random.default_rng(seed)
    values = []
    for _ in range(n_boot):
        weights = np.bincount(rng.integers(0, g, g), minlength=g)[codes]
        keep = weights > 0
        values.append(metric(y[keep], p[keep], sample_weight=weights[keep]))
    return float(np.percentile(values, 2.5)), float(np.percentile(values, 97.5))


def cluster_bootstrap_difference(y, p_a, p_b, clusters, metric=roc_auc_score,
                                 n_boot: int = 300, seed: int = config.SEED) -> dict:
    """Paired cluster bootstrap of metric(p_a) - metric(p_b) on the same resampled batches.
    Used to put an interval on what the interpretable model gives up against the benchmark."""
    y, p_a, p_b = np.asarray(y), np.asarray(p_a), np.asarray(p_b)
    codes, uniques = pd.factorize(np.asarray(clusters))
    g = len(uniques)
    rng = np.random.default_rng(seed)
    diffs = []
    for _ in range(n_boot):
        weights = np.bincount(rng.integers(0, g, g), minlength=g)[codes]
        keep = weights > 0
        diffs.append(metric(y[keep], p_a[keep], sample_weight=weights[keep])
                     - metric(y[keep], p_b[keep], sample_weight=weights[keep]))
    return {"difference": float(metric(y, p_a) - metric(y, p_b)),
            "ci_low": float(np.percentile(diffs, 2.5)),
            "ci_high": float(np.percentile(diffs, 97.5))}


def calibration_table(y, p, n_bins: int = 10) -> pd.DataFrame:
    d = pd.DataFrame({"y": np.asarray(y), "p": np.asarray(p)})
    d["bin"] = pd.cut(d["p"], np.linspace(0, 1, n_bins + 1), include_lowest=True)
    out = d.groupby("bin", observed=True).agg(bookings=("y", "size"), mean_predicted=("p", "mean"),
                                              observed_rate=("y", "mean")).reset_index()
    out["bin"] = out["bin"].astype(str)
    return out


def threshold_from_costs(cost_false_positive: float, cost_false_negative: float) -> float:
    """Flag a booking when expected cost of not acting exceeds the cost of acting:
    p * C_FN > (1 - p) * C_FP  <=>  p > C_FP / (C_FP + C_FN)."""
    return cost_false_positive / (cost_false_positive + cost_false_negative)


def confusion_at(y, p, threshold: float) -> dict:
    y = np.asarray(y).astype(int)
    flag = np.asarray(p) >= threshold
    tp = int(np.sum(flag & (y == 1)))
    fp = int(np.sum(flag & (y == 0)))
    fn = int(np.sum(~flag & (y == 1)))
    tn = int(np.sum(~flag & (y == 0)))
    return {"threshold": threshold, "tp": tp, "fp": fp, "fn": fn, "tn": tn,
            "flagged_share": (tp + fp) / len(y),
            "precision": tp / (tp + fp) if tp + fp else np.nan,
            "recall": tp / (tp + fn) if tp + fn else np.nan,
            "specificity": tn / (tn + fp) if tn + fp else np.nan}


def capture_table(y, p, value=None, fractions=(0.05, 0.1, 0.2, 0.3, 0.4, 0.5)) -> pd.DataFrame:
    """If the team can only act on the top x% riskiest bookings, what do they catch?"""
    y = np.asarray(y).astype(int)
    order = np.argsort(-np.asarray(p), kind="stable")
    value = np.zeros(len(y)) if value is None else np.nan_to_num(np.asarray(value, dtype=float))
    rows = []
    for f in fractions:
        top = order[: int(round(f * len(y)))]
        rows.append({
            "top_share": f, "bookings": len(top), "precision": y[top].mean(),
            "cancellations_captured": y[top].sum() / y.sum(),
            "revenue_at_risk_captured": (value[top] * y[top]).sum() / (value * y).sum()
            if (value * y).sum() > 0 else np.nan,
            "lift": y[top].mean() / y.mean(),
        })
    return pd.DataFrame(rows)


def logistic_weights(pipe: Pipeline) -> pd.DataFrame:
    """Coefficients of a fitted logistic pipeline on the standardised/one-hot scale."""
    names = pipe.named_steps["prep"].get_feature_names_out()
    coef = pipe.named_steps["model"].coef_.ravel()
    out = pd.DataFrame({"feature": names, "coefficient": coef})
    out["odds_multiplier"] = np.exp(out["coefficient"])
    return out.reindex(out["coefficient"].abs().sort_values(ascending=False).index)
