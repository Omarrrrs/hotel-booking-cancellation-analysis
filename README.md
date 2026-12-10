# Hotel Booking Cancellations: Risk Drivers and Revenue Protection

Quantifies how much booked room revenue sits on bookings that are later cancelled, shows what predicts cancellation, tests whether a booking-time risk score is good enough to act on, and sizes targeted policies as explicitly labelled scenarios.

![Summary dashboard](visuals/00_summary_dashboard.png)

## At a glance

| | |
|---|---|
| **Business problem** | A large share of booked room revenue is attached to bookings that are later cancelled (or no-shows). This weakens forecasts and leaves rooms unsold when the release comes late. |
| **Scenario** | Simulated and independently formulated on a public dataset. No hotel or organisation commissioned this work. The stakeholders and policy options are my own framing (see [docs/business_understanding.md](docs/business_understanding.md)). |
| **Dataset** | 119,390 real bookings from two anonymised Portuguese hotels (City Hotel, Lisbon; Resort Hotel, Algarve), arrivals July 2015 to August 2017. CC BY 4.0. |
| **Tools** | Python 3.12, pandas, SciPy, statsmodels, scikit-learn, Jupyter, SQLite (independent cross-check), pytest |
| **Top recommendation** | Pilot a capped reconfirmation or deposit request aimed at the highest-scored bookings, as a measured experiment, before any wider rollout. |

**Key findings**

1. The City Hotel cancels **41.7%** of bookings (95% CI 40.5%-43.0%) and the Resort Hotel **27.8%** (26.7%-28.8%); on de-duplicated rows the rates are 30.0% and 23.5%. Booked revenue attached to cancelled bookings is **9.7M** (41.7% of booked revenue in the latest 12 months, currency not stated by the source). This is revenue at risk, not lost revenue, because resale is not recorded.
2. About **70%** of at-risk revenue is released more than 30 days before arrival, which leaves time to resell. Only about **9%** is released late or is a no-show.
3. Lead time is the strongest booking-time association. City Hotel cancellation rises from **12%** (0-7 days) to **63%** (181-365 days); the adjusted odds ratio for 181-365 days is **5.0** in the City Hotel and **10.1** in the Resort Hotel. Repeat guests have an adjusted odds ratio of about **0.13** (City) and **0.12** (Resort).
4. "Non Refund" bookings cancel **99.4%** of the time, the opposite of the policy's intent. This is a data and contract artefact, not a customer behaviour: **97%** are offline groups or travel-agent contracts concentrated in Portugal, and **93%** are exactly identical rows. I treat it as a data-quality finding, not a policy lever.
5. A logistic regression using booking-time fields only scores **ROC-AUC 0.810** (95% CI 0.799-0.822) on later arrivals, against 0.727 for a simple rate-lookup rule. A gradient-boosting benchmark (ROC-AUC 0.816) adds only **0.006** AUC, so the interpretable model is kept.
6. In the capped-capacity scenario, contacting the top-scored 20% of eligible bookings yields a net value about **2.6 times** that of contacting a random 20% (100k vs 38k). These are scenario outputs under stated assumptions, not forecasts of real savings.

## Business problem and objectives

Hotels sell perishable room-nights. Cancellations hurt twice: they degrade demand forecasts and they leave rooms empty when released late. The objective is to give a revenue-management team evidence to decide whether, where and how to respond.

1. Size the cancellation problem by hotel, month and release timing.
2. Identify which booking-time characteristics are associated with cancellation, and test apparent drivers for confounding.
3. Test whether at-risk bookings can be flagged when the booking is made, without using information that only exists later.
4. Translate the score into policy scenarios with explicit assumptions and sensitivity analysis.

## Business questions

| # | Question | Stakeholder |
|---|---|---|
| Q1 | What are cancellation rates by hotel and arrival month, and how much room revenue is attached to cancelled bookings? | Revenue manager |
| Q2 | Which characteristics known at booking time are associated with cancellation? | Revenue and distribution managers |
| Q3 | Can at-risk bookings be flagged when the booking is made? | Revenue manager, front office |
| Q4 | What would a targeted reconfirmation/deposit policy or an overbooking buffer imply? | Revenue manager |

Definitions, KPIs, hypotheses and scope are in [docs/business_understanding.md](docs/business_understanding.md).

## Data and source

- **Source:** Antonio, de Almeida and Nunes (2019), *Hotel booking demand datasets*, Data in Brief, 22, pp. 41-49, https://doi.org/10.1016/j.dib.2018.11.126. Real property-management-system data with hotel and customer identifiers removed.
- **Copy used:** the combined `hotels.csv` from TidyTuesday, 2020-02-11 (https://github.com/rfordatascience/tidytuesday/tree/main/data/2020/2020-02-11). TidyTuesday converted column names to snake_case, added a `hotel` column and stacked the two files.
- **Licence:** CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/). The raw file is redistributed here with attribution; see [data/README.md](data/README.md). Further changes made in this project are documented in `docs/`.
- **Grain:** one row is one booking (not one guest or stay). There is no booking ID, and 31,994 rows are exact duplicates of another row, so every headline is also reported on de-duplicated rows.
- Provenance, collection method and limits: [docs/data_provenance.md](docs/data_provenance.md).

## Methodology

- **Data quality first.** Checksum-verified raw file, a profiled and audited cleaning step with row counts per operation, and a documented judgement on duplicates (a large share look like genuine group and contract bookings, so analyses are shown with and without them).
- **Uncertainty everywhere.** Wilson and cluster-robust confidence intervals, Holm adjustment across 52 univariate tests, effect sizes (risk difference, odds ratio, Cramer's V), and Mantel-Haenszel stratification to test confounding.
- **Leakage prevention.** Fields known only after booking or at departure (`reservation_status`, `reservation_status_date`, `assigned_room_type`) are excluded. Fields that can change after booking (booking changes, special requests, parking, waiting list) are excluded from the main model and tested separately to show how much they would inflate performance (AUC 0.851 with them versus 0.810 without).
- **Time-based validation.** Train on earlier arrivals (78,703 rows), test on later arrivals (40,687 rows), with forward-chaining cross-validation inside the training period to choose regularisation.
- **Baselines and calibration.** Majority class, a rate-lookup rule, interpretable logistic regression, and a gradient-boosting benchmark; ROC-AUC, PR-AUC, Brier score and calibration reported.
- **Independent validation.** Headline rates and revenue-at-risk are recomputed with SQLite and numpy ([sql/cross_validation.sql](sql/cross_validation.sql), `scripts/cross_validate.py`) and covered by tests.

Details: [docs/methodology.md](docs/methodology.md) and [docs/validation.md](docs/validation.md).

## Key findings in charts

**Cancellation rate by arrival month and hotel (Q1)**

![Cancellation rate by month](visuals/02_cancellation_rate_by_month.png)

**When at-risk revenue is released (Q1)**

![Revenue at risk by release timing](visuals/03_revenue_at_risk_by_timing.png)

**Adjusted odds ratios for booking-time characteristics (Q2)**

![Adjusted odds ratios](visuals/06_adjusted_odds_ratios.png)

**Model comparison on later arrivals (Q3)**

![Model comparison](visuals/07_model_comparison.png)

**Reconfirmation scenario (Q4, assumption-based)**

![Reconfirmation scenario](visuals/10_reconfirmation_scenario.png)

The other figures (duplicates, lead time, within-segment Non Refund check, gains, calibration, overbooking trade-off) are in [visuals/](visuals/).

## Recommendations

| Priority | Action | Evidence | Success measure |
|---|---|---|---|
| Short term | Pilot reconfirmation or deposit requests on a capped share of the highest-scored eligible bookings, with a randomly held-out control group. | Top 20% of scores captures 42% of cancellations at 81% precision (lift 2.1); targeted contact was worth about 2.6 times random contact in the scenario. | Measured effectiveness versus the scenario break-even of about 2.9%. |
| Short term | Report cancellation rate per hotel, with confidence intervals, and flag exact-duplicate rows in the extract. | 41.7% vs 27.8% pooled rate is dominated by one hotel; 27.5% pooled on de-duplicated rows versus 37.0% raw. | KPI definitions agreed and documented. |
| Medium term | Review how Non Refund and group/contract bookings are recorded in the PMS before using deposit type as a signal. | 99.4% cancelled, 93% identical rows, 97% in offline groups or travel-agent contracts. | Deposit-type field validated against contract terms. |
| Medium term | Collect resale outcomes, intervention effectiveness and walk costs so Q4 scenarios can be replaced by measured values. | These inputs are assumptions, not data. | Scenario inputs replaced by observed ones. |
| Long term | Evaluate a late-release overbooking buffer only under a walk budget. | Late releases are about 5-8% of bookings; the model adds little over a constant buffer at equal walks (2,148 vs 2,113 room-nights recovered at 250 walks). | Recovered room-nights per walked guest. |

## Limitations

- Two hotels in Portugal, 2015-2017; results do not generalise to other properties or periods.
- Observational data: associations, not causes. Policy effectiveness, resale, capacity and walk costs are not in the data, so Q4 is scenario analysis only.
- Revenue is ADR x nights; the currency is not stated, and booked revenue at risk is not lost revenue.
- Exact duplicate rows cannot be separated into genuine group bookings and record duplication without a booking ID. Reported ranges cover both views.
- Model performance falls on de-duplicated rows (AUC 0.757) and on rows without a deposit (0.743); the headline 0.810 should be read with that in mind.
- The first and last months are partial and coverage differs by hotel.

## Notebooks

| Notebook | Purpose |
|---|---|
| [01_data_quality.ipynb](notebooks/01_data_quality.ipynb) | Profiling, duplicate analysis, validity checks and the cleaning audit. |
| [02_eda.ipynb](notebooks/02_eda.ipynb) | Q1: rates, revenue at risk, timing, seasonality and segment mix. |
| [03_statistical_inference.ipynb](notebooks/03_statistical_inference.ipynb) | Q2: tests, effect sizes, adjusted odds ratios, Non Refund investigation. |
| [04_cancellation_model.ipynb](notebooks/04_cancellation_model.ipynb) | Q3: baselines, logistic regression, boosting benchmark, leakage tests, calibration. |
| [05_policy_scenarios.ipynb](notebooks/05_policy_scenarios.ipynb) | Q4: reconfirmation and overbooking scenarios with sensitivity analysis. |

## Repository structure

```text
hotel-booking-cancellation-analysis/
├── README.md
├── run_all.py          one command rebuilds everything
├── requirements.txt
├── data/               raw/ (checksum-verified), processed/, sample/
├── docs/               business understanding, provenance, dictionary, quality, cleaning, methodology, validation
├── notebooks/          01-05, executed top to bottom
├── reports/            final report (Markdown source and PDF)
├── results/            every number quoted here, as CSV
├── scripts/            download_data.py, cross_validate.py, build_report_pdf.py
├── sql/                independent cross-check queries
├── src/hotel_cancellation/   cleaning, features, stats, modelling, scenarios, plotting
├── tests/              pytest suite
└── visuals/            figures used in the report and this README
```

## Reproduce

Requires Python 3.12. The PDF step also needs Google Chrome; use `--skip-pdf` without it.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

python run_all.py              # verify and clean data, run notebooks 1-5, cross-check, tests, PDF
python run_all.py --skip-pdf   # same, without the PDF
python run_all.py --only 03    # one notebook (after a full run has produced data/processed/)
python scripts/download_data.py   # optional: restore or verify the raw file against the public source
```

`run_all.py` verifies the raw file checksum, writes `data/processed/` and the cleaning audit, executes the notebooks in place (writing `results/` and `visuals/`), recomputes headline numbers independently with SQLite and numpy, runs `pytest`, and renders the report.

## Documentation

- Report: [reports/final_report.pdf](reports/final_report.pdf)
- [Business understanding](docs/business_understanding.md)
- [Data provenance](docs/data_provenance.md)
- [Data dictionary](docs/data_dictionary.md)
- [Data quality report](docs/data_quality_report.md)
- [Cleaning log](docs/cleaning_log.md)
- [Methodology](docs/methodology.md)
- [Validation](docs/validation.md)

## References and acknowledgements

- Antonio, N., de Almeida, A. and Nunes, L. (2019) 'Hotel booking demand datasets', *Data in Brief*, 22, pp. 41-49. Available at: https://doi.org/10.1016/j.dib.2018.11.126 (Accessed: 10 December 2026). Licensed under CC BY 4.0.
- TidyTuesday (2020) Week 7, 11 February 2020, Data Science Learning Community. Available at: https://github.com/rfordatascience/tidytuesday/tree/main/data/2020/2020-02-11 (Accessed: 10 December 2026).

Data attribution: Antonio, de Almeida and Nunes (2019), CC BY 4.0. Changes by TidyTuesday: snake_case column names, a `hotel` column added, two files stacked. Further cleaning in this project is described in `docs/`. The full reference list is in the report.

Author: Omarrrrs.
