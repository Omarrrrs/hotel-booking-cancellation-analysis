# Validation

Every check below was run on the final pipeline; "Result" values are copied from the named file. Scenario note: the business scenario is independently formulated on a public dataset; no organisation commissioned it.

## 1. Checklist

| Area | Check | Result | Source |
|---|---|---|---|
| Row counts | Raw rows and columns | 119,390 x 32, as expected | `results/data_quality_checks.csv` |
| Row counts | Rows after cleaning (none dropped) | 119,390 | same |
| Row counts | Every step of the audit trail keeps rows before = rows after | Yes, all 19 steps | `results/cleaning_audit.csv` |
| Aggregated totals | Bookings by hotel (City / Resort) | 79,330 / 40,060, matches independent SQL | `results/cross_validation.csv` |
| Aggregated totals | Booked revenue Sep 2016-Aug 2017, both hotels | 23,203,959.80, matches SQL | same |
| Aggregated totals | Revenue at risk, same period | 9,684,237.41, matches SQL | same |
| Duplicates | Exact duplicate rows flagged, not removed | 31,994; 87,396 distinct rows | `results/data_quality_checks.csv`, `duplicate_profile.csv` |
| Duplicates | Key rates repeated on de-duplicated table | Both hotels 27.5% versus 37.0% on all rows; matches SQL | `results/q1_rates_by_hotel.csv` |
| Missing values | 'NULL' left in agent/company/country; 'Undefined' left in meal | 0; 0 | `results/data_quality_checks.csv` |
| Missing values | Invalid ADR | 2 flagged, `adr_clean` outside 0-1,000: 0 | same |
| Metric definitions | Cancellation = Cancelled + No-Show; disagreements with `reservation_status` | 0 | same |
| Metric definitions | Revenue at risk = booked revenue of cancelled bookings, labelled "at risk" | Recomputed independently with the same definition written separately in SQL | `sql/cross_validation.sql` |
| Date boundaries | Arrivals outside 2015-07-01 to 2017-08-31 | 0 | `results/data_quality_checks.csv` |
| Date boundaries | Train arrivals end 2016-12-31, test start 2017-01-01; no overlap | Confirmed | `results/q3_split_summary.csv`, `tests/test_modelling.py` |
| Filters | Chi-square levels under 30 bookings per hotel excluded; counts reported (`rows_excluded_small_levels`) | Yes | `results/q2_univariate_tests.csv` |
| Denominators | Rates use all bookings in the group; revenue share uses booked revenue with valid ADR; timing shares use revenue at risk | Checked in SQL | `results/cross_validation.csv` |
| Statistical assumptions | Smallest expected chi-square count at least 5 | Enforced by the small-level filter | `results/q2_univariate_tests.csv` (`min_expected`) |
| Statistical assumptions | Independence of rows | Not satisfied for exact duplicates and group blocks; cluster-robust intervals and a de-duplicated repeat are reported | `results/q1_rates_by_hotel.csv` |
| Statistical assumptions | Multiple comparisons | Holm adjustment across 52 chi-square tests and 24 contrasts | `results/q2_*.csv` |
| Model | Leakage screen and with/without comparison | Leaky variants flagged `usable_at_booking_time = False` | `results/q3_test_metrics.csv`, `results/leakage_screen.csv` |
| Model | Calibration | Predicted versus observed by decile; slight under-prediction (mean predicted 0.369 versus observed 0.387) | `results/q3_calibration.csv`, `q3_test_metrics.csv` |
| Reproducibility | Fixed seed (42), checksum-verified raw file, processed table equals pipeline output | Pass | `src/hotel_cancellation/config.py`, `results/data_quality_checks.csv` |
| Reproducibility | `python run_all.py` rebuilds cleaning, notebooks, cross-checks, tests and the report | Documented in `run_all.py` | `run_all.py` |

## 2. Cross-tool validation

`scripts/cross_validate.py` loads `data/raw/hotels.csv` into an in-memory SQLite database using Python's `csv` module (no pandas, every column as text), runs the queries in `sql/cross_validation.sql`, and compares them with the pipeline's result files. It also re-scores the saved test predictions with NumPy/SciPy (no scikit-learn). It writes `results/cross_validation.csv` and exits with an error if any check fails. All 50 checks pass; the differences below are rounding of the stored values.

| Check | Method | Pipeline | Independent | Pass |
|---|---|---|---|---|
| Bookings, City / Resort / both (all rows) | SQLite on raw CSV | 79,330 / 40,060 / 119,390 | identical | Yes |
| Cancellation rate, City / Resort / both | SQLite | 0.417270 / 0.277634 / 0.370416 | within 1e-6 | Yes |
| Bookings, de-duplicated, City / Resort / both | SQLite | 53,428 / 33,968 / 87,396 | identical | Yes |
| Cancellation rate, de-duplicated | SQLite | 0.300386 / 0.234809 / 0.274898 | within 1e-6 | Yes |
| Booked revenue Sep 2016-Aug 2017, City / Resort / both | SQLite | 14,518,877.29 / 8,685,082.51 / 23,203,959.80 | identical | Yes |
| Revenue at risk, City / Resort / both | SQLite | 6,481,180.75 / 3,203,056.66 / 9,684,237.41 | identical | Yes |
| Share of revenue at risk, City / Resort / both | SQLite | 0.446397 / 0.368800 / 0.417353 | within 1e-6 | Yes |
| Revenue at risk, both hotels, de-duplicated | SQLite | 7,043,501.53 | identical | Yes |
| Share of revenue at risk by release timing (>90, 31-90, 8-30, 1-7 days, same day, no-show) | SQLite | 0.427263 / 0.277102 / 0.207814 / 0.059584 / 0.009754 / 0.018483 | within 1e-6 | Yes |
| Deposit type No Deposit / Non Refund: bookings and cancellation rate | SQLite | 104,641 and 0.283770 / 14,587 and 0.993624 | within 1e-6 | Yes |
| Cancellation rate by lead time (0-7 and 181-365 days), by hotel | SQLite | City 0.122039 / 0.627211; Resort 0.065227 / 0.412740 | within 1e-6 | Yes |
| ROC-AUC, PR-AUC, Brier: logistic (main) | NumPy/SciPy on saved predictions | 0.810117 / 0.767562 / 0.165652 | within 1e-4 | Yes |
| ROC-AUC, PR-AUC, Brier: gradient boosting | NumPy/SciPy | 0.815867 / 0.772271 / 0.163735 | within 1e-4 | Yes |
| ROC-AUC, PR-AUC, Brier: rate lookup rule | NumPy/SciPy | 0.727078 / 0.661682 / 0.185844 | within 1e-4 | Yes |
| Share of cancellations in top 20% of scores | NumPy/SciPy | 0.419752 | within 1e-3 | Yes |
| Confusion matrix at threshold 0.333 (TP / FP / FN / TN) | NumPy/SciPy | 12,181 / 7,758 / 3,564 / 17,184 | identical | Yes |

The full list is in `results/cross_validation.csv`.

## 3. Automated tests

Run with `pytest tests/` (also step 4 of `run_all.py`).

| File | Test | Asserts |
|---|---|---|
| `test_data_quality.py` | `test_raw_file_is_the_published_dataset` | Raw file has the expected rows, columns and checksum |
| | `test_cleaning_never_drops_rows` | Clean table has the raw row count and the audit trail agrees |
| | `test_placeholders_recoded_as_documented` | No 'NULL' or 'Undefined' placeholders remain where recoding is documented |
| | `test_outcome_definition` | `is_canceled` equals Canceled plus No-Show |
| | `test_dates` | Arrival dates span exactly the documented window, booking date never after arrival, week numbers match the SQL Server convention, cancellation timing within lead time |
| | `test_duplicates_flagged_not_removed` | Duplicate flags match the count and no rows are removed |
| | `test_adr_and_revenue` | ADR limits and booked revenue rule |
| | `test_processed_file_matches_pipeline` | Stored processed table equals a fresh run |
| `test_stats.py` | `test_wilson_matches_statsmodels`, `test_newcombe_matches_statsmodels`, `test_odds_ratio_matches_statsmodels` | Interval and odds-ratio helpers agree with reference implementations |
| | `test_cluster_interval_reduces_to_iid_with_singleton_clusters`, `test_cluster_interval_widens_when_rows_move_together` | Cluster-robust interval equals the standard one with singleton clusters and is wider for correlated rows |
| | `test_cluster_risk_difference_point_estimate`, `test_cluster_ratio_estimate` | Point estimates equal hand calculations |
| | `test_threshold_from_costs` | Threshold = C_FP / (C_FP + C_FN) |
| `test_modelling.py` | `test_no_feature_set_uses_outcome_or_checkin_columns` | No feature set contains outcome or check-in columns |
| | `test_main_model_excludes_post_booking_fields_and_country` | Main model excludes post-booking fields and country |
| | `test_time_split_is_strictly_ordered` | All training arrivals precede all test arrivals |
| | `test_forward_chaining_folds_never_look_ahead` | Each fold trains only on earlier arrivals, and duplicates do not cross a boundary |
| | `test_confusion_and_capture_on_toy_data` | Confusion and capture tables on a hand-calculable example |
| | `test_saved_predictions_are_test_period_and_reproduce_metrics` | Saved predictions cover the test period and reproduce the stored metrics |
| | `test_main_model_beats_baselines_and_leaky_variants_are_flagged` | Main model outperforms baselines; leaky variants carry the not-usable flag |
| `test_scenarios.py` | `test_intervention_value_by_hand`, `test_late_release_frame`, `test_expand_to_nights_and_buffer` | Scenario arithmetic, late-release frame and buffer logic on hand-calculable data |
| `test_results_and_docs.py` | `test_cross_tool_validation_passed` | Every row of `results/cross_validation.csv` passed |
| | `test_headline_rates_recomputed_from_raw_csv` | Pure-Python recount of the raw file matches headline rates |
| | `test_every_headline_has_an_existing_source` | Each headline metric points to an existing source file |
| | `test_documents_quote_pipeline_numbers` | Numbers quoted in documents match pipeline outputs |
| | `test_documents_reference_existing_visuals` | Linked visuals exist |
| | `test_notebooks_executed_cleanly_and_carry_no_machine_metadata` | Notebooks have outputs, no errors and no machine-specific metadata |
| | `test_no_absolute_machine_paths_in_text_files` | No absolute machine paths in text files |

## 4. Known residual risks

- Exact duplicates cannot be classified as errors or real bookings; all headline rates are reported both ways.
- The Non Refund pattern is robust to every stratification available but its cause is not identifiable from this data.
- Scenario outputs rest on unmeasured assumptions and are not savings estimates.
