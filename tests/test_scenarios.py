"""Scenario arithmetic checked on hand-calculable examples."""
import numpy as np
import pandas as pd
import pytest

from hotel_cancellation import scenarios


def test_intervention_value_by_hand():
    y = np.array([1, 1, 0, 0])
    p = np.array([0.9, 0.4, 0.8, 0.1])
    value = np.array([100.0, 200.0, 300.0, 400.0])
    eligible = np.array([True, True, True, False])
    r = scenarios.intervention_value(y, p, value, eligible, threshold=0.5, effectiveness=0.2,
                                     adverse_rate=0.1, contact_cost=5.0, resale_rate=0.5)
    # flagged: rows 0 (cancels, 100) and 2 (stays, 300)
    assert r["flagged"] == 2 and r["true_positives"] == 1 and r["false_positives"] == 1
    assert r["retained"] == pytest.approx(0.2 * 0.5 * 100)
    assert r["adverse"] == pytest.approx(0.1 * 0.5 * 300)
    assert r["contact_cost"] == pytest.approx(10)
    assert r["net_value"] == pytest.approx(10 - 15 - 10)
    assert r["recall"] == pytest.approx(0.5)
    assert r["break_even_effectiveness"] == pytest.approx((15 + 10) / 50)


def test_late_release_frame():
    df = pd.DataFrame({
        "lead_time": [30, 30, 30, 3, 30],
        "reservation_status": ["Canceled", "Canceled", "No-Show", "Canceled", "Check-Out"],
        "days_cancelled_before_arrival": [20, 2, np.nan, 1, np.nan],
    })
    active = scenarios.late_release_frame(df, window=7)
    # row 0 cancelled 20 days out (not active), row 3 booked 3 days out (not active)
    assert list(active.index) == [1, 2, 4]
    assert list(active["late_release"]) == [1, 1, 0]


def test_expand_to_nights_and_buffer():
    df = pd.DataFrame({"hotel": ["H", "H"], "arrival_date": pd.to_datetime(["2017-01-01", "2017-01-02"]),
                       "total_nights": [2, 1], "score": [0.5, 0.5], "late": [1, 0]})
    nights = scenarios.expand_to_nights(df, "score", "late")
    assert len(nights) == 2
    assert nights["active_room_nights"].tolist() == [1, 2]
    assert nights["actual_releases"].tolist() == [1, 1]
    out = scenarios.buffer_outcomes(nights, "expected_releases", [2.0])
    # buffers floor(2 * 0.5) = 1 and floor(2 * 1.0) = 2; releases 1 and 1
    assert out.loc[0, "recovered_room_nights"] == 2
    assert out.loc[0, "walked_room_nights"] == 1
