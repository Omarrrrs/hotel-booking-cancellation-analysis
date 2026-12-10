"""Headline numbers, the independent cross-check, and consistency of the published documents."""
import csv
import json
import re

import pandas as pd
import pytest

from hotel_cancellation import config

ROOT = config.ROOT
HEADLINES = pd.read_csv(config.RESULTS / "headline_metrics.csv", keep_default_na=False).set_index("metric")


def display(metric: str) -> str:
    return HEADLINES.loc[metric, "display"]


def test_cross_tool_validation_passed():
    rows = list(csv.DictReader(open(config.RESULTS / "cross_validation.csv", encoding="utf-8")))
    assert len(rows) >= 40
    assert all(r["pass"] == "True" for r in rows), [r["check"] for r in rows if r["pass"] != "True"]


def test_headline_rates_recomputed_from_raw_csv():
    """Pure-Python recount of the raw file, independent of pandas and of the pipeline."""
    counts = {}
    with open(config.DATA_RAW, newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            n, k = counts.get(row["hotel"], (0, 0))
            counts[row["hotel"]] = (n + 1, k + int(row["is_canceled"]))
    for hotel, tag in [("City Hotel", "city"), ("Resort Hotel", "resort")]:
        n, k = counts[hotel]
        assert float(HEADLINES.loc[f"cancel_rate_{tag}", "value"]) == pytest.approx(k / n)


def test_every_headline_has_an_existing_source():
    for metric, row in HEADLINES.iterrows():
        assert (ROOT / row["source"]).exists(), (metric, row["source"])


# Numbers that the README and the report must quote exactly as the pipeline produced them.
QUOTED_IN_BOTH = [
    "cancel_rate_city", "cancel_rate_resort", "cancel_rate_city_ci", "cancel_rate_resort_ci",
    "cancel_rate_city_dedup", "cancel_rate_resort_dedup", "revenue_at_risk_both_latest",
    "share_at_risk_both_latest", "at_risk_released_over_30_days", "at_risk_late_or_no_show",
    "non_refund_cancel_rate", "auc_logit", "auc_gb", "auc_rule", "top20_cancellations_captured",
    "a_break_even_effectiveness", "exact_duplicate_rows",
]
QUOTED_IN_REPORT = QUOTED_IN_BOTH + [
    "booked_revenue_both_latest", "share_at_risk_city_latest", "share_at_risk_resort_latest",
    "revenue_at_risk_city_latest", "revenue_at_risk_resort_latest", "revenue_at_risk_both_latest_dedup",
    "share_at_risk_both_latest_ci", "at_risk_non_refund_share", "lead_rate_0_7_city",
    "lead_rate_181_365_city", "lead_rate_0_7_resort", "lead_rate_181_365_resort",
    "aor_lead_181_365_city", "aor_lead_181_365_resort", "aor_online_ta_city", "aor_online_ta_resort",
    "aor_repeat_city", "aor_repeat_resort", "non_refund_cancel_rate_dedup", "non_refund_share_identical",
    "non_refund_share_prt", "non_refund_share_groups_offline", "auc_logit_ci", "auc_strict",
    "auc_nodeposit", "auc_post", "auc_country", "gb_auc_gain", "auc_logit_city", "auc_logit_resort",
    "auc_logit_dedup", "auc_logit_nodeposit_rows", "top20_precision", "threshold_flagged_share",
    "threshold_precision", "threshold_recall", "a_best_threshold", "a_net_value_base",
    "a_cap20_ratio", "a_contact_everyone_net", "b_late_rate_train", "b_late_rate_test", "b_late_auc",
    "b_recovered_model_at_budget", "b_recovered_constant_at_budget", "b_best_share_recovered_model",
    "distinct_rows", "duplicate_share_groups_segment", "test_observed_rate", "test_mean_predicted",
]


@pytest.mark.parametrize("doc, metrics", [("README.md", QUOTED_IN_BOTH),
                                          ("reports/report.md", QUOTED_IN_REPORT)])
def test_documents_quote_pipeline_numbers(doc, metrics):
    text = (ROOT / doc).read_text(encoding="utf-8")
    missing = [(m, display(m)) for m in metrics if display(m) not in text]
    assert not missing, f"{doc} does not quote: {missing}"


def test_documents_reference_existing_visuals():
    for doc in ["README.md", "reports/report.md"]:
        text = (ROOT / doc).read_text(encoding="utf-8")
        for target in re.findall(r"!\[[^\]]*\]\(([^)]+)\)", text):
            assert (ROOT / doc).parent.joinpath(target).resolve().exists(), (doc, target)


def test_notebooks_executed_cleanly_and_carry_no_machine_metadata():
    for path in sorted((ROOT / "notebooks").glob("*.ipynb")):
        nb = json.loads(path.read_text(encoding="utf-8"))
        assert set(nb["metadata"]) <= {"kernelspec", "language_info"}, path.name
        code = [c for c in nb["cells"] if c["cell_type"] == "code"]
        assert all(c.get("execution_count") for c in code), f"{path.name} has unexecuted cells"
        assert not any(o.get("output_type") == "error" for c in code for o in c.get("outputs", [])), path.name


def test_no_absolute_machine_paths_in_text_files():
    suffixes = {".md", ".py", ".sql", ".csv", ".ipynb", ".txt", ".cfg", ".toml"}
    # built from pieces so that this file does not match its own pattern
    pattern = re.compile("|".join(["/" + "Users/", "/private" + "/tmp/", "C:" + r"\\" + "Users"]))
    for path in ROOT.rglob("*"):
        if path.is_file() and path.suffix in suffixes and "data" not in path.relative_to(ROOT).parts[:1]:
            assert not pattern.search(path.read_text(encoding="utf-8", errors="ignore")), path
