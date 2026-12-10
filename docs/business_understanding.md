# Business understanding

## Scenario (independently formulated)

This is a **simulated business scenario built on a public dataset**. No hotel or organisation
commissioned the work. The data are real bookings from two anonymised Portuguese hotels published
by Antonio, de Almeida and Nunes (2019a); the stakeholders, decisions and policy options below were
formulated independently to give the analysis a realistic business purpose.

The revenue-management team of a two-property group, one resort hotel in the Algarve and one
city hotel in Lisbon, wants to reduce the revenue impact of booking cancellations.

## Business context

Hotels sell a fixed, perishable stock of room-nights: a room that is empty tonight cannot be sold
tomorrow. Revenue management allocates that capacity across demand types to maximise revenue
(Kimes, 1989). Cancellations undermine it in two ways: they make demand forecasts less accurate,
and they leave rooms empty when they arrive too late to resell. Hotels respond with restrictive
cancellation policies and overbooking, which can themselves cost revenue and reputation if applied
bluntly (Antonio, de Almeida and Nunes, 2017a). Better cancellation predictions are reported to help
with net-demand forecasts, cancellation policies and overbooking (Antonio, de Almeida and Nunes,
2017a; 2019b), and revenue-management systems need to account for both cancellations and no-shows
(Romero Morales and Wang, 2010).

## Business problem, questions, tasks and findings

| Concept | In this project |
|---|---|
| **Business problem** | A large share of booked room revenue is attached to bookings that are later cancelled, which weakens forecasts and leaves rooms unsold when the release comes late. |
| **Business questions** | Q1-Q4 below: how big is the problem, what is it associated with, can it be flagged at booking time, and what would targeted policies imply? |
| **Technical tasks** | Profiling and cleaning the PMS extract, confidence intervals, hypothesis tests, logistic regression, time-based validation, scenario modelling. |
| **Analytical findings** | Statements backed by the outputs in `results/`, for example "the City Hotel cancels 41.7% of bookings". A finding becomes an insight only when it says where, for whom and with what implication. |

## Stakeholders and the decisions they own

| Stakeholder | Decisions the analysis supports |
|---|---|
| **Revenue manager** (primary) | Whether to pilot a reconfirmation / deposit request for high-risk bookings; how aggressive an overbooking buffer should be; how to report the cancellation KPI. |
| **Front-office manager** | Who contacts flagged guests and when; how to handle walked guests if overbooking is used. |
| **Distribution / sales manager** | Terms with online and offline travel agents and group / allotment contracts; whether non-refundable rates are working as intended. |

## Business questions

| # | Question | Why it matters | Who needs it | Decision it informs | KPI / output | Data required | Method | Answerable with this data? |
|---|---|---|---|---|---|---|---|---|
| Q1 | What are the cancellation rates by hotel and arrival month, and how much room revenue is attached to cancelled bookings? | Sizes the problem in the units the business manages and shows where and when it concentrates. | Revenue manager | Whether a policy response is worth designing; how to report the KPI. | Cancellation rate (with 95% CI); booked revenue at risk (ADR x nights of cancelled bookings) and its share; timing of release. | `is_canceled`, `reservation_status(_date)`, arrival date, ADR, nights, hotel. | Rates with Wilson and cluster-robust intervals; ratio estimator for revenue share; de-duplicated sensitivity. | **Yes**, with the caveats that "revenue at risk" is not lost revenue (resale is not recorded) and that the ADR currency is not stated. |
| Q2 | Which characteristics known at booking time are associated with cancellation? | Targets effort and tests whether apparent drivers (e.g. "Non Refund") are real. | Revenue and distribution managers | Who to target; which policies to question. | Rates, risk differences and odds ratios with 95% CIs; Cramér's V. | Booking attributes labelled by when they are known. | Chi-square tests, two-proportion tests, Holm adjustment, logistic regression with cluster-robust errors, Mantel-Haenszel stratification. | **Partly**: associations yes, causes no (observational data, unrecorded contract terms). |
| Q3 | Can at-risk bookings be flagged when the booking is made? | A risk score lets the team act on a small share of bookings. | Revenue manager, front office | Whether a score is good enough to drive a pilot. | ROC-AUC, PR-AUC, Brier score, calibration, confusion matrix at a cost-based threshold, capture of the top x% of scores. | Booking-time fields only; arrival dates for the time split. | Baselines, interpretable logistic regression, gradient-boosting benchmark, forward-chaining CV, hold-out on later arrivals. | **Yes**, within the limits of fields recorded as of the day before arrival. |
| Q4 | What would a targeted reconfirmation/deposit policy or an overbooking buffer imply? | A pilot should only run if plausible conditions make it pay off. | Revenue manager | Whether and how to pilot; which assumptions to measure first. | Net scenario value, break-even effectiveness, recovered vs walked room-nights. | Model scores plus explicit assumptions. | Scenario and sensitivity analysis. | **Only as scenarios**: effectiveness, resale, capacity and walk costs are not in the data. |

## Hypotheses (tested in notebook 03, stated before testing)

- **H1** Cancellation risk increases with lead time.
- **H2** Bookings through online travel agents cancel more than direct bookings.
- **H3** Repeat guests cancel less than first-time guests; guests with previous cancellations cancel more.
- **H4** Non-refundable bookings cancel *less* than bookings without a deposit (the business intent of the policy).
- **H5** Fields recorded after booking (special requests, parking, booking changes) show strong associations that would not be available at booking time (a leakage hypothesis).

## KPIs and definitions

| KPI | Definition |
|---|---|
| Cancellation rate | Bookings with `is_canceled = 1` (cancelled **or no-show**) / all bookings. Reported per hotel; pooled rates are dominated by the City Hotel. |
| No-show rate | Bookings with `reservation_status = No-Show` / all bookings. |
| Booked revenue | ADR x (weekend + week nights), where ADR is valid (0-1,000). Currency not stated by the source; presumably EUR. |
| Booked revenue at risk | Booked revenue of cancelled (incl. no-show) bookings. **Not lost revenue**: released rooms may be resold. |
| Release timing | Days between the cancellation (status date) and the arrival date. |
| Model quality | ROC-AUC (ranking), PR-AUC, Brier score and calibration on later arrivals. |

## Definition of success

1. Q1-Q3 answered with uncertainty stated, and Q4 answered as clearly labelled scenarios.
2. Headline numbers independently re-computed with a second tool (SQL / numpy) and covered by tests.
3. Every recommendation traceable to evidence, with its limitations and a way to measure success.
4. The whole analysis rebuilds from the raw file with one command.

## Scope and exclusions

- **In scope**: the two hotels in the published dataset, arrivals 1 July 2015 to 31 August 2017.
- **Out of scope**: causal estimates of policy effects (requires an experiment); occupancy and
  capacity analysis (room counts are not published); pricing optimisation; customer-level
  analysis (no customer identifiers); generalisation to other hotels or to the post-2020 market.

## Deliverables

- Executed notebooks `notebooks/01`-`05` with narrative, and the reusable package `src/hotel_cancellation/`.
- Result tables in `results/`, charts in `visuals/` (including the one-page summary dashboard).
- Documentation in `docs/` (this file, provenance, data dictionary, data quality, cleaning log,
  methodology, validation).
- The report `reports/final_report.pdf` (source `reports/report.md`) and the README.
- Tests in `tests/` and the independent cross-check `scripts/cross_validate.py`.

## References

See `reports/report.md` (References) for full Harvard citations.
