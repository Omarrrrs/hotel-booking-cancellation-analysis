"""Leakage controls, split design and evaluation outputs of the cancellation model."""
import numpy as np
import pandas as pd
import pytest
from sklearn.metrics import average_precision_score, roc_auc_score

from hotel_cancellation import config, features, modelling

RESULTS = config.RESULTS


def test_no_feature_set_uses_outcome_or_checkin_columns():
    for numeric, categorical in features.FEATURE_SETS.values():
        used = set(numeric) | set(categorical)
        assert not used & {"reservation_status", "reservation_status_date", "assigned_room_type",
                           "is_canceled", "is_no_show", "days_cancelled_before_arrival"}
    with pytest.raises(ValueError):
        features.check_no_leakage(["lead_time_log"], ["reservation_status"])


def test_main_model_excludes_post_booking_fields_and_country():
    numeric, categorical = features.FEATURE_SETS["core"]
    for col in ["booking_changes", "days_in_waiting_list_log", "required_car_parking_spaces",
                "total_of_special_requests", "country"]:
        assert col not in numeric + categorical


def test_time_split_is_strictly_ordered():
    df = pd.DataFrame({"arrival_date": pd.date_range("2016-12-25", "2017-01-05")})
    train, test = modelling.time_split(df)
    assert train["arrival_date"].max() < pd.Timestamp(config.TEST_START) <= test["arrival_date"].min()
    assert len(train) + len(test) == len(df)


def test_forward_chaining_folds_never_look_ahead():
    df = pd.DataFrame({"arrival_date": pd.date_range("2015-07-01", "2016-12-31")})
    for _, tr, va in modelling.forward_chaining_folds(df):
        assert df.loc[tr, "arrival_date"].max() < df.loc[va, "arrival_date"].min()


def test_confusion_and_capture_on_toy_data():
    y = np.array([1, 0, 1, 0, 0])
    p = np.array([0.9, 0.8, 0.3, 0.2, 0.1])
    c = modelling.confusion_at(y, p, 0.5)
    assert (c["tp"], c["fp"], c["fn"], c["tn"]) == (1, 1, 1, 2)
    cap = modelling.capture_table(y, p, fractions=(0.4,))
    assert cap.loc[0, "cancellations_captured"] == pytest.approx(0.5)


def test_saved_predictions_are_test_period_and_reproduce_metrics():
    pred = pd.read_csv(RESULTS / "q3_test_predictions.csv.gz", parse_dates=["arrival_date"])
    assert pred["arrival_date"].min() >= pd.Timestamp(config.TEST_START)
    assert len(pred) == 40_687
    metrics = pd.read_csv(RESULTS / "q3_test_metrics.csv").set_index("model")
    for col, model in [("p_logistic", "logistic (main)"), ("p_gradient_boosting", "gradient boosting")]:
        assert roc_auc_score(pred["is_canceled"], pred[col]) == pytest.approx(metrics.loc[model, "roc_auc"], abs=1e-4)
        assert average_precision_score(pred["is_canceled"], pred[col]) == pytest.approx(metrics.loc[model, "pr_auc"], abs=1e-4)


def test_main_model_beats_baselines_and_leaky_variants_are_flagged():
    m = pd.read_csv(RESULTS / "q3_test_metrics.csv").set_index("model")
    assert m.loc["logistic (main)", "roc_auc"] > m.loc["rate lookup rule", "roc_auc"] > 0.5
    assert m.loc["logistic (main)", "brier"] < m.loc["majority", "brier"]
    assert not m.loc["logistic + post-booking fields", "usable_at_booking_time"]
    assert not m.loc["logistic + country", "usable_at_booking_time"]
