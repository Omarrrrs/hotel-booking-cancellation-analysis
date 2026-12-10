"""Data-quality rules the cleaning pipeline must satisfy."""
import numpy as np
import pandas as pd

from hotel_cancellation import config, data


def test_raw_file_is_the_published_dataset(raw):
    assert data.sha256(config.DATA_RAW) == config.RAW_SHA256
    assert raw.shape == (119_390, 32)
    assert raw["hotel"].value_counts().to_dict() == {"City Hotel": 79_330, "Resort Hotel": 40_060}


def test_cleaning_never_drops_rows(raw, clean_df, audit):
    assert len(clean_df) == len(raw)
    assert (audit["rows_after"] == len(raw)).all()


def test_placeholders_recoded_as_documented(clean_df, audit):
    affected = audit.set_index("operation")["records_affected"]
    assert affected["Recode agent NULL"] == 16_340
    assert affected["Recode company NULL"] == 112_593
    assert affected["Recode country NULL"] == 488
    assert affected["Recode meal Undefined"] == 1_169
    assert affected["Impute children"] == 4
    assert not clean_df[["agent", "company", "country"]].isin(["NULL"]).any().any()
    assert not (clean_df["meal"] == "Undefined").any()
    assert clean_df["dq_children_imputed"].sum() == 4


def test_outcome_definition(clean_df):
    status = clean_df["reservation_status"]
    assert ((status == "Check-Out") == (clean_df["is_canceled"] == 0)).all()
    assert clean_df["is_no_show"].sum() == 1_207
    assert int(clean_df["is_canceled"].sum()) == 44_224


def test_dates(clean_df):
    assert clean_df["arrival_date"].min() == pd.Timestamp(config.WINDOW_START)
    assert clean_df["arrival_date"].max() == pd.Timestamp(config.WINDOW_END)
    assert (clean_df["booking_date"] <= clean_df["arrival_date"]).all()
    week = data.tsql_week_number(clean_df["arrival_date"])
    assert (week == clean_df["arrival_date_week_number"]).all()
    cancelled = clean_df["reservation_status"] == "Canceled"
    gap = clean_df.loc[cancelled, "days_cancelled_before_arrival"]
    assert gap.between(0, clean_df.loc[cancelled, "lead_time"]).all()


def test_duplicates_flagged_not_removed(clean_df):
    assert int(clean_df["is_exact_duplicate"].sum()) == 31_994
    assert len(data.deduplicate(clean_df)) == 87_396
    # identical rows always share a booking batch (needed for cluster-robust inference)
    per_group = clean_df.groupby("dup_group_id")["booking_batch_id"].nunique()
    assert per_group.max() == 1


def test_adr_and_revenue(clean_df):
    assert int(clean_df["dq_adr_invalid"].sum()) == 2
    valid = clean_df["adr_clean"].dropna()
    assert valid.between(config.ADR_MIN_VALID, config.ADR_MAX_VALID).all()
    revenue = clean_df["booked_revenue"]
    assert revenue.isna().sum() == 2
    assert (revenue.dropna() >= 0).all()
    expected = clean_df["adr_clean"] * clean_df["total_nights"]
    assert np.allclose(revenue.dropna(), expected.dropna())


def test_processed_file_matches_pipeline(clean_df):
    stored = data.load_clean()
    assert len(stored) == len(clean_df)
    assert (stored["is_canceled"].to_numpy() == clean_df["is_canceled"].to_numpy()).all()
    assert np.allclose(stored["booked_revenue"].fillna(-1), clean_df["booked_revenue"].fillna(-1))
    assert (stored["booking_batch_id"].to_numpy() == clean_df["booking_batch_id"].to_numpy()).all()
