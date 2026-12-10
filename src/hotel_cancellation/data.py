"""Loading, profiling and cleaning of the hotel booking data.

Design principles
- The raw file is read with every column as text, so placeholder strings ("NULL", "NA",
  "Undefined") stay visible for profiling instead of being silently converted by the parser.
- Cleaning never drops rows. Each treatment is recorded in an audit table with the number of
  records affected; questionable records are flagged (`dq_*` columns) so analyses can include or
  exclude them explicitly.
- Exact duplicate rows are kept in the primary table and flagged; `deduplicate()` gives the
  sensitivity-analysis version.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np
import pandas as pd

from . import config

INT_COLUMNS = [
    "is_canceled", "lead_time", "arrival_date_year", "arrival_date_week_number",
    "arrival_date_day_of_month", "stays_in_weekend_nights", "stays_in_week_nights", "adults",
    "babies", "is_repeated_guest", "previous_cancellations", "previous_bookings_not_canceled",
    "booking_changes", "days_in_waiting_list", "required_car_parking_spaces",
    "total_of_special_requests",
]
PLACEHOLDERS = ["NULL", "NA", "Undefined", ""]

CANCEL_TIMING_ORDER = ["Not cancelled", ">90 days", "31-90 days", "8-30 days", "1-7 days",
                       "Same day", "No-show"]


# --------------------------------------------------------------------------------------------
# Loading
# --------------------------------------------------------------------------------------------
def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_raw(path: Path = config.DATA_RAW, verify: bool = True) -> pd.DataFrame:
    """Read the raw CSV with every column as text (no implicit NA conversion)."""
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Raw data not found at {path.name}; see data/README.md")
    if verify:
        found = sha256(path)
        if found != config.RAW_SHA256:
            raise ValueError(f"Checksum mismatch for {path.name}: {found}")
    raw = pd.read_csv(path, dtype=str, keep_default_na=False)
    if raw.shape != (config.RAW_ROWS, config.RAW_COLS):
        raise ValueError(f"Unexpected raw shape {raw.shape}")
    return raw


# --------------------------------------------------------------------------------------------
# Profiling
# --------------------------------------------------------------------------------------------
def profile_columns(raw: pd.DataFrame) -> pd.DataFrame:
    """One row per column: inferred type, distinct values, placeholder counts, range, examples."""
    rows = []
    for col in raw.columns:
        s = raw[col]
        numeric = pd.to_numeric(s, errors="coerce")
        n_numeric = int(numeric.notna().sum())
        is_numeric = n_numeric >= 0.99 * len(s)
        counts = {f"n_{p or 'empty'}": int((s == p).sum()) for p in PLACEHOLDERS}
        top = s.value_counts().head(3)
        rows.append({
            "column": col,
            "inferred_type": "numeric" if is_numeric else "text",
            "n_distinct": int(s.nunique()),
            **counts,
            "min": float(numeric.min()) if is_numeric else np.nan,
            "max": float(numeric.max()) if is_numeric else np.nan,
            "top_values": "; ".join(f"{k} ({v:,})" for k, v in top.items()),
        })
    return pd.DataFrame(rows)


def duplicate_groups(raw: pd.DataFrame) -> pd.DataFrame:
    """Identify fully identical rows across all raw columns."""
    cols = list(raw.columns)
    group_id = raw.groupby(cols, sort=False).ngroup()
    size = group_id.map(group_id.value_counts())
    return pd.DataFrame({
        "dup_group_id": group_id.to_numpy(),
        "dup_group_size": size.to_numpy(),
        "is_exact_duplicate": raw.duplicated(keep="first").to_numpy(),
    }, index=raw.index)


def tsql_week_number(dates: pd.Series) -> pd.Series:
    """Week of year as SQL Server DATEPART(week, d) returns it with DATEFIRST 7 (weeks start on
    Sunday; the week containing 1 January is week 1)."""
    jan1 = pd.to_datetime(dates.dt.year.astype(str) + "-01-01")
    jan1_offset = (jan1.dt.dayofweek + 1) % 7  # Sunday = 0
    return (dates.dt.dayofyear - 1 + jan1_offset) // 7 + 1


# --------------------------------------------------------------------------------------------
# Cleaning
# --------------------------------------------------------------------------------------------
class _Audit:
    def __init__(self, n_rows: int):
        self.n_rows = n_rows
        self.rows: list[dict] = []

    def add(self, step: str, columns: str, issue: str, treatment: str, affected: int,
            rows_after: int | None = None) -> None:
        self.rows.append({
            "step": len(self.rows) + 1, "operation": step, "columns": columns, "issue": issue,
            "treatment": treatment, "records_affected": int(affected),
            "rows_before": self.n_rows,
            "rows_after": self.n_rows if rows_after is None else rows_after,
        })

    def frame(self) -> pd.DataFrame:
        return pd.DataFrame(self.rows)


def _period_12m(dates: pd.Series) -> pd.Series:
    out = pd.Series(pd.NA, index=dates.index, dtype="object")
    for label, (start, end) in config.PERIODS_12M.items():
        out[(dates >= start) & (dates <= end)] = label
    return out


def _cancel_timing(df: pd.DataFrame) -> pd.Series:
    days = df["days_cancelled_before_arrival"]
    timing = pd.Series("Not cancelled", index=df.index, dtype="object")
    cancelled = df["reservation_status"] == "Canceled"
    timing[cancelled & (days > 90)] = ">90 days"
    timing[cancelled & days.between(31, 90)] = "31-90 days"
    timing[cancelled & days.between(8, 30)] = "8-30 days"
    timing[cancelled & days.between(1, 7)] = "1-7 days"
    timing[cancelled & (days == 0)] = "Same day"
    timing[df["reservation_status"] == "No-Show"] = "No-show"
    return timing


def booking_batch_ids(df: pd.DataFrame) -> pd.Series:
    """Cluster identifier for inference: bookings for the same hotel and arrival date, created on
    the same day, through the same segment, channel, agent, company, deposit type and customer type.
    Rows in one batch are unlikely to be independent (for example rooms of one group block)."""
    key = ["hotel", "arrival_date", "lead_time", "market_segment", "distribution_channel",
           "agent", "company", "deposit_type", "customer_type"]
    return df.groupby(key, sort=False).ngroup()


def clean(raw: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (clean table, audit trail). The clean table has the same rows as the raw table."""
    audit = _Audit(len(raw))
    df = raw.copy()

    # 1. Types -------------------------------------------------------------------------------
    for col in INT_COLUMNS:
        df[col] = df[col].astype(int)
    df["adr"] = df["adr"].astype(float)
    audit.add("Parse types", ", ".join(INT_COLUMNS + ["adr"]),
              "All columns read as text to expose placeholders",
              "Cast count/flag columns to integer and adr to float (all values parsed)", 0)

    # 2. children "NA" ------------------------------------------------------------------------
    na_children = df["children"] == "NA"
    df["dq_children_imputed"] = na_children
    df["children"] = df["children"].replace("NA", "0").astype(int)
    audit.add("Impute children", "children", "Text 'NA' in children (all City Hotel)",
              "Set to 0 (modal value) and flag dq_children_imputed", na_children.sum())

    # 3. Arrival date -------------------------------------------------------------------------
    df["arrival_date"] = pd.to_datetime(
        df["arrival_date_year"].astype(str) + "-" + df["arrival_date_month"] + "-"
        + df["arrival_date_day_of_month"].astype(str), format="%Y-%B-%d", errors="coerce")
    bad_dates = df["arrival_date"].isna()
    if bad_dates.any():
        raise ValueError(f"{bad_dates.sum()} arrival dates could not be assembled")
    audit.add("Assemble arrival date", "arrival_date_year/month/day_of_month",
              "Arrival date split over three columns", "Built arrival_date; all rows valid", 0)
    week_mismatch = tsql_week_number(df["arrival_date"]) != df["arrival_date_week_number"]
    audit.add("Check week number", "arrival_date_week_number",
              "Week numbering convention undocumented",
              "Verified against SQL Server DATEPART(week) convention; kept unchanged",
              week_mismatch.sum())
    df["arrival_month_num"] = df["arrival_date"].dt.month
    df["arrival_weekday"] = df["arrival_date"].dt.day_name()
    df["booking_date"] = df["arrival_date"] - pd.to_timedelta(df["lead_time"], unit="D")
    df["period_12m"] = _period_12m(df["arrival_date"])

    # 4. Not-applicable categories --------------------------------------------------------------
    for col in ["agent", "company"]:
        mask = df[col] == "NULL"
        df[col] = df[col].where(~mask, "none")
        df[f"has_{col}"] = (~mask).astype(int)
        audit.add(f"Recode {col} NULL", col,
                  "'NULL' means not applicable (no agent/company), per the data authors",
                  f"Recoded to 'none'; derived has_{col}", mask.sum())

    # 5. Unknown country ------------------------------------------------------------------------
    mask = df["country"] == "NULL"
    df["country"] = df["country"].where(~mask, "UNK")
    audit.add("Recode country NULL", "country", "'NULL' country not covered by the authors' "
              "not-applicable rule", "Recoded to 'UNK' (unknown)", mask.sum())

    # 6. Meal 'Undefined' ------------------------------------------------------------------------
    mask = df["meal"] == "Undefined"
    df["meal"] = df["meal"].where(~mask, "SC")
    audit.add("Recode meal Undefined", "meal",
              "'Undefined' and 'SC' both mean no meal package, per the data authors",
              "Recoded 'Undefined' to 'SC'", mask.sum())

    # 7. Undefined segment / channel: kept (no evidence for a recode) ---------------------------
    for col in ["market_segment", "distribution_channel"]:
        mask = df[col] == "Undefined"
        audit.add(f"Keep {col} Undefined", col, "'Undefined' category, meaning not documented",
                  "Kept as its own level; pooled with rare levels in models", mask.sum())

    # 8. ADR validity -----------------------------------------------------------------------------
    invalid = (df["adr"] < config.ADR_MIN_VALID) | (df["adr"] > config.ADR_MAX_VALID)
    df["dq_adr_invalid"] = invalid
    df["adr_clean"] = df["adr"].where(~invalid)
    audit.add("Invalidate ADR outliers", "adr",
              f"ADR < {config.ADR_MIN_VALID:g} or > {config.ADR_MAX_VALID:,.0f} "
              "(next-highest value is 510)",
              "adr_clean set to missing and flagged; excluded from revenue totals", invalid.sum())
    df["dq_adr_zero"] = df["adr"] == 0
    audit.add("Flag zero ADR", "adr", "ADR = 0 (complimentary and other zero-rate stays)",
              "Kept (plausible business value); flagged dq_adr_zero", df["dq_adr_zero"].sum())

    # 9. Stay and party anomalies ------------------------------------------------------------------
    df["total_nights"] = df["stays_in_weekend_nights"] + df["stays_in_week_nights"]
    df["kids"] = df["children"] + df["babies"]
    df["total_guests"] = df["adults"] + df["kids"]
    df["dq_zero_nights"] = df["total_nights"] == 0
    audit.add("Flag zero-night stays", "stays_in_weekend_nights, stays_in_week_nights",
              "Booking with 0 nights", "Kept and flagged; booked revenue = 0",
              df["dq_zero_nights"].sum())
    df["dq_zero_guests"] = df["total_guests"] == 0
    audit.add("Flag zero-guest bookings", "adults, children, babies", "Booking with 0 guests",
              "Kept and flagged (cannot tell placeholder from error)", df["dq_zero_guests"].sum())
    df["dq_implausible_party"] = (df["adults"] > 4) | (df["babies"] > 3)
    audit.add("Flag implausible party size", "adults, babies",
              "adults > 4 or babies > 3 in one booking (single-room grain)",
              "Kept and flagged (likely group placeholder records)",
              df["dq_implausible_party"].sum())

    # 10. Revenue ---------------------------------------------------------------------------------
    df["booked_revenue"] = df["adr_clean"] * df["total_nights"]
    audit.add("Derive booked revenue", "adr, nights",
              "No revenue column in the source",
              "booked_revenue = adr_clean x total_nights (missing where ADR invalid)",
              df["booked_revenue"].isna().sum())

    # 11. Outcome and status-date consistency -----------------------------------------------------
    status = df["reservation_status"]
    expected = np.where(status == "Check-Out", 0, 1)
    inconsistent = expected != df["is_canceled"].to_numpy()
    if inconsistent.any():
        raise ValueError(f"{inconsistent.sum()} rows: is_canceled disagrees with status")
    audit.add("Check outcome consistency", "is_canceled, reservation_status",
              "is_canceled = 1 should equal Canceled + No-Show",
              "Verified: all rows consistent; is_no_show derived", 0)
    df["is_no_show"] = (status == "No-Show").astype(int)
    df["reservation_status_date"] = pd.to_datetime(df["reservation_status_date"])
    gap = (df["arrival_date"] - df["reservation_status_date"]).dt.days
    df["days_cancelled_before_arrival"] = gap.where(status == "Canceled")
    checkout_bad = (status == "Check-Out") & (
        df["reservation_status_date"]
        != df["arrival_date"] + pd.to_timedelta(df["total_nights"], unit="D"))
    noshow_bad = (status == "No-Show") & (df["reservation_status_date"] != df["arrival_date"])
    cancel_bad = (status == "Canceled") & ((gap < 0) | (gap > df["lead_time"]))
    df["dq_status_date_inconsistent"] = checkout_bad | noshow_bad | cancel_bad
    audit.add("Flag status-date inconsistencies", "reservation_status_date",
              "Check-out date != arrival + nights; no-show date != arrival; "
              "cancellation after arrival or before booking",
              "Kept and flagged (early departures are a plausible explanation)",
              df["dq_status_date_inconsistent"].sum())
    df["cancel_timing"] = _cancel_timing(df)

    # 12. Duplicates and clusters -----------------------------------------------------------------
    dups = duplicate_groups(raw)
    df = df.join(dups)
    audit.add("Flag exact duplicates", "all 32 columns",
              "Rows identical across every column; no booking ID to tell them apart",
              "Kept in the primary table and flagged; de-duplicated sensitivity analysis",
              dups["is_exact_duplicate"].sum())
    df["booking_batch_id"] = booking_batch_ids(df)
    df["batch_size"] = df["booking_batch_id"].map(df["booking_batch_id"].value_counts())

    return df, audit.frame()


def deduplicate(df: pd.DataFrame) -> pd.DataFrame:
    """Sensitivity version: keep the first occurrence of each set of identical raw rows."""
    return df.loc[~df["is_exact_duplicate"]].copy()


# --------------------------------------------------------------------------------------------
# Persistence of the processed table
# --------------------------------------------------------------------------------------------
DATE_COLUMNS = ["arrival_date", "booking_date", "reservation_status_date"]


def save_clean(df: pd.DataFrame, path: Path = config.CLEAN_CSV) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    out = df.copy()
    for col in DATE_COLUMNS:
        out[col] = out[col].dt.strftime("%Y-%m-%d")
    out.to_csv(path, index=False)


def load_clean(path: Path = config.CLEAN_CSV) -> pd.DataFrame:
    if not Path(path).exists():
        raise FileNotFoundError("Processed table missing: run `python run_all.py` first")
    df = pd.read_csv(path, parse_dates=DATE_COLUMNS, keep_default_na=False,
                     na_values={"adr_clean": [""], "booked_revenue": [""],
                                "days_cancelled_before_arrival": [""], "period_12m": [""]},
                     dtype={"agent": str, "company": str, "country": str})
    return df


def build_processed() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Raw -> processed table, audit trail and stratified sample (used by run_all.py)."""
    raw = load_raw()
    df, audit = clean(raw)
    save_clean(df)
    config.RESULTS.mkdir(exist_ok=True)
    audit.to_csv(config.RESULTS / "cleaning_audit.csv", index=False)
    profile_columns(raw).to_csv(config.RESULTS / "raw_profile.csv", index=False)
    # Small stratified sample of the RAW file for quick inspection (not used by the analysis).
    sample = raw.groupby(["hotel", "is_canceled"]).sample(n=250, random_state=config.SEED)
    config.SAMPLE_CSV.parent.mkdir(parents=True, exist_ok=True)
    sample.sort_index().to_csv(config.SAMPLE_CSV, index=False)
    return df, audit
