# Methodology

Scenario note: the business scenario (revenue-management team of a two-property hotel group in Portugal) is independently formulated on a public dataset. No organisation commissioned this work. Data facts and references come from `docs/data_provenance.md`.

## 1. Approach

Four business questions are answered in sequence, each in its own notebook (executed top to bottom with saved outputs), with reusable logic in `src/hotel_cancellation/`:

| Notebook | Question | Result files |
|---|---|---|
| `01_data_quality.ipynb` | Data profiling, cleaning, duplicates | `results/cleaning_audit.csv`, `data_quality_checks.csv`, `duplicate_profile.csv` |
| `02_eda.ipynb` | Q1: size of the problem (rates, revenue at risk) | `results/q1_*.csv` |
| `03_statistical_inference.ipynb` | Q2: associations and confounding | `results/q2_*.csv` |
| `04_cancellation_model.ipynb` | Q3: prediction at booking time | `results/q3_*.csv` |
| `05_policy_scenarios.ipynb` | Q4: policy scenarios | `results/q4_*.csv` |

Outcome: `is_canceled` (cancelled or no-show). "Booked revenue at risk" is ADR x nights of cancelled bookings; it is not lost revenue because rooms may be resold.

## 2. Tools

Python with pandas, NumPy, SciPy, statsmodels and scikit-learn; SQL (SQLite) and a SciPy/NumPy re-scoring script for independent checks; pytest for tests. See `requirements.txt` and `run_all.py` for the full rebuild.

## 3. Cleaning and feature construction

Cleaning is documented in `docs/cleaning_log.md`: no rows are dropped, placeholders are recoded only where the data authors define them, and questionable records are flagged. Derived fields: `arrival_date`, `total_nights`, `booked_revenue`, `is_no_show`, `cancel_timing` (days between cancellation and arrival), analysis bands (lead time 0-7, 8-30, 31-90, 91-180, 181-365, >365 days; stay-length bands) and model transforms (log lead time, log nights, weekend share, previous cancellations capped at 3).

**Non-independence.** Many rows are exact duplicates or belong to same-day group blocks. Every row is therefore assigned a `booking_batch_id` (same hotel, arrival date, lead time, segment, channel, agent, company, deposit type and customer type). Intervals use cluster-robust standard errors by batch, and results are repeated on the de-duplicated table (87,396 rows).

## 4. Statistical methods (Q1 and Q2)

- **Rates and intervals (Q1).** Wilson score intervals for proportions, plus cluster-robust intervals by booking batch. Revenue-at-risk share is a ratio of totals with a cluster-robust linearised standard error. Comparison periods are 12-month Sep-Aug windows so each calendar month appears once.
- **Association tests (Q2).** Pearson chi-square tests of independence per variable and hotel, with Cramer's V as the effect size and the smallest expected count checked (levels with fewer than 30 bookings in a hotel are excluded so expected counts stay at or above 5). 52 tests (all rows and de-duplicated bases) are adjusted with the Holm procedure.
- **Business contrasts.** Twelve two-group comparisons per hotel (24 rows in `results/q2_contrasts.csv`): risk difference with Newcombe hybrid-score interval and with a cluster-robust interval, odds ratio with a Woolf interval, two-proportion z test. P-values are Holm-adjusted (`p_holm`, `p_cluster_holm`). Mann-Whitney with rank-biserial correlation is available for numeric variables.
- **Effect sizes over p-values.** With roughly 10^5 rows nearly every test is significant (the largest Holm-adjusted p-value among the 52 chi-square tests is 0.0), so interpretation rests on Cramer's V, risk differences and odds ratios.
- **Adjusted associations.** Binomial GLM (logistic) per hotel with cluster-robust standard errors; odds ratios are associations, not causal effects. Terms known only after booking are modelled separately (`results/q2_post_booking_odds_ratios.csv`).
- **Non Refund investigation.** The deposit type label is derived from payments up to cancellation, so its link with cancellation may be partly artefactual. Mantel-Haenszel pooled odds ratios across strata, with a Breslow-Day test of homogeneity, test confounding: strata of hotel x segment x lead-time band (40 strata used) give OR 376.2 (95% CI 302.8-467.3); adding country gives 267.5 (189.9-376.9); adding agent gives 419.1 (301.7-582.3). The gap persists inside every stratum, so confounding by recorded variables does not explain it. Whether it is a recording artefact of the derived label or a genuine group-allotment process cannot be settled with this data (a payment table and rate-plan codes would be needed).

## 5. Cancellation model (Q3)

**Feature timing.** The source records values as of the day before arrival, so feature sets are defined by when information is available (`src/hotel_cancellation/features.py`):

| Set | Content | Use |
|---|---|---|
| core | Lead time, stay length, party size, repeat guest, previous cancellations, ADR, company flag, hotel, month, weekday, meal, segment, channel, customer type, deposit type, room type, agent | Main model |
| strict booking-time | Core without stay length, party size, meal and ADR (can be edited later) | Robustness check |
| core without deposit type | Core minus deposit type | Shows the cost of the group-block marker |
| core + country | Adds country (often confirmed at check-in) | Leakage test only |
| core + post-booking | Adds booking changes, days on waiting list, parking spaces, special requests | Leakage test only |

**Leakage exclusions.** `reservation_status`, `reservation_status_date` (the outcome itself) and `assigned_room_type` (set at check-in) are never used; `check_no_leakage` raises an error if any outcome or batch-identifier column enters a feature list. Post-booking fields (`booking_changes`, `days_in_waiting_list`, `required_car_parking_spaces`, `total_of_special_requests`) can change after the booking is made and are tested separately. The post-booking-variable check (`results/leakage_screen.csv`): no booking with a parking space ever cancelled (0 of 7,416), 15.7% cancellation among bookings with changes versus 40.9% without, and 56.6% cancellation for country PRT versus 23.6% otherwise, so these look recorded on or near arrival. Test ROC-AUC rises from 0.810 (main) to 0.851 with country and 0.851 with the post-booking fields: the improvement is the leakage the design avoids.

**Models.** (1) Majority-rate baseline; (2) rate-lookup rule on hotel x deposit type x lead-time band with shrinkage towards the overall rate; (3) logistic regression (median imputation, standardised numerics, one-hot categories with levels under 200 training rows pooled); (4) histogram gradient boosting as a benchmark only, to quantify what interpretability costs.

**Validation design.**
- Time-based hold-out: train on arrivals 2015-07-01 to 2016-12-31 (78,703 bookings, 36.2% cancelled), test on arrivals 2017-01-01 to 2017-08-31 (40,687 bookings, 38.7% cancelled).
- Forward-chaining cross-validation inside the training period: four folds (2016Q1 to 2016Q4), each training on all earlier arrivals and validating on the next quarter; used to choose regularisation (`results/q3_cv_results.csv`). Duplicate rows share an arrival date, so they never straddle a boundary (tested).
- Metrics: ROC-AUC with cluster-bootstrap intervals, PR-AUC, Brier score, log loss, a calibration table (deciles), top-x% capture and lift, and a confusion matrix. Results by hotel, on de-duplicated rows and for no-deposit bookings are in `results/q3_metrics_by_subset.csv`.
- Main-model test results: ROC-AUC 0.810 (95% interval 0.799-0.822), PR-AUC 0.768, Brier 0.166; the rate rule scores 0.727; gradient boosting 0.816.

**Threshold from labelled cost assumptions.** Assumption (not measured): missing a booking that will cancel costs twice as much as acting on one that would have stayed. A booking is flagged when p x C_FN > (1 - p) x C_FP, that is p > C_FP / (C_FP + C_FN) = 1/3. At 0.333 the confusion matrix on the test period is TP 12,181, FP 7,758, FN 3,564, TN 17,184. Other cost ratios (1, 3, 5) are shown in `results/q3_threshold_sensitivity.csv`.

## 6. Policy scenarios (Q4)

All parameters are assumptions, not measured effects; outputs are scenario values, not forecasts of savings.

**Scenario A, reconfirmation / deposit request** for no-deposit bookings made more than 7 days ahead whose score exceeds a threshold. Net value = retained - adverse - contact cost, where retained = effectiveness x (1 - resale rate) x booked revenue of flagged would-be cancellations, adverse = adverse-reaction rate x (1 - resale rate) x booked revenue of flagged bookings that would have stayed.

| Assumption | Least favourable | Base | Most favourable |
|---|---|---|---|
| Effectiveness (share of flagged cancellations prevented) | 5% | 10% | 25% |
| Adverse-reaction rate | 3% | 1% | 0% |
| Resale rate | 75% | 50% | 25% |
| Contact cost per flagged booking (presumably EUR) | 5 | 2 | 0.5 |

Outputs: threshold sweep, one-way and two-way sensitivity grids, break-even effectiveness, and a limited-capacity comparison of targeting by score versus random contact.

**Scenario B, overbooking buffer.** Seven days before arrival, active bookings are scored for late cancellation or no-show (model trained on earlier arrivals, scored on later ones). For each hotel-night the buffer is floor(alpha x expected late releases) rooms. Upper-bound assumptions: the hotel is full and the extra rooms can be sold. Recovered room-nights = min(buffer, actual late releases); walked room-nights = max(0, buffer - actual). A model-sized buffer is compared with a flat historical rate; a walk-cost of two recovered room-nights is a labelled assumption.

## 7. Validation strategy

Summarised in `docs/validation.md`: row counts and totals at each step, independent recomputation of headline numbers in SQL and in NumPy/SciPy (`results/cross_validation.csv`), unit tests on hand-calculable examples and against reference implementations, leakage and split-order tests, and a document-consistency test that checks quoted numbers against result files.

## 8. Limitations

Observational data from two hotels in Portugal; associations are not causes. Values are as of the day before arrival. Duplicates cannot be resolved with the available columns. Scenario outputs depend on unmeasured assumptions. A controlled pilot is needed before any claim of real savings.
