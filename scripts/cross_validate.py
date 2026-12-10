"""Independent re-computation of the headline numbers (cross-tool validation).

1. SQL: data/raw/hotels.csv is loaded into an in-memory SQLite database with Python's csv module
   (no pandas) and the queries in sql/cross_validation.sql recompute cancellation rates, booked
   revenue at risk, timing shares, the Non Refund rate and lead-time rates.
2. numpy/scipy: model metrics (ROC-AUC, PR-AUC, Brier score, top-20% capture, confusion matrix)
   are re-scored from the saved test predictions without scikit-learn.

Every comparison is written to results/cross_validation.csv; the script exits with an error if
any check fails. Usage: python scripts/cross_validate.py
"""
from __future__ import annotations

import csv
import gzip
import sqlite3
import sys
from pathlib import Path

import numpy as np
from scipy.stats import rankdata

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "hotels.csv"
SQL = ROOT / "sql" / "cross_validation.sql"
RESULTS = ROOT / "results"


# ------------------------------------------------------------------------------------------------
# Helpers
# ------------------------------------------------------------------------------------------------
def read_csv(path: Path) -> list[dict]:
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def pick(rows: list[dict], **where) -> dict:
    hits = [r for r in rows if all(r[k] == v for k, v in where.items())]
    if len(hits) != 1:
        raise LookupError(f"{len(hits)} rows match {where}")
    return hits[0]


def load_queries() -> dict[str, str]:
    queries, name, buf = {}, None, []
    for line in SQL.read_text(encoding="utf-8").splitlines():
        if line.startswith("-- name:"):
            if name:
                queries[name] = "\n".join(buf)
            name, buf = line.split(":", 1)[1].strip(), []
        elif name:
            buf.append(line)
    queries[name] = "\n".join(buf)
    return queries


CHECKS: list[dict] = []


def check(name: str, method: str, pipeline: float, independent: float, tol: float) -> None:
    diff = abs(float(pipeline) - float(independent))
    scale = max(1.0, abs(float(pipeline))) if tol < 1e-3 else 1.0
    CHECKS.append({"check": name, "method": method, "pipeline_value": float(pipeline),
                   "independent_value": float(independent), "abs_difference": diff,
                   "tolerance": tol, "pass": diff <= tol * scale})


# ------------------------------------------------------------------------------------------------
# 1. SQL re-computation
# ------------------------------------------------------------------------------------------------
def sql_checks() -> None:
    with open(RAW, newline="", encoding="utf-8") as handle:
        reader = csv.reader(handle)
        header = next(reader)
        rows = list(reader)
    con = sqlite3.connect(":memory:")
    con.execute(f"CREATE TABLE bookings ({', '.join(f'{c} TEXT' for c in header)})")
    con.executemany(f"INSERT INTO bookings VALUES ({', '.join('?' * len(header))})", rows)
    q = load_queries()
    con.executescript(q["create_view"])

    def run(name):
        cur = con.execute(q[name])
        cols = [c[0] for c in cur.description]
        return [dict(zip(cols, r)) for r in cur.fetchall()]

    sql_method = "SQLite query on raw CSV"
    pipe_rates = read_csv(RESULTS / "q1_rates_by_hotel.csv")
    for basis, query in [("all rows", "rates_by_hotel"), ("de-duplicated", "rates_by_hotel_dedup")]:
        for r in run(query):
            p = pick(pipe_rates, hotel=r["hotel"], basis=basis)
            check(f"Bookings, {r['hotel']} ({basis})", sql_method, float(p["bookings"]), r["bookings"], 0)
            check(f"Cancellation rate, {r['hotel']} ({basis})", sql_method, float(p["rate"]), r["rate"], 1e-6)

    pipe_rev = read_csv(RESULTS / "q1_revenue_at_risk.csv")
    for r in run("revenue_at_risk_latest"):
        p = pick(pipe_rev, hotel=r["hotel"], basis="all rows", period_12m="Sep 2016-Aug 2017")
        check(f"Booked revenue Sep 2016-Aug 2017, {r['hotel']}", sql_method, float(p["booked_revenue"]),
              r["booked_revenue"], 1e-6)
        check(f"Revenue at risk Sep 2016-Aug 2017, {r['hotel']}", sql_method, float(p["revenue_at_risk"]),
              r["revenue_at_risk"], 1e-6)
        check(f"Share of revenue at risk Sep 2016-Aug 2017, {r['hotel']}", sql_method,
              float(p["share_at_risk"]), r["share_at_risk"], 1e-6)
    r = run("revenue_at_risk_latest_dedup")[0]
    p = pick(pipe_rev, hotel="Both hotels", basis="de-duplicated", period_12m="Sep 2016-Aug 2017")
    check("Revenue at risk Sep 2016-Aug 2017, both hotels (de-duplicated)", sql_method,
          float(p["revenue_at_risk"]), r["revenue_at_risk"], 1e-6)

    pipe_timing = read_csv(RESULTS / "q1_revenue_by_timing.csv")
    for r in run("revenue_by_timing_latest"):
        p = pick(pipe_timing, hotel="Both hotels", cancel_timing=r["cancel_timing"])
        check(f"Share of revenue at risk released {r['cancel_timing']}", sql_method,
              float(p["share_of_hotel_at_risk"]), r["share_of_hotel_at_risk"], 1e-6)

    pipe_nr = {row["measure"]: row for row in read_csv(RESULTS / "q2_non_refund_profile.csv")}
    for r in run("non_refund"):
        check(f"Bookings, deposit type {r['deposit_type']}", sql_method,
              float(pipe_nr["bookings"][r["deposit_type"]]), r["bookings"], 0)
        check(f"Cancellation rate, deposit type {r['deposit_type']}", sql_method,
              float(pipe_nr["cancellation_rate"][r["deposit_type"]]), r["cancellation_rate"], 1e-6)

    pipe_lead = read_csv(RESULTS / "q2_rates_by_lead_time.csv")
    for r in run("lead_time_rates"):
        p = pick(pipe_lead, hotel=r["hotel"], lead_time_band=r["lead_time_band"])
        check(f"Cancellation rate, {r['hotel']}, lead time {r['lead_time_band']} days", sql_method,
              float(p["rate"]), r["rate"], 1e-6)
    con.close()


# ------------------------------------------------------------------------------------------------
# 2. Model metrics re-scored with numpy/scipy (no scikit-learn)
# ------------------------------------------------------------------------------------------------
def auc_rank(y: np.ndarray, p: np.ndarray) -> float:
    """ROC-AUC as the Mann-Whitney probability that a cancelled booking outranks a kept one."""
    ranks = rankdata(p)
    n1, n0 = y.sum(), len(y) - y.sum()
    return float((ranks[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def average_precision(y: np.ndarray, p: np.ndarray) -> float:
    """Step-wise area under the precision-recall curve, one step per distinct score."""
    order = np.argsort(-p, kind="mergesort")
    y_sorted, p_sorted = y[order], p[order]
    last_of_tie = np.r_[np.diff(p_sorted) != 0, True]
    tp = np.cumsum(y_sorted)[last_of_tie]
    n_flagged = np.arange(1, len(y) + 1)[last_of_tie]
    precision = tp / n_flagged
    recall = tp / y.sum()
    return float(np.sum(np.diff(np.r_[0.0, recall]) * precision))


def model_checks() -> None:
    preds = read_csv(RESULTS / "q3_test_predictions.csv.gz")
    y = np.array([int(r["is_canceled"]) for r in preds])
    metrics = read_csv(RESULTS / "q3_test_metrics.csv")
    method = "numpy/scipy re-scoring of saved predictions"
    for col, model in [("p_logistic", "logistic (main)"), ("p_gradient_boosting", "gradient boosting"),
                       ("p_rule", "rate lookup rule")]:
        p = np.array([float(r[col]) for r in preds])
        m = pick(metrics, model=model)
        # Predictions are stored rounded to 6 decimals, hence the 1e-4 tolerance on the metrics.
        check(f"ROC-AUC, {model}", method, float(m["roc_auc"]), auc_rank(y, p), 1e-4)
        check(f"PR-AUC, {model}", method, float(m["pr_auc"]), average_precision(y, p), 1e-4)
        check(f"Brier score, {model}", method, float(m["brier"]), float(np.mean((p - y) ** 2)), 1e-4)

    p = np.array([float(r["p_logistic"]) for r in preds])
    capture = pick(read_csv(RESULTS / "q3_capture.csv"), model="logistic (main)", top_share="0.2")
    top = np.argsort(-p, kind="stable")[: int(round(0.2 * len(y)))]
    check("Share of cancellations in the top 20% of scores", method,
          float(capture["cancellations_captured"]), y[top].sum() / y.sum(), 1e-3)
    conf = pick(read_csv(RESULTS / "q3_confusion_at_threshold.csv"), subset="Both hotels")
    flag = p >= float(conf["threshold"])
    for key, value in [("tp", np.sum(flag & (y == 1))), ("fp", np.sum(flag & (y == 0))),
                       ("fn", np.sum(~flag & (y == 1))), ("tn", np.sum(~flag & (y == 0)))]:
        check(f"Confusion matrix {key.upper()} at threshold {float(conf['threshold']):.3f}", method,
              float(conf[key]), float(value), 5)


def main() -> None:
    sql_checks()
    model_checks()
    out = RESULTS / "cross_validation.csv"
    with open(out, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(CHECKS[0]))
        writer.writeheader()
        for row in CHECKS:
            writer.writerow({k: (f"{v:.10g}" if isinstance(v, float) else v) for k, v in row.items()})
    failed = [c for c in CHECKS if not c["pass"]]
    print(f"{len(CHECKS)} independent checks, {len(failed)} failed -> {out.relative_to(ROOT)}")
    for c in failed:
        print(f"  FAIL {c['check']}: pipeline {c['pipeline_value']} vs independent {c['independent_value']}")
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
