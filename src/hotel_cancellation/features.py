"""Analysis bands and model feature sets.

Feature sets are defined by WHEN the information is available, because the data record values as
of the day before arrival, not at booking time (Antonio, de Almeida and Nunes, 2019a):

- core: information the hotel has when the booking is made. Stay length, party size and meal can
  still be edited later (the data authors warn they may be updated at check-in), and ADR is
  computed from the stay as recorded the day before arrival, so the `strict` set drops all of
  them to measure how much they contribute.
- post_booking: fields that accumulate after the booking is made (changes, waiting-list days,
  parking requests, special requests). Tested separately; never in the main model.
- country: nationality is often only confirmed at check-in, so it is outcome-dependent.
- Never used: reservation_status, reservation_status_date (the outcome itself) and
  assigned_room_type (set at check-in).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .config import LEAKAGE_COLUMNS, OUTCOME_COLUMNS

LEAD_BINS = [-1, 7, 30, 90, 180, 365, np.inf]
LEAD_LABELS = ["0-7", "8-30", "31-90", "91-180", "181-365", ">365"]
NIGHT_BINS = [-1, 0, 1, 3, 7, np.inf]
NIGHT_LABELS = ["0", "1", "2-3", "4-7", "8+"]


def add_analysis_bands(df: pd.DataFrame) -> pd.DataFrame:
    """Readable bands used for rate tables and stratified tests (does not modify the input)."""
    out = df.copy()
    out["lead_time_band"] = pd.Categorical(
        pd.cut(out["lead_time"], LEAD_BINS, labels=LEAD_LABELS).astype(str),
        categories=LEAD_LABELS, ordered=True)
    out["nights_band"] = pd.Categorical(
        pd.cut(out["total_nights"], NIGHT_BINS, labels=NIGHT_LABELS).astype(str),
        categories=NIGHT_LABELS, ordered=True)
    # ADR quintile within each hotel (the two hotels have different price levels)
    out["adr_quintile"] = (out.groupby("hotel")["adr_clean"]
                           .transform(lambda s: pd.qcut(s, 5, labels=False, duplicates="drop"))
                           .add(1).astype("Int64").astype(str).radd("Q"))
    out.loc[out["adr_clean"].isna(), "adr_quintile"] = "invalid"
    out["prev_cancel_band"] = np.select(
        [out["previous_cancellations"] == 0, out["previous_cancellations"] == 1], ["0", "1"], "2+")
    out["special_requests_band"] = np.select(
        [out["total_of_special_requests"] == 0, out["total_of_special_requests"] == 1],
        ["0", "1"], "2+")
    out["parking_band"] = np.where(out["required_car_parking_spaces"] > 0, "1+", "0")
    out["booking_changes_band"] = np.select(
        [out["booking_changes"] == 0, out["booking_changes"] == 1], ["0", "1"], "2+")
    out["waiting_list_band"] = np.where(out["days_in_waiting_list"] > 0, "1+ days", "0 days")
    out["is_prt"] = (out["country"] == "PRT").astype(int)
    out["is_non_refund"] = (out["deposit_type"] == "Non Refund").astype(int)
    return out


def add_model_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Numeric transforms used by the models (log scales for skewed counts)."""
    out = df.copy()
    out["lead_time_log"] = np.log1p(out["lead_time"])
    out["total_nights_log"] = np.log1p(out["total_nights"])
    out["weekend_share"] = np.where(out["total_nights"] > 0,
                                    out["stays_in_weekend_nights"] / out["total_nights"].clip(1),
                                    0.0)
    out["previous_cancellations_capped"] = out["previous_cancellations"].clip(upper=3)
    out["previous_bookings_not_canceled_log"] = np.log1p(out["previous_bookings_not_canceled"])
    out["days_in_waiting_list_log"] = np.log1p(out["days_in_waiting_list"])
    out["adr_model"] = out["adr_clean"]
    out["arrival_month"] = out["arrival_month_num"].astype(str).str.zfill(2)
    return out


CORE_NUMERIC = ["lead_time_log", "total_nights_log", "weekend_share", "adults", "kids",
                "is_repeated_guest", "previous_cancellations_capped",
                "previous_bookings_not_canceled_log", "adr_model", "has_company"]
CORE_CATEGORICAL = ["hotel", "arrival_month", "arrival_weekday", "meal", "market_segment",
                    "distribution_channel", "customer_type", "deposit_type",
                    "reserved_room_type", "agent"]
POST_BOOKING_NUMERIC = ["booking_changes", "days_in_waiting_list_log",
                        "required_car_parking_spaces", "total_of_special_requests"]
CHECKIN_UPDATED_NUMERIC = ["total_nights_log", "weekend_share", "adults", "kids", "adr_model"]
CHECKIN_UPDATED_CATEGORICAL = ["meal"]


def _without(cols, drop):
    return [c for c in cols if c not in drop]


FEATURE_SETS: dict[str, tuple[list[str], list[str]]] = {
    "core": (CORE_NUMERIC, CORE_CATEGORICAL),
    "core_without_deposit": (CORE_NUMERIC, _without(CORE_CATEGORICAL, ["deposit_type"])),
    "strict_booking_time": (_without(CORE_NUMERIC, CHECKIN_UPDATED_NUMERIC),
                            _without(CORE_CATEGORICAL, CHECKIN_UPDATED_CATEGORICAL)),
    "core_plus_country": (CORE_NUMERIC, CORE_CATEGORICAL + ["country"]),
    "core_plus_post_booking": (CORE_NUMERIC + POST_BOOKING_NUMERIC, CORE_CATEGORICAL),
}

FORBIDDEN_FEATURES = set(LEAKAGE_COLUMNS) | set(OUTCOME_COLUMNS) | {
    "is_no_show", "cancel_timing", "days_cancelled_before_arrival", "booked_revenue",
    "dup_group_id", "dup_group_size", "is_exact_duplicate", "booking_batch_id", "batch_size"}


def check_no_leakage(numeric, categorical) -> None:
    """Raise if a feature list contains an outcome or post-outcome column."""
    bad = FORBIDDEN_FEATURES.intersection(numeric).union(
        FORBIDDEN_FEATURES.intersection(categorical))
    if bad:
        raise ValueError(f"Leakage: forbidden features {sorted(bad)}")


for _num, _cat in FEATURE_SETS.values():
    check_no_leakage(_num, _cat)
