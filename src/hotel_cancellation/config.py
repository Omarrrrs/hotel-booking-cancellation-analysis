"""Project paths and constants. Every path is derived from the repository root, never hard-coded."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

DATA_RAW = ROOT / "data" / "raw" / "hotels.csv"
RAW_SHA256 = "7c2ae42a7353905ea136e5c2287f17c92c5435826598bfbb8491c6f0c7b1fc06"
RAW_ROWS, RAW_COLS = 119_390, 32

DATA_PROCESSED = ROOT / "data" / "processed"
CLEAN_CSV = DATA_PROCESSED / "hotels_clean.csv"
SAMPLE_CSV = ROOT / "data" / "sample" / "hotels_sample.csv"
RESULTS = ROOT / "results"
VISUALS = ROOT / "visuals"

# Arrival window documented by the data authors (both hotels).
WINDOW_START = "2015-07-01"
WINDOW_END = "2017-08-31"

# Twelve-month comparison periods (Sep-Aug) so that every calendar month appears once per period.
PERIODS_12M = {
    "Jul-Aug 2015 (partial)": ("2015-07-01", "2015-08-31"),
    "Sep 2015-Aug 2016": ("2015-09-01", "2016-08-31"),
    "Sep 2016-Aug 2017": ("2016-09-01", "2017-08-31"),
}

# Time-based split for the prediction model: train on earlier arrivals, test on later arrivals.
TEST_START = "2017-01-01"

# ADR values outside this range are treated as invalid (see docs/cleaning_log.md).
ADR_MIN_VALID = 0.0
ADR_MAX_VALID = 1_000.0

SEED = 42

HOTELS = ["City Hotel", "Resort Hotel"]
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December"]

# Columns that record the outcome itself or are set at check-in. Never used as model features.
OUTCOME_COLUMNS = ["is_canceled", "reservation_status", "reservation_status_date"]
LEAKAGE_COLUMNS = ["reservation_status", "reservation_status_date", "assigned_room_type"]
