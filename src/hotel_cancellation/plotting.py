"""Consistent, colour-blind-safe chart styling and saving."""
from __future__ import annotations

import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter, PercentFormatter

from . import config

NAVY, TEAL, ORANGE, GREY = "#1f3a5f", "#2a9d8f", "#e76f51", "#8d99ae"
LIGHT_GREY, GOLD = "#d9dee5", "#e9c46a"
HOTEL_COLOURS = {"City Hotel": NAVY, "Resort Hotel": TEAL}
SOURCE = ("Data: Antonio, de Almeida & Nunes (2019), Hotel booking demand datasets, CC BY 4.0. "
          "Arrivals Jul 2015-Aug 2017.")


def apply_style() -> None:
    plt.rcParams.update({
        "figure.figsize": (10, 5.5), "figure.dpi": 100, "savefig.dpi": 150,
        "font.size": 10, "axes.titlesize": 12.5, "axes.titleweight": "bold",
        "axes.titlelocation": "left", "axes.labelsize": 10, "axes.spines.top": False,
        "axes.spines.right": False, "axes.grid": True, "grid.color": "#e6e9ee",
        "grid.linewidth": 0.8, "axes.axisbelow": True, "legend.frameon": False,
        "font.family": "sans-serif",
    })


def pct_axis(ax, axis: str = "y", decimals: int = 0) -> None:
    fmt = PercentFormatter(1.0, decimals=decimals)
    (ax.yaxis if axis == "y" else ax.xaxis).set_major_formatter(fmt)


def thousands_axis(ax, axis: str = "y", suffix: str = "") -> None:
    def _fmt(x, _):
        if abs(x) >= 1e6:
            return f"{x / 1e6:,.1f}M{suffix}"
        if abs(x) >= 1e3:
            return f"{x / 1e3:,.0f}k{suffix}"
        return f"{x:,.0f}{suffix}"
    (ax.yaxis if axis == "y" else ax.xaxis).set_major_formatter(FuncFormatter(_fmt))


def comma_axis(ax, axis: str = "y") -> None:
    """Plain integer tick labels with thousands separators (for counts such as room-nights)."""
    (ax.yaxis if axis == "y" else ax.xaxis).set_major_formatter(
        FuncFormatter(lambda x, _: f"{x:,.0f}"))


def save(fig, name: str, note: str | None = None, tight: bool = True) -> str:
    """Save to visuals/<name>.png with a source note; returns the repo-relative path.
    The figure stays open so a notebook can display it inline. Pass tight=False for layouts
    positioned by hand (for example the summary dashboard)."""
    text = SOURCE if note is None else f"{note}  {SOURCE}"
    fig.text(0.01, 0.005, text, fontsize=7.5, color="#52606d", ha="left", va="bottom", wrap=True)
    if tight:
        fig.tight_layout(rect=(0, 0.04, 1, 1))
    config.VISUALS.mkdir(exist_ok=True)
    path = config.VISUALS / f"{name}.png"
    fig.savefig(path, bbox_inches="tight", facecolor="white")
    return str(path.relative_to(config.ROOT))
