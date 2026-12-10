"""Writing result tables and the headline-metrics register.

`results/headline_metrics.csv` is the single register of every number quoted in the README and
the report. Each notebook replaces its own section, so re-running a notebook refreshes its
numbers; `tests/test_docs_numbers.py` checks the documents against this register.
"""
from __future__ import annotations

import pandas as pd

from . import config

HEADLINES = config.RESULTS / "headline_metrics.csv"


def save_table(df: pd.DataFrame, name: str, decimals: int = 6) -> str:
    config.RESULTS.mkdir(exist_ok=True)
    path = config.RESULTS / f"{name}.csv"
    df.round(decimals).to_csv(path, index=False)
    return str(path.relative_to(config.ROOT))


def update_headlines(section: str, rows: list[dict]) -> pd.DataFrame:
    """rows: dicts with keys metric, value, display, source. `display` is the exact text quoted
    in the documents (for example '41.7%')."""
    new = pd.DataFrame(rows)
    new.insert(0, "section", section)
    if HEADLINES.exists():
        old = pd.read_csv(HEADLINES, keep_default_na=False)
        old = old[old["section"] != section]
        new = pd.concat([old, new], ignore_index=True)
    new = new.sort_values(["section"], kind="stable")
    new.to_csv(HEADLINES, index=False)
    return new


def pct(x: float, decimals: int = 1) -> str:
    return f"{100 * x:.{decimals}f}%"


def money_m(x: float, decimals: int = 1) -> str:
    return f"{x / 1e6:,.{decimals}f}M"


def num(x: float, decimals: int = 0) -> str:
    return f"{x:,.{decimals}f}"
