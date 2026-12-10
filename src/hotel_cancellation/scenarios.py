"""Policy scenarios built on model scores. Every parameter here is an explicit, labelled
ASSUMPTION, not a measured effect; outputs are scenario values, not forecasts of savings.

Scenario A - targeted reconfirmation / deposit request
    Bookings without a deposit whose predicted risk is above a threshold receive a reconfirmation
    request with a deposit option. Value (in booked-revenue units):
        retained = effectiveness x (1 - resale_rate) x booked revenue of flagged bookings that
                   would have cancelled
        adverse  = adverse_rate x (1 - resale_rate) x booked revenue of flagged bookings that
                   would have stayed (guests put off by the request)
        cost     = contact_cost x number of flagged bookings
        net      = retained - adverse - cost
    resale_rate is the share of a released room's revenue the hotel would have recovered anyway by
    reselling it; preventing such a cancellation is worth only the unrecovered part.

Scenario B - overbooking buffer for late cancellations and no-shows
    Seven days before arrival, the bookings still active are scored for the risk of a late
    cancellation (within 7 days of arrival) or a no-show. For every hotel-night, a buffer of
    floor(alpha x expected late releases) rooms is sold on top of capacity. Upper-bound
    assumptions: the hotel is full that night and the extra rooms can be sold.
        recovered room-nights = min(buffer, actual late releases)
        walked room-nights    = max(0, buffer - actual late releases)
"""
from __future__ import annotations

import numpy as np
import pandas as pd

LATE_WINDOW_DAYS = 7


# --------------------------------------------------------------------------------------------
# Scenario A
# --------------------------------------------------------------------------------------------
def intervention_value(y, p, value, eligible, threshold: float, effectiveness: float,
                       adverse_rate: float, contact_cost: float, resale_rate: float = 0.0) -> dict:
    y = np.asarray(y).astype(int)
    value = np.nan_to_num(np.asarray(value, dtype=float))
    eligible = np.asarray(eligible, dtype=bool)
    flag = eligible & (np.asarray(p) >= threshold)
    tp, fp = flag & (y == 1), flag & (y == 0)
    eligible_cancels = eligible & (y == 1)
    unrecovered = 1.0 - resale_rate
    at_risk_tp = value[tp].sum()
    retained = effectiveness * unrecovered * at_risk_tp
    adverse = adverse_rate * unrecovered * value[fp].sum()
    cost = contact_cost * flag.sum()
    exposure = unrecovered * at_risk_tp
    return {
        "threshold": threshold, "flagged": int(flag.sum()),
        "flagged_share_of_eligible": flag.sum() / max(int(eligible.sum()), 1),
        "true_positives": int(tp.sum()), "false_positives": int(fp.sum()),
        "precision": tp.sum() / flag.sum() if flag.sum() else np.nan,
        "recall": tp.sum() / eligible_cancels.sum() if eligible_cancels.sum() else np.nan,
        "revenue_at_risk_flagged": at_risk_tp,
        "retained": retained, "adverse": adverse, "contact_cost": cost,
        "net_value": retained - adverse - cost,
        "break_even_effectiveness": (adverse + cost) / exposure if exposure else np.nan,
    }


def threshold_sweep(y, p, value, eligible, thresholds, **assumptions) -> pd.DataFrame:
    return pd.DataFrame([intervention_value(y, p, value, eligible, t, **assumptions)
                         for t in thresholds])


# --------------------------------------------------------------------------------------------
# Scenario B
# --------------------------------------------------------------------------------------------
def late_release_frame(df: pd.DataFrame, window: int = LATE_WINDOW_DAYS) -> pd.DataFrame:
    """Bookings still active `window` days before arrival, with the late-release outcome.

    Active = booked more than `window` days ahead and not cancelled more than `window` days
    before arrival. Late release = cancelled within `window` days of arrival, or a no-show.
    reservation_status_date is used only to define who is active and the outcome, never as a
    model feature.
    """
    booked_early = df["lead_time"] > window
    cancelled_early = (df["reservation_status"] == "Canceled") & (
        df["days_cancelled_before_arrival"] > window)
    active = df.loc[booked_early & ~cancelled_early].copy()
    active["late_release"] = (
        ((active["reservation_status"] == "Canceled")
         & (active["days_cancelled_before_arrival"] <= window))
        | (active["reservation_status"] == "No-Show")).astype(int)
    return active


def expand_to_nights(df: pd.DataFrame, score_col: str, outcome_col: str) -> pd.DataFrame:
    """One row per booking per occupied night; aggregated to hotel x night totals."""
    d = df.loc[df["total_nights"] > 0, ["hotel", "arrival_date", "total_nights",
                                        score_col, outcome_col]]
    rep = d.loc[d.index.repeat(d["total_nights"])].copy()
    rep["night"] = rep["arrival_date"] + pd.to_timedelta(
        rep.groupby(level=0).cumcount(), unit="D")
    return (rep.groupby(["hotel", "night"])
            .agg(active_room_nights=(outcome_col, "size"),
                 expected_releases=(score_col, "sum"),
                 actual_releases=(outcome_col, "sum"))
            .reset_index())


def buffer_outcomes(nights: pd.DataFrame, expected_col: str, alphas) -> pd.DataFrame:
    rows = []
    for alpha in alphas:
        buffer = np.floor(alpha * nights[expected_col].to_numpy())
        actual = nights["actual_releases"].to_numpy()
        recovered = np.minimum(buffer, actual)
        walked = np.maximum(0, buffer - actual)
        rows.append({"alpha": alpha, "buffer_rooms": buffer.sum(),
                     "recovered_room_nights": recovered.sum(),
                     "walked_room_nights": walked.sum(),
                     "nights_with_walk": int((walked > 0).sum()),
                     "nights": len(nights),
                     "late_releases": actual.sum(),
                     "share_of_releases_recovered": recovered.sum() / actual.sum()})
    return pd.DataFrame(rows)
