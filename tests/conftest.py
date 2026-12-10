"""Shared fixtures. The raw file is cleaned once per test session."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from hotel_cancellation import data  # noqa: E402


@pytest.fixture(scope="session")
def raw():
    return data.load_raw()


@pytest.fixture(scope="session")
def cleaned(raw):
    return data.clean(raw)


@pytest.fixture(scope="session")
def clean_df(cleaned):
    return cleaned[0]


@pytest.fixture(scope="session")
def audit(cleaned):
    return cleaned[1]
