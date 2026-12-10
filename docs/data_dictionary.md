# Data dictionary

This dictionary covers the 32 columns of `data/raw/hotels.csv` and the columns derived by the
cleaning pipeline (`src/hotel_cancellation/data.py`) and the analysis helpers
(`src/hotel_cancellation/features.py`). Counts come from `results/raw_profile.csv` and
`results/cleaning_audit.csv`. Definitions of source columns follow the data article
(Antonio, de Almeida and Nunes, 2019a); where the article is silent this is stated.

The business scenario in this repository is independently formulated on a public dataset. No
organisation commissioned the work.

## Table-level facts

| Item | Value |
|---|---|
| File | `data/raw/hotels.csv` (TidyTuesday 2020-02-11 combination of the two published hotel files) |
| Dimensions | 119,390 rows x 32 columns (31 original variables plus the `hotel` column added by TidyTuesday) |
| Hotels | City Hotel 79,330 rows; Resort Hotel 40,060 rows |
| Grain | One row = one hotel booking record (one reservation line for a hotel). It is not one guest and not one stay-night. |
| Primary key | **None.** The authors removed hotel and customer identifiers, so there is no booking ID. Rows can only be told apart by their attribute values. |
| Foreign keys | None. The file is a single flat table; the PMS lookup tables (agents, companies, nationalities and so on) were resolved by the authors before publication. |
| Arrival window | 1 July 2015 to 31 August 2017, both hotels |
| Sensitive fields | No names, contact details, payment data or identifiers. `country` (nationality), `agent` and `company` are anonymised codes. Treat `company` and `agent` codes as business-confidential in spirit even though they are numeric. |
| Real or synthetic | Real operational data from two anonymised Portuguese hotels (Antonio, de Almeida and Nunes, 2019a). |
| Currency | Not stated in the article (EUR is plausible but unverified). Money values are reported as "currency units". |

### Missing-value conventions in the raw file

The raw file is read with every column as text so that placeholders stay visible
(`load_raw` in `data.py`). Three different placeholder strings occur:

| Placeholder | Where | Rows | Meaning |
|---|---|---|---|
| `NULL` | `agent` | 16,340 | Not applicable: the booking did not come through a travel agent (authors' definition) |
| `NULL` | `company` | 112,593 | Not applicable: no company attached (authors' definition) |
| `NULL` | `country` | 488 | Not covered by the authors' not-applicable rule; treated here as **unknown** |
| `NA` | `children` | 4 | Genuinely missing (all City Hotel). The authors state the system has no missing data, so whether this is from the source or from parsing is unknown |
| `Undefined` | `meal` | 1,169 | Same as `SC`, no meal package (authors' definition) |
| `Undefined` | `market_segment` | 2 | Not documented |
| `Undefined` | `distribution_channel` | 5 | Not documented |

No column contains empty strings (`n_empty` = 0 everywhere in `raw_profile.csv`).

## Source columns

Type shows the type after cleaning. "Relevance" says how the column is used in the four business
questions: Q1 cancellation rate and revenue at risk, Q2 drivers, Q3 prediction, Q4 operating
scenarios.

| Column | Business meaning | Type | Unit / allowed values | Missing / placeholder | Examples (most frequent) | Analytical relevance | Quality concerns |
|---|---|---|---|---|---|---|---|
| `hotel` | Property: Resort Hotel (Algarve resort region) or City Hotel (Lisbon) | text | `City Hotel`, `Resort Hotel` | none | City Hotel (79,330) | Stratifier in every analysis; hotels have different price levels and cancellation rates | Only two hotels, so findings do not generalise to other properties |
| `is_canceled` | Outcome flag: 1 if the booking did not end in a stay | integer 0/1 | 0 = stayed, 1 = cancelled **or no-show** | none | 0 (75,166); 1 (44,224) | Target variable (Q1 to Q4) | Includes no-shows (1,207); verified against `reservation_status`, 0 disagreements |
| `lead_time` | Days between booking entry and arrival | integer | days, 0 to 737 | none | 0 (6,345); 1 (3,460) | Strong driver; basis of the booking date and cancel-timing analysis | Long tail; bookings created on the arrival day have value 0 |
| `arrival_date_year` | Year of arrival | integer | 2015 to 2017 | none | 2016 (56,707) | Component of `arrival_date` | Window covers 2015 from July and 2017 to August only |
| `arrival_date_month` | Month name of arrival | text | `January` to `December` | none | August (13,877) | Seasonality; component of `arrival_date` | July and August occur in three years, other months in two |
| `arrival_date_week_number` | Week of the year of arrival | integer | 1 to 53 | none | 33 (3,580) | Not used in models | Follows the SQL Server `DATEPART(week)` convention (Sunday start, week 1 contains 1 January), not ISO 8601; this matches 100% of rows, but the convention is an inference rather than a documented fact |
| `arrival_date_day_of_month` | Day of the month of arrival | integer | 1 to 31 | none | 17 (4,406) | Component of `arrival_date` | None found; all dates assemble to valid calendar dates |
| `stays_in_weekend_nights` | Saturday and Sunday nights booked | integer | nights, 0 to 19 | none | 0 (51,998); 2 (33,308) | Stay length, weekend share | May be updated at check-in (authors' caution), so for cancelled bookings it is the last recorded plan |
| `stays_in_week_nights` | Monday to Friday nights booked | integer | nights, 0 to 50 | none | 2 (33,684); 1 (30,310) | Stay length, revenue | Same caution; 715 rows have zero nights in total |
| `adults` | Number of adults | integer | count, 0 to 55 | none | 2 (89,680); 1 (23,027) | Party size | Values above 4 are implausible for one room (flagged); may change at check-in |
| `children` | Number of children | integer after cleaning | count, 0 to 10 | `NA` text in 4 rows, set to 0 and flagged | 0 (110,796); 1 (4,861) | Party composition (`kids`) | The `NA` rows are the only genuinely missing numeric values |
| `babies` | Number of babies | integer | count, 0 to 10 | none | 0 (118,473); 1 (900) | Party composition (`kids`) | Values above 3 are implausible (2 rows, flagged) |
| `meal` | Meal package booked | categorical | `BB` bed and breakfast, `HB` half board, `FB` full board, `SC`/`Undefined` no package | `Undefined` (1,169) recoded to `SC` | BB (92,310); HB (14,463); SC (10,650) | Segment feature; model input | May be updated at check-in |
| `country` | Guest nationality code (ISO 3166-1 alpha-3 style; the article cites the standard inconsistently) | categorical | 3-letter codes, 177 codes plus the placeholder | `NULL` (488) recoded to `UNK` | PRT (48,590); GBR (12,129); FRA (10,415) | Domestic versus international (`is_prt`); tested separately in Q3 | Often only confirmed at check-in, so partly outcome-dependent; PRT cancels at 0.566 versus 0.236 for others (notebook 01 screen) |
| `market_segment` | Market segment of the booking; `TA` travel agents, `TO` tour operators | categorical | Online TA, Offline TA/TO, Groups, Direct, Corporate, Complementary, Aviation, Undefined | `Undefined` (2) kept as own level | Online TA (56,477); Offline TA/TO (24,219); Groups (19,811) | Main segment for Q1/Q2; also where duplicates concentrate | `Undefined` is undocumented |
| `distribution_channel` | Channel through which the booking arrived | categorical | TA/TO, Direct, Corporate, GDS, Undefined | `Undefined` (5) kept as own level | TA/TO (97,870); Direct (14,645) | Segment and model input | `Undefined` is undocumented |
| `is_repeated_guest` | 1 if a customer profile existed before this booking was created | integer 0/1 | 0, 1 | none | 0 (115,580); 1 (3,810) | Loyalty driver | 0 can mean "new" or "no profile linked", so it is a biased measure of loyalty (authors: previous-booking fields are 0 when no profile exists) |
| `previous_cancellations` | Earlier bookings by the same profile that were cancelled | integer | count, 0 to 26 | none | 0 (112,906); 1 (6,051) | Driver; capped at 3 in models | 0 includes "no profile" |
| `previous_bookings_not_canceled` | Earlier bookings by the same profile that were not cancelled | integer | count, 0 to 72 | none | 0 (115,770); 1 (1,542) | Driver; log-transformed in models | Same profile caveat |
| `reserved_room_type` | Room type reserved (code) | categorical | letters (10 values) | none | A (85,994); D (19,201) | Model input | Codes are anonymised; meaning unknown |
| `assigned_room_type` | Room type actually assigned | categorical | letters (12 values) | none | A (74,053); D (25,322) | **Never used as a feature** | Set at or near check-in; differs from reserved type for 14,917 rows, who cancel at 0.054 |
| `booking_changes` | Changes made to the booking from entry into the system until check-in or cancellation | integer | count, 0 to 21 | none | 0 (101,314); 1 (12,701) | Post-booking variant only (Q2, Q3) | Accumulates over time, so it partly reflects the outcome |
| `deposit_type` | Payment status inferred from the transaction table: no payment = No Deposit; payment covering at least the full stay cost = Non Refund; otherwise Refundable | categorical | `No Deposit`, `Non Refund`, `Refundable` | none | No Deposit (104,641); Non Refund (14,587); Refundable (162) | Central to Q2 | It is derived from payments, not from the rate contract, and so is a label recorded around arrival or cancellation; 92.9% of Non Refund rows are exact duplicates |
| `agent` | Identifier of the travel agency that made the booking | categorical code | numeric codes (333 plus placeholder) | `NULL` (16,340) = no agent, recoded `none` | 9 (31,961); 240 (13,922) | Segment; high-cardinality model input; duplicate clustering | Codes are anonymised |
| `company` | Identifier of the company responsible for the booking or payment | categorical code | numeric codes (352 plus placeholder) | `NULL` (112,593) = no company, recoded `none` | 40 (927); 223 (784) | Reduced to `has_company` for modelling | Very sparse |
| `days_in_waiting_list` | Days the booking spent on the waiting list before confirmation | integer | days, 0 to 391 | none | 0 (115,692); 39 (227) | Post-booking variant only | Measured after booking entry |
| `customer_type` | Booking type | categorical | Contract, Group, Transient, Transient-Party | none | Transient (89,613); Transient-Party (25,124) | Segment and model input | None found |
| `adr` | Average daily rate: sum of lodging transactions divided by staying nights | decimal | currency units per night (currency not stated) | none | 62 (3,754); 75 (2,715) | Revenue and revenue at risk | Range -6.38 to 5,400; the article does not say how ADR is filled for cancelled bookings; two values invalidated, 1,959 zeros kept (see quality report) |
| `required_car_parking_spaces` | Parking spaces requested | integer | count, 0 to 8 | none | 0 (111,974); 1 (7,383) | Post-booking variant only | No booking with a parking space cancelled in the leakage screen, so it looks like a check-in-time field |
| `total_of_special_requests` | Special requests registered | integer | count, 0 to 5 | none | 0 (70,318); 1 (33,226) | Post-booking variant only | Can be added after booking |
| `reservation_status` | Last status of the booking | categorical | `Check-Out`, `Canceled`, `No-Show` | none | Check-Out (75,166); Canceled (43,017); No-Show (1,207) | Splits cancellations from no-shows; **never a model input** | It is the outcome itself |
| `reservation_status_date` | Date on which the last status was set | date (text `YYYY-MM-DD` in raw) | 2014-10-17 to 2017-09-14 across the two hotels | none | 2015-10-21 (1,461) | Cancel-timing analysis; **never a model input** | Check-out date should equal arrival plus nights (27 exceptions); one no-show dated well before arrival |

## Derived columns

All derived columns are created in `clean()` (`data.py`) unless the `features.py` function is named.
The processed table (`data/processed/hotels_clean.csv`) has 59 columns and the same 119,390 rows
as the raw file (`results/data_quality_checks.csv`).

### Dates, stay and party

| Column | Definition | Type | Purpose |
|---|---|---|---|
| `arrival_date` | Assembled from year, month name and day | date | Time axis; all 119,390 values valid |
| `arrival_month_num` | Month number of `arrival_date` | integer 1 to 12 | Seasonality |
| `arrival_weekday` | Weekday name of `arrival_date` | text | Model input |
| `booking_date` | `arrival_date` minus `lead_time` days | date | Booking-time view of demand |
| `period_12m` | Label for the two Sep-Aug comparison periods; missing outside them | text | Year-on-year comparison with complete months (July and August are covered in three years) |
| `total_nights` | `stays_in_weekend_nights` + `stays_in_week_nights` | integer | Stay length and revenue |
| `kids` | `children` + `babies` | integer | Party composition |
| `total_guests` | `adults` + `kids` | integer | Zero-guest check |
| `reservation_status_date` (as date) | Parsed to a date type | date | Used for `days_cancelled_before_arrival` |

### Cleaned values, flags and revenue

| Column | Definition | Type | Purpose |
|---|---|---|---|
| `has_agent`, `has_company` | 1 when the raw value was not `NULL` | integer 0/1 | Keep the not-applicable information after recoding |
| `adr_clean` | `adr` set to missing when below 0 or above 1,000 | decimal | Revenue calculations and modelling (`adr_model`) |
| `booked_revenue` | `adr_clean` x `total_nights`; missing when ADR is invalid | decimal | Revenue booked and revenue at risk. It is a booked amount from the recorded plan, not realised revenue |
| `is_no_show` | 1 when `reservation_status` is `No-Show` | integer 0/1 | Separates no-shows (cannot be resold in advance) from cancellations |
| `days_cancelled_before_arrival` | `arrival_date` minus `reservation_status_date`, for `Canceled` rows only | integer days | Timing of cancellations (median 56 days) |
| `cancel_timing` | Band of the above: Not cancelled, >90 days, 31-90 days, 8-30 days, 1-7 days, Same day, No-show | categorical | Revenue at risk by timing, scenarios |
| `dq_children_imputed` | `children` was `NA` | boolean | 4 rows |
| `dq_adr_invalid` | `adr` below 0 or above 1,000 | boolean | 2 rows |
| `dq_adr_zero` | `adr` equals 0 | boolean | 1,959 rows |
| `dq_zero_nights` | `total_nights` equals 0 | boolean | 715 rows |
| `dq_zero_guests` | `total_guests` equals 0 | boolean | 180 rows |
| `dq_implausible_party` | `adults` above 4 or `babies` above 3 | boolean | 18 rows |
| `dq_status_date_inconsistent` | Status date breaks the expected pattern for its status | boolean | 28 rows |
| `dup_group_id`, `dup_group_size` | Identifier and size of the set of rows identical across all 32 raw columns | integer | Duplicate sensitivity and train/test grouping |
| `is_exact_duplicate` | 1 for every row after the first of its identical set | boolean | 31,994 rows; used by `deduplicate()` |
| `booking_batch_id`, `batch_size` | Cluster of rows sharing hotel, arrival date, lead time, segment, channel, agent, company, deposit type and customer type | integer | Cluster-aware confidence intervals (rows in one batch are unlikely to be independent) |

Any row with at least one `dq_` flag: 2,023 (notebook 01 summary table).

### Analysis bands and model columns (`features.py`)

| Column | Definition | Used for |
|---|---|---|
| `lead_time_band` | 0-7, 8-30, 31-90, 91-180, 181-365, >365 days | Rate tables |
| `nights_band` | 0, 1, 2-3, 4-7, 8+ nights | Rate tables |
| `adr_quintile` | Quintile of `adr_clean` within each hotel (`Q1` to `Q5`, or `invalid`) | Price effect without mixing the two hotels' price levels |
| `prev_cancel_band`, `special_requests_band`, `parking_band`, `booking_changes_band`, `waiting_list_band` | Banded versions of the corresponding counts | Stratified tests |
| `is_prt`, `is_non_refund` | Indicators for `country = PRT` and `deposit_type = Non Refund` | Segments and contrasts |
| `lead_time_log`, `total_nights_log`, `previous_bookings_not_canceled_log`, `days_in_waiting_list_log` | `log1p` of the count | Models (skewed counts) |
| `weekend_share` | Weekend nights divided by total nights (0 when there are none) | Models |
| `previous_cancellations_capped` | `previous_cancellations` capped at 3 | Models |
| `adr_model` | Copy of `adr_clean` | Models |
| `arrival_month` | Zero-padded month number as text | Models |

## Feature timing and leakage classification

The data record each booking as of the day before arrival, not at booking time (Antonio, de
Almeida and Nunes, 2019a). The model feature sets follow from that:

| Class | Columns | Use |
|---|---|---|
| Outcome | `is_canceled`, `reservation_status`, `reservation_status_date`, `is_no_show`, `cancel_timing`, `days_cancelled_before_arrival`, `booked_revenue` | Never features (enforced by `check_no_leakage`) |
| Set at check-in | `assigned_room_type` | Never used |
| Post-booking | `booking_changes`, `days_in_waiting_list`, `required_car_parking_spaces`, `total_of_special_requests` | Separate variant only |
| Outcome-dependent | `country` | Separate variant only |
| Editable until check-in | stay length, `adults`, `kids`, `meal`, `adr` | Core model, with a strict variant that drops them |
| Bookkeeping | duplicate and batch identifiers | Never features; used for grouping |

## References

Antonio, N., de Almeida, A. and Nunes, L. (2019a) 'Hotel booking demand datasets', *Data in Brief*, 22, pp. 41-49. Available at: https://doi.org/10.1016/j.dib.2018.11.126 (Accessed: 10 December 2026).

Data Science Learning Community (2024) *Tidy Tuesday: A weekly social data project*. Available at: https://tidytues.day (Accessed: 10 December 2026).
