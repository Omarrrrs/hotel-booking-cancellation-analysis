"""Statistical helpers checked against reference implementations and hand calculations."""
import numpy as np
import pytest
from statsmodels.stats.contingency_tables import Table2x2
from statsmodels.stats.proportion import confint_proportions_2indep, proportion_confint

from hotel_cancellation import stats
from hotel_cancellation.modelling import threshold_from_costs


def test_wilson_matches_statsmodels():
    lo, hi = stats.wilson_ci(37, 120)
    ref = proportion_confint(37, 120, method="wilson")
    assert lo == pytest.approx(ref[0]) and hi == pytest.approx(ref[1])


def test_newcombe_matches_statsmodels():
    d, lo, hi = stats.risk_difference_ci(56, 70, 48, 80)
    ref = confint_proportions_2indep(56, 70, 48, 80, method="newcomb", compare="diff")
    assert d == pytest.approx(0.2)
    assert lo == pytest.approx(ref[0], abs=1e-6) and hi == pytest.approx(ref[1], abs=1e-6)


def test_odds_ratio_matches_statsmodels():
    odds, lo, hi = stats.odds_ratio_ci(30, 100, 15, 100)
    table = Table2x2(np.array([[30, 70], [15, 85]]))
    assert odds == pytest.approx(table.oddsratio)
    ref = table.oddsratio_confint()
    assert lo == pytest.approx(ref[0]) and hi == pytest.approx(ref[1])


def test_cluster_interval_reduces_to_iid_with_singleton_clusters():
    rng = np.random.default_rng(0)
    y = rng.integers(0, 2, 5_000)
    res = stats.cluster_mean_ci(y, np.arange(len(y)))
    p, n = y.mean(), len(y)
    iid_se = np.sqrt(p * (1 - p) / n) * np.sqrt(n / (n - 1))
    assert res["se"] == pytest.approx(iid_se, rel=1e-6)


def test_cluster_interval_widens_when_rows_move_together():
    y = np.repeat([0, 1, 1, 0, 1, 0, 0, 1, 1, 0], 50)
    narrow = stats.cluster_mean_ci(y, np.arange(len(y)))
    wide = stats.cluster_mean_ci(y, np.repeat(np.arange(10), 50))
    assert wide["se"] > 5 * narrow["se"]


def test_cluster_risk_difference_point_estimate():
    y = np.array([1, 1, 0, 0, 1, 0, 0, 0])
    exposed = np.array([1, 1, 1, 1, 0, 0, 0, 0])
    res = stats.cluster_risk_difference(y, exposed, np.arange(8))
    assert res["rd"] == pytest.approx(0.5 - 0.25)


def test_cluster_ratio_estimate():
    res = stats.cluster_ratio_ci([0, 5, 10], [10, 10, 10], [1, 2, 3])
    assert res["estimate"] == pytest.approx(0.5)


def test_threshold_from_costs():
    assert threshold_from_costs(1, 2) == pytest.approx(1 / 3)
    assert threshold_from_costs(1, 1) == pytest.approx(0.5)
