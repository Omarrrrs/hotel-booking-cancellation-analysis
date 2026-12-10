# Hotel Booking Cancellations: Risk Drivers and Revenue Protection

**Subtitle:** Sizing the problem, identifying drivers, scoring risk at booking time and testing policy scenarios

**Author:** Omarrrrs
**Date:** December 2026
**Status:** Independent portfolio project - simulated business scenario on public data

*The business scenario is independently formulated on a public dataset. No hotel or organisation commissioned this work, and the stakeholders and policy options are my own framing.*

---

## Executive summary

**Problem.** Hotels sell perishable room-nights. A booking that is cancelled, particularly late, weakens demand forecasts and can leave a room unsold. This report uses 119,390 real bookings from two anonymised Portuguese hotels (a City Hotel in Lisbon and a Resort Hotel in the Algarve, arrivals July 2015 to August 2017) to give a revenue-management team evidence on whether, where and how to respond.

**Key findings**

1. **Size.** The City Hotel cancels 41.7% of bookings (95% CI 40.5%-43.0%) and the Resort Hotel 27.8% (26.7%-28.8%); pooled, 37.0%. Cancellations include no-shows. In the latest 12 months (September 2016 to August 2017), booked room revenue attached to cancelled bookings was 9.7M of 23.2M (41.7%; currency not stated by the source). This is booked revenue at risk, not lost revenue, because resale is not recorded.
2. **Timing.** About 70% of at-risk revenue is released more than 30 days before arrival, which leaves time to resell. Only about 9% is released within 7 days or is a no-show.
3. **Drivers.** Lead time is the strongest booking-time association. City Hotel cancellation rises from 12% (0-7 days) to 63% (181-365 days). The adjusted odds ratio for 181-365 days versus 0-7 days is 5.0 (City) and 10.1 (Resort). Repeat guests have adjusted odds ratios of about 0.13 (City) and 0.12 (Resort).
4. **A data artefact, not a lever.** "Non Refund" bookings cancel 99.4% of the time, the opposite of the policy's intent. 97% are offline groups or travel-agent contracts, concentrated in Portugal, and 93% are exactly identical rows. I treat this as a data and contract-recording finding.
5. **Prediction.** A logistic regression using booking-time fields only scores ROC-AUC 0.810 (95% CI 0.799-0.822) on later arrivals, against 0.727 for a simple rate-lookup rule. A gradient-boosting benchmark adds only 0.006. Performance falls to 0.757 on de-duplicated rows, so the headline should be read with that range.
6. **Scenario.** Under stated assumptions, contacting the top-scored 20% of eligible bookings is worth about 2.6 times as much as contacting a random 20% (100k versus 38k). These are scenario outputs, not forecasts of savings.

**Top recommendations**

- Pilot a capped reconfirmation or deposit request on the highest-scored eligible bookings, with a randomly held-out control group, before any wider rollout (break-even effectiveness is about 2.9% of flagged cancellations under base assumptions).
- Report cancellation rates per hotel with confidence intervals and flag duplicate rows in the extract.
- Review how Non Refund and group bookings are recorded before using deposit type as a signal.
- Collect resale outcomes, intervention effectiveness and walk costs so the scenarios can be replaced by measured values.

---

## Table of contents

1. Introduction
2. Background and context
3. Data description and acquisition
4. Methodology
5. Exploratory data analysis
6. Business analysis and results (Q1 to Q4)
7. Discussion
8. Recommendations
9. Conclusion

References; Appendix A (data dictionary summary); Appendix B (cleaning audit); Appendix C (validation summary)

---

## 1. Introduction

### 1.1 Business background and problem statement

Cancellations hurt a hotel twice. They degrade the demand forecasts on which pricing and inventory decisions rest, and when they arrive late they leave rooms unsold. Hotels often respond with rigid cancellation policies or overbooking, which carry their own revenue and reputation risks (Antonio, de Almeida and Nunes, 2017a).

### 1.2 Aim, objectives and business questions

The aim is to give a revenue-management team evidence to decide whether, where and how to respond to cancellations.

| # | Business question | Stakeholder |
|---|---|---|
| Q1 | What are cancellation rates by hotel and arrival month, and how much room revenue is attached to cancelled bookings? | Revenue manager |
| Q2 | Which characteristics known at booking time are associated with cancellation? | Revenue and distribution managers |
| Q3 | Can at-risk bookings be flagged when the booking is made? | Revenue manager, front office |
| Q4 | What would a targeted reconfirmation or deposit policy, or an overbooking buffer, imply? | Revenue manager |

### 1.3 Scope

In scope: two hotels, arrivals 1 July 2015 to 31 August 2017, room revenue only (ADR x nights). Out of scope: ancillary revenue, competitor prices, causal estimation of policy effects, and any claim that results generalise beyond these two properties. Definitions, KPIs and hypotheses are in `docs/business_understanding.md`.

---

## 2. Background and context

Yield management allocates fixed, perishable capacity, including hotel rooms, to different demand types to maximise revenue (Kimes, 1989; Talluri and van Ryzin, 2004). Revenue-management systems must account for cancellations and no-shows, and the predictors of cancellation change across the booking horizon (Romero Morales and Wang, 2010).

The dataset's authors developed it to build cancellation-prediction models; Antonio, de Almeida and Nunes (2017a) argue that better predictions improve net-demand forecasts, cancellation policies and overbooking tactics. A PMS-integrated classifier was deployed in two hotels with A/B testing, and bookings the hotels contacted cancelled less than those they did not (Antonio, de Almeida and Nunes, 2017b). That evidence is why Q4 frames "act on high-risk bookings" as a policy worth testing, but this report does not reproduce or claim such effects. Independent evidence from a Finnish hotel chain reports a far lower overall cancellation rate (8%) than seen here (Falk and Vieru, 2018), a reminder that these two Portuguese hotels are not representative of the industry.

The analytical framework is: size the problem (Q1), explain it with adjusted associations (Q2), test a leakage-safe predictive score on later arrivals (Q3), and translate the score into labelled scenarios with sensitivity analysis (Q4).

---

## 3. Data description and acquisition

**Source.** Antonio, de Almeida and Nunes (2019), *Hotel booking demand datasets*, Data in Brief, 22, pp. 41-49. The data come from the property management systems of two anonymised Portuguese hotels, with hotel and customer identifiers removed. The copy used is the combined `hotels.csv` from TidyTuesday (2020-02-11), which converted column names to snake_case, added a `hotel` column and stacked the two files. **Licence:** CC BY 4.0, with attribution (see the References).

**Grain.** One row is one booking, not one guest or stay. There is no booking ID. The file has 119,390 rows and 32 columns; 31,994 rows are exact duplicates of another row (87,396 distinct). Without an identifier, genuine group or allotment bookings cannot be separated from record duplication, so every headline is reported on all rows and on de-duplicated rows.

**Timing of values.** Values are as of the day before arrival, not at booking time. Fields such as booking changes, special requests, parking, waiting list and country can change or be confirmed after booking and are treated as potential leakage (Section 4).

**Limitations and bias.** Two hotels in one country; pre-2018 data; City Hotel has about twice as many bookings as the Resort Hotel, so pooled rates are dominated by it; July and August appear in three arrival years and other months in two; `is_canceled` includes no-shows; the first and last months are partial. The full dictionary and provenance are in `docs/data_dictionary.md` and `docs/data_provenance.md`; a summary is in Appendix A. The data contain no personal identifiers, and country is the only demographic-type field.

---

## 4. Methodology

**Tools.** Python 3.12 (pandas, SciPy, statsmodels, scikit-learn), Jupyter notebooks run top to bottom, SQLite for independent cross-checks, pytest.

**Cleaning.** The raw file is checksum-verified and never edited. Text placeholders were recoded per the data authors' documentation (agent and company "NULL" to "none", meal "Undefined" to "SC"), 2 implausible ADR values were invalidated, and zero-ADR, zero-night and zero-guest rows were kept and flagged. No rows were dropped. Appendix B gives the audit with records affected per step.

**Duplicates.** Exact duplicates are retained in the main view and removed in a sensitivity view, because a large share appear to be genuine group and contract bookings.

**Statistics.** Wilson and cluster-robust confidence intervals, Holm adjustment across 52 univariate tests, effect sizes (risk difference, odds ratio, Cramer's V), logistic regression with cluster-robust standard errors, and Mantel-Haenszel stratification to test confounding.

**Predictive modelling.** Time-based hold-out: train on arrivals 2015-07-01 to 2016-12-31 (78,703 bookings, 36.2% cancelled), test on 2017-01-01 to 2017-08-31 (40,687 bookings, 38.7% cancelled). Forward-chaining cross-validation (four quarterly folds) selects regularisation. Baselines are a majority-class rule and a rate-lookup rule; the main model is a logistic regression and a gradient-boosting model is a benchmark. Metrics are ROC-AUC with cluster-bootstrap intervals, PR-AUC, Brier score, calibration and top-share capture.

**Leakage control.** `reservation_status`, `reservation_status_date` and `assigned_room_type` are never used. Fields that can change after booking are excluded from the main model and tested separately to show how much they would inflate performance.

**Scenarios.** Policy parameters are labelled assumptions with least-favourable, base and most-favourable values and a break-even analysis (`docs/methodology.md`).

**Validation.** Headline rates and revenue at risk are recomputed with SQLite and numpy and checked against the pipeline within tight tolerances (Appendix C).

---

## 5. Exploratory data analysis

**Duplicates.** About 75% of duplicate rows fall in groups sharing a market segment, consistent with batch bookings; see Figure 1.

![Figure 1. Exact-duplicate rows by segment](../visuals/01_duplicates_by_segment.png)

**Lead time and ADR distributions.** Lead time is strongly right-skewed. ADR is right-skewed with a small mass of zero-rate stays (1,959 rows, kept and flagged) and 2 invalid values (below 0 or above 1,000).

![Figure 2. Lead time and ADR distributions](../visuals/eda_lead_time_and_adr_distributions.png)

**Seasonality.** Cancellation rates differ by arrival month and hotel. The Resort Hotel ranges from 14.8% in January to 33.4% in August. City Hotel rates range from 36.9% (March) to 46.3% (April). Intervals are wide because most months have only two arrival years, so seasonality is suggestive only.

![Figure 3. Cancellation rate by arrival month and hotel](../visuals/02_cancellation_rate_by_month.png)

**Correlation screen.** A screen of numeric fields and the outcome (`results/eda_correlation_screen.csv`) was used to prioritise variables, not to infer cause; fields flagged as post-booking were treated as leakage candidates.

![Figure 4. Correlation screen](../visuals/eda_correlation_screen.png)

---

## 6. Business analysis and results

### 6.1 Q1: How large is the problem?

**Question and rationale.** How much of the booking book is cancelled and how much booked revenue is attached to it? The revenue manager needs the scale and timing to decide whether action is worth it.

**Data and approach.** All rows, with a de-duplicated sensitivity view. Booked revenue = ADR x nights; revenue at risk = booked revenue on cancelled or no-show bookings, in the latest complete 12 months (September 2016 to August 2017). Intervals are Wilson and cluster-robust.

**Assumptions.** Revenue is ADR x nights in an unstated currency. Resale of released rooms is not recorded, so at-risk revenue is an upper bound on lost revenue.

**Results.**

| Hotel | Cancellation rate (all rows) | 95% CI | De-duplicated | Revenue at risk, latest 12 months | Share of booked revenue |
|---|---|---|---|---|---|
| City Hotel | 41.7% | 40.5%-43.0% | 30.0% | 6.5M | 44.6% |
| Resort Hotel | 27.8% | 26.7%-28.8% | 23.5% | 3.2M | 36.9% |
| Both | 37.0% | 36.1%-38.0% | 27.5% | 9.7M (7.0M de-duplicated) | 41.7% (95% CI 40.7%-42.8%) |

Of the 9.7M at risk, about 70% was released more than 30 days before arrival; about 9% was released within 7 days of arrival or was a no-show (Figure 5). Non Refund bookings account for 24.6% of City Hotel at-risk revenue and 4.5% of Resort Hotel's (18% across both hotels).

![Figure 5. At-risk revenue by release timing](../visuals/03_revenue_at_risk_by_timing.png)

**Interpretation.** The problem is large but mostly early: most cancelled revenue leaves with enough time to resell. The City Hotel dominates the pooled figure.

**Validation.** Rates and revenue at risk were reproduced independently in SQLite (all checks pass, Appendix C).

**Implications and action.** Report rates by hotel, with intervals; treat late release (the smaller share) as the specific operational risk; quote ranges covering both duplicate views.

### 6.2 Q2: Which booking-time characteristics are associated with cancellation?

**Question and rationale.** Distribution and revenue managers need to know which segments carry the risk and whether apparent drivers survive adjustment.

**Data and approach.** Univariate tests with effect sizes and Holm correction, then logistic regressions per hotel adjusting jointly for lead time, deposit type, segment, customer type and other booking-time fields, with cluster-robust standard errors.

**Assumptions.** Associations are conditional on the fields included; unmeasured factors (price relative to competitors, events) are not observed.

**Results.** Lead time shows a dose-response pattern (Figure 6). City Hotel cancellation rises from 12.2% (0-7 days) to 31%, 40%, 48% and 63% in the 8-30, 31-90, 91-180 and 181-365 day bands; Resort Hotel from 6.5% to 41% over the same range. Adjusted odds ratios for 181-365 versus 0-7 days are 5.0 (City) and 10.1 (Resort). Online travel-agent bookings have adjusted odds of cancellation 2.4 (City) and 2.5 (Resort) times those of direct bookings. Repeat guests are much less likely to cancel (adjusted OR about 0.13 City, 0.12 Resort), and bookings with 1 or more special requests are less likely to cancel, though requests can be added after booking, so this is not used as a booking-time predictor.

![Figure 6. Cancellation rate by lead time](../visuals/04_cancellation_by_lead_time.png)

![Figure 7. Adjusted odds ratios for booking-time characteristics](../visuals/06_adjusted_odds_ratios.png)

**The Non Refund investigation.** Non Refund bookings cancel 99.4% of the time versus 28.4% for No Deposit. This reverses the policy's intent, so I investigated rather than reported it. Non Refund bookings are 97% offline groups or travel-agent contracts (versus 28% for No Deposit), 97% have country PRT, 93% are exactly identical rows (median batch size 28), and 87% were cancelled more than 30 days ahead. After de-duplication only 1,038 distinct Non Refund rows remain (94.7% cancelled). Within every segment the rate is 95% to above 99% (Figure 8), and a Mantel-Haenszel odds ratio stratified by hotel, segment and lead-time band remains very large (376, 95% CI 303-467). The pattern is therefore not explained by the confounders examined; it is consistent with a recording or contract artefact, but the data cannot say why.

![Figure 8. Non Refund within market segments](../visuals/05_non_refund_within_segments.png)

**Interpretation.** Lead time, repeat-guest status and booking channel are the clearest booking-time associations. Deposit type must not be read as "deposits drive cancellations" or "deposits prevent them".

**Validation.** Results are shown with and without duplicates, adjusted and unadjusted, and with Holm correction.

**Implications and action.** Segment-specific outreach by lead time; validate the deposit-type field against contract terms before using it.

### 6.3 Q3: Can at-risk bookings be flagged at booking time?

**Question and rationale.** If yes, the revenue manager can target contact and plan inventory.

**Data and approach.** Models using only booking-time fields, trained on earlier arrivals and tested on later ones (Section 4).

**Assumptions.** A missed cancellation is assumed to cost twice as much as a needless contact, giving a flag threshold of 1/3 (sensitivity below).

**Results.**

| Model | ROC-AUC (test) | PR-AUC | Brier |
|---|---|---|---|
| Majority class | 0.500 | 0.387 | 0.238 |
| Rate-lookup rule | 0.727 | 0.662 | 0.186 |
| Logistic regression (main) | 0.810 (0.799-0.822) | 0.768 | 0.166 |
| Gradient boosting (benchmark) | 0.816 | 0.772 | 0.164 |
| Logistic + post-booking fields (not usable) | 0.851 | 0.817 | 0.148 |

Gradient boosting adds only 0.006 AUC, so the interpretable logistic model is kept. Including post-booking fields would inflate AUC to 0.851, which shows the cost of leakage. Removing fields that can change after booking (strict booking-time model) gives ROC-AUC 0.808, and removing deposit type gives 0.791, so the ranking does not hinge on either. Scoring the top 20% of bookings captures 42% of cancellations at 81% precision (lift 2.1); the top 50% captures 78%.

![Figure 9. Model comparison on later arrivals](../visuals/07_model_comparison.png)

![Figure 10. Cumulative gains](../visuals/08_cumulative_gains.png)

Calibration is reasonable in the main score range (for example predicted 0.25 versus observed 0.23 in the 0.2-0.3 bin), with the weakest agreement in sparse bins (Appendix figure `visuals/09_calibration.png`). At the 1/3 threshold the confusion matrix is TP 12,181, FP 7,758, FN 3,564, TN 17,184, flagging 49% of bookings with precision 61% and recall 77%; moving the cost ratio from 1 to 5 moves recall from 0.47 to 0.94 and precision from 0.78 to 0.47.

**Interpretation.** A usable ranking, particularly at the top of the score. Performance is lower where the signal is harder: ROC-AUC is 0.757 on de-duplicated rows and 0.743 on bookings without a deposit, so the headline 0.810 partly reflects duplicate groups and the Non Refund pattern. By hotel, ROC-AUC is 0.814 (City) and 0.801 (Resort).

**Validation.** Forward-chaining cross-validation; test period never used for tuning; leakage screen of six suspect fields (`results/leakage_screen.csv`).

**Implications and action.** Use the score to rank, not to decide alone; pilot with a control group.

### 6.4 Q4: What would targeted policies imply?

**Question and rationale.** Is acting on the score worth it, and what must be true for it to be?

**Approach.** Scenario A: for no-deposit bookings made more than 7 days ahead, flag those above a score threshold and request reconfirmation or a deposit. Net value = retained revenue - adverse reactions - contact cost. Scenario B: a late-release overbooking buffer scored 7 days before arrival.

**Assumptions (not measured).** Base case: effectiveness 10% of flagged cancellations prevented, resale rate 50%, adverse-reaction rate 1%, contact cost 2 per booking (presumably EUR). Ranges: effectiveness 5% to 25%, resale 25% to 75%, contact cost 0.5 to 5.

**Results.** Scenario A at threshold 0.20 flags 78% of eligible bookings and has a base net value of about 198k. Break-even effectiveness is about 2.9% under base assumptions and rises to 4.6% when resale is 75%. The one-way ranges are wide: net value is 58k at effectiveness 5% and 617k at 25%; 75k at resale rate 75% and 321k at 25%. With limited capacity, contacting the top-scored share beats random contact (Figure 11):

| Capacity (share of eligible) | Targeted net value | Random net value | Ratio |
|---|---|---|---|
| 10% | 57k | 19k | 3.0 |
| 20% | 100k | 38k | 2.6 |
| 30% | 132k | 57k | 2.3 |
| 50% | 174k | 96k | 1.8 |

Contacting everyone has a net value of 191k under the same assumptions, so targeting is attractive mainly when contact capacity is limited or adverse reactions are costly.

![Figure 11. Reconfirmation scenario](../visuals/10_reconfirmation_scenario.png)

Scenario B: 5.2% of active bookings 7 days out were released late in the test period (8.2% in training); the late-release model has ROC-AUC 0.671. At an equal budget of 250 walked room-nights, the model-sized buffer recovers 2,148 room-nights against 2,113 for a constant historical rate, so the model adds little (Figure 12). Across the buffer sizes tested, the model-sized buffer recovers at most 59% of late releases. The scenario assumes a full hotel and resaleable rooms, so it is an upper bound.

![Figure 12. Overbooking trade-off](../visuals/11_overbooking_tradeoff.png)

**Interpretation.** The reconfirmation scenario is positive under most assumptions but is sensitive to effectiveness and resale; it cannot be recommended on these numbers alone. The overbooking buffer gains little from the model.

**Validation.** One-way and two-way sensitivity, break-even analysis and a random-contact comparison.

**Implications and action.** Run a measured pilot; hold overbooking until walk costs are known.

---

## 7. Discussion

**Associations, not causes.** The data are observational. Lead time, channel and repeat status are associated with cancellation after adjustment, but unmeasured factors (price, events, booking purpose) may drive both. The Non Refund result shows how a strong association can be an artefact of how bookings are recorded.

**Limitations.** Two Portuguese hotels, 2015-2017; results should not be generalised to other properties, periods or the post-2020 market. Revenue is ADR x nights with an unstated currency; resale, capacity, intervention effectiveness and walk costs are not in the data, so Q4 is scenario analysis only. Exact duplicates cannot be classified as genuine or erroneous, so ranges are reported on both views. Seasonal estimates rest on two arrival years for most months.

**Uncertainty.** Intervals are reported for rates, odds ratios and AUC. The largest uncertainty is in the Q4 assumptions, whose sensitivity ranges span an order of magnitude in net value.

**Bias.** The sample is two hotels that agreed to share data; City Hotel dominates pooled figures; values are as of the day before arrival, so some fields reflect later information; Non Refund rows concentrate in duplicated batches, inflating apparent signal in the model.

**Relation to prior work.** The strong role of lead time and the usefulness of prediction are consistent with the dataset authors' work (Antonio, de Almeida and Nunes, 2017a; 2019b), though those studies used different data and designs, so numbers are not comparable. The much lower cancellation rate in a Finnish chain (Falk and Vieru, 2018) cautions against transferring rates.

---

## 8. Recommendations

All benefits are described qualitatively or as labelled scenarios; no savings are claimed.

| Priority | Recommendation | Evidence | Action | Expected benefit | Difficulty | Risks | Stakeholders | Success measure |
|---|---|---|---|---|---|---|---|---|
| Short term | Pilot capped reconfirmation or deposit requests | Top 20% of scores captures 42% of cancellations at 81% precision; targeted contact about 2.6x random in the scenario | Contact top-scored eligible no-deposit bookings with a random control group | Earlier release or retention of at-risk revenue, to be measured | Medium | Guest irritation; effect may be below break-even | Revenue manager, front office | Measured effectiveness versus scenario break-even of about 2.9% |
| Short term | Report rates per hotel with confidence intervals; flag duplicates | 41.7% vs 27.8%; 27.5% de-duplicated vs 37.0% raw | Standardise KPI definitions and extract checks | More reliable forecasts and reporting | Low | Definitions may differ between systems | Revenue manager, analytics | KPI definitions agreed and documented |
| Medium term | Review Non Refund and group recording in the PMS | 99.4% cancelled, 93% identical rows, 97% offline groups or agent contracts | Validate deposit field against contract terms | Trustworthy deposit signal | Medium | Requires PMS and contract access | Distribution manager, IT | Deposit field validated |
| Medium term | Collect resale outcomes, intervention results and walk costs | These inputs are assumptions here | Add fields and log interventions | Replace scenarios with measured values | Medium | Data capture effort | Revenue manager, IT | Scenario inputs replaced by observed ones |
| Long term | Evaluate a late-release overbooking buffer under a walk budget | Late releases about 5-8%; model adds little over a constant buffer (2,148 vs 2,113 room-nights at 250 walks) | Trial with strict walk limits | Recovered room-nights, to be measured | High | Guest relocation costs and reputation | Revenue manager, general manager | Recovered room-nights per walked guest |

---

## 9. Conclusion

Cancellations are common and costly in this dataset: 37.0% of bookings and 41.7% of booked room revenue in the latest year, concentrated at the City Hotel, although most at-risk revenue is released with more than 30 days' notice. Lead time and repeat-guest status are the clearest booking-time associations. A leakage-safe logistic model ranks bookings usefully (ROC-AUC 0.810 on later arrivals, 0.757 on de-duplicated rows), and a simple score beats random targeting in the scenarios. The Non Refund finding is a data-quality lesson rather than a policy insight.

The objectives were met for Q1 to Q3 within the limits of the data. Q4 is a set of assumption-based scenarios and cannot establish real savings. Future work: obtain resale and intervention data, run a controlled pilot, add price and event context, and test on other properties and periods.

---

## References

Antonio, N., de Almeida, A. and Nunes, L. (2017a) 'Predicting hotel booking cancellations to decrease uncertainty and increase revenue', *Tourism & Management Studies*, 13(2), pp. 25-39. Available at: https://doi.org/10.18089/tms.2017.13203.

Antonio, N., de Almeida, A. and Nunes, L. (2017b) 'Predicting hotel bookings cancellation with a machine learning classification model', in *2017 16th IEEE International Conference on Machine Learning and Applications (ICMLA)*. Cancun: IEEE, pp. 1049-1054. Available at: https://doi.org/10.1109/ICMLA.2017.00-11.

Antonio, N., de Almeida, A. and Nunes, L. (2019) 'Hotel booking demand datasets', *Data in Brief*, 22, pp. 41-49. Available at: https://doi.org/10.1016/j.dib.2018.11.126 (Accessed: 10 December 2026). Licensed under CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/).

Antonio, N., de Almeida, A. and Nunes, L. (2019b) 'Big data in hotel revenue management: exploring cancellation drivers to gain insights into booking cancellation behavior', *Cornell Hospitality Quarterly*, 60(4), pp. 298-319. Available at: https://doi.org/10.1177/1938965519851466.

Falk, M. and Vieru, M. (2018) 'Modelling the cancellation behaviour of hotel guests', *International Journal of Contemporary Hospitality Management*, 30(10), pp. 3100-3116. Available at: https://doi.org/10.1108/IJCHM-08-2017-0509.

Kimes, S.E. (1989) 'Yield management: a tool for capacity-considered service firms', *Journal of Operations Management*, 8(4), pp. 348-363. Available at: https://doi.org/10.1016/0272-6963(89)90035-1.

Romero Morales, D. and Wang, J. (2010) 'Forecasting cancellation rates for services booking revenue management using data mining', *European Journal of Operational Research*, 202(2), pp. 554-562. Available at: https://doi.org/10.1016/j.ejor.2009.06.006.

Talluri, K.T. and van Ryzin, G.J. (2004) *The theory and practice of revenue management*. International Series in Operations Research & Management Science. Springer US. Available at: https://doi.org/10.1007/b139000.

TidyTuesday (2020) *Week 7, 11 February 2020*. Data Science Learning Community. Available at: https://github.com/rfordatascience/tidytuesday/tree/main/data/2020/2020-02-11 (Accessed: 10 December 2026).

Data changes by TidyTuesday: snake_case column names, a `hotel` column added, two files stacked. Further cleaning in this project is documented in `docs/`.

---

## Appendix A: Data dictionary summary

Full dictionary: `docs/data_dictionary.md`.

| Field group | Examples | Meaning and caveat |
|---|---|---|
| Outcome | `is_canceled` | 1 = cancelled or no-show; 0 = stayed |
| Booking-time | `lead_time`, `market_segment`, `customer_type`, `deposit_type`, `is_repeated_guest`, `previous_cancellations` | Used in the main model; deposit type is derived from payments up to arrival or cancellation, so treat with care |
| Possibly post-booking | `booking_changes`, `total_of_special_requests`, `required_car_parking_spaces`, `days_in_waiting_list`, `country` | Excluded from the main model; tested separately |
| Never used | `reservation_status`, `reservation_status_date`, `assigned_room_type` | Known only after the outcome or at check-in |
| Revenue | `adr`, nights | Booked revenue = ADR x nights; currency not stated |

## Appendix B: Cleaning audit

No rows were dropped (119,390 before and after).

| Step | Operation | Records affected |
|---|---|---|
| 2 | Impute children 'NA' to 0 and flag | 4 |
| 5 | Recode agent 'NULL' to 'none' | 16,340 |
| 6 | Recode company 'NULL' to 'none' | 112,593 |
| 7 | Recode country 'NULL' to 'UNK' | 488 |
| 8 | Recode meal 'Undefined' to 'SC' | 1,169 |
| 9 | Keep market_segment 'Undefined' as own level | 2 |
| 10 | Keep distribution_channel 'Undefined' as own level | 5 |
| 11 | Invalidate ADR outliers (below 0 or above 1,000) | 2 |
| 12 | Flag zero ADR (kept) | 1,959 |
| 13 | Flag zero-night stays (kept) | 715 |

Remaining steps are in `results/cleaning_audit.csv` and `docs/cleaning_log.md`.

## Appendix C: Validation summary

| Check | Result |
|---|---|
| Raw rows and columns | 119,390 rows, 32 columns: pass |
| Rows after cleaning | 119,390 (none dropped): pass |
| Arrival dates outside 2015-07-01 to 2017-08-31 | 0: pass |
| Exact duplicate rows flagged | 31,994: pass |
| Bookings and cancellation rates by hotel, all rows and de-duplicated, SQLite versus pipeline | All pass (differences below 1e-6) |
| Booked revenue and revenue at risk, September 2016 to August 2017, by hotel and pooled | All pass, differences 0 for revenue |
| Time-split integrity | Duplicate rows never straddle the train/test boundary (tested) |

Details: `results/cross_validation.csv`, `results/data_quality_checks.csv` and `docs/validation.md`.
