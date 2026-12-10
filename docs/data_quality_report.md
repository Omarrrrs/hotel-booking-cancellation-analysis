# Data quality report

Scenario note: the business scenario (a two-property hotel group's revenue-management team) is independently formulated on a public dataset. No organisation commissioned this work.

This report records what profiling found in `data/raw/hotels.csv` (119,390 rows x 32 columns) and, for each finding, whether it was treated as a genuine business anomaly or a data error. The treatment of each issue is in `docs/cleaning_log.md`; column definitions are in `docs/data_dictionary.md`. Sources: `results/raw_profile.csv`, `results/data_quality_checks.csv`, `results/duplicate_profile.csv`, `results/provenance_reconciliation.csv`, `results/cleaning_audit.csv` and `notebooks/01_data_quality.ipynb`.

## 1. Summary of findings

| # | Finding | Rows | Verdict | Treatment |
|---|---|---|---|---|
| 1 | Provenance: file matches the data article | 18 of 18 checks | Verified | None needed |
| 2 | Fully identical rows (all 32 columns) | 31,994 | Ambiguous: probably multi-room bookings, unprovable | Keep, flag, run de-duplicated sensitivity |
| 3 | `NULL` string in `agent` / `company` | 16,340 / 112,593 | Not missing: not applicable (authors' definition) | Recode to `none` |
| 4 | `NULL` string in `country` | 488 | Unknown | Recode to `UNK` |
| 5 | `NA` in `children` | 4 | Genuinely missing | Set to 0, flag |
| 6 | `Undefined` in `meal` | 1,169 | Same as `SC` (authors' definition) | Recode to `SC` |
| 7 | `Undefined` in `market_segment` / `distribution_channel` | 2 / 5 | Undocumented | Keep as own level |
| 8 | ADR below 0 or above 1,000 | 2 | Error (or correction posting) | Missing in `adr_clean`, flag |
| 9 | ADR = 0 | 1,959 | Business anomaly | Keep, flag |
| 10 | Zero-night stays | 715 | Ambiguous | Keep, flag |
| 11 | Zero-guest bookings | 180 | Ambiguous | Keep, flag |
| 12 | Implausible party size | 18 | Suspicious, unprovable | Keep, flag |
| 13 | Arrival-date coverage | 0 rows outside window | Complete months; uneven year coverage | Use rates, not monthly totals |
| 14 | `is_canceled` vs `reservation_status` | 0 disagreements | Consistent | Derive `is_no_show` |
| 15 | Status-date inconsistencies | 28 | Mostly plausible early departures | Keep, flag |

Rows with at least one `dq_*` flag after cleaning: 2,023 (`results/headline_metrics.csv`). No row is dropped.

## 2. How anomalies were separated from errors

A value is treated as a **data error** when it is impossible, contradicts another column, or is a placeholder standing in for a different meaning. It is treated as a **business anomaly** when it is unusual but a plausible real-world process could produce it. Where the available columns cannot separate the two, the record is kept and flagged so that its influence can be checked, rather than silently deleted or silently trusted. The three questions asked of every issue were:

1. Is there a documented definition (the data article) that settles the meaning?
2. Does the pattern look mechanical (spread evenly, tied to a column) or business-driven (concentrated in a segment)?
3. Could the treatment change a result the business would act on?

## 3. Provenance reconciliation

The file is the TidyTuesday redistribution (2020-02-11) of the two hotel files published by Antonio, de Almeida and Nunes (2019a). All 18 reconciliation metrics in `results/provenance_reconciliation.csv` match the article exactly:

| Metric | Resort Hotel | City Hotel |
|---|---|---|
| Bookings | 40,060 | 79,330 |
| `is_canceled` = 1 | 11,122 | 33,102 |
| Status Canceled | 10,831 | 32,186 |
| Status No-Show | 291 | 916 |
| Agent `NULL` | 8,209 | 8,131 |
| Company `NULL` | 36,952 | 75,641 |
| Deposit Non Refund | 1,719 | 12,868 |
| ADR minimum | -6.38 | 0.00 |
| ADR maximum | 508.00 | 5,400.00 |

Conclusion: TidyTuesday's changes were cosmetic (snake_case names, the `hotel` column, stacking). The checksum of the raw file is verified in the notebook. Both the article and the file include the extreme ADR values and the identical rows, so those features come from the source data, not from redistribution.

## 4. Fully identical rows

**Evidence.** 31,994 rows (26.8% of 119,390) are identical to an earlier row on all 32 columns, leaving 87,396 distinct rows. There are 8,171 groups of two or more identical rows; the largest group has 180 rows. The file has no booking identifier, so identical rows cannot be told apart.

**Where they sit** (`results/duplicate_profile.csv`):

| Dimension | Level | Rows | Duplicate rows | Share |
|---|---|---|---|---|
| Market segment | Groups | 19,811 | 14,869 | 75.1% |
| Market segment | Offline TA/TO | 24,219 | 10,330 | 42.7% |
| Market segment | Corporate | 5,295 | 1,083 | 20.5% |
| Market segment | Online TA | 56,477 | 4,859 | 8.6% |
| Market segment | Direct | 12,606 | 802 | 6.4% |
| Deposit type | Non Refund | 14,587 | 13,549 | 92.9% |
| Deposit type | No Deposit | 104,641 | 18,390 | 17.6% |
| Customer type | Transient-Party | 25,124 | 13,397 | 53.3% |
| Customer type | Transient | 89,613 | 17,627 | 19.7% |
| Reservation status | Canceled | 43,017 | 20,006 | 46.5% |
| Reservation status | Check-Out | 75,166 | 11,795 | 15.7% |
| Hotel | City Hotel | 79,330 | 25,902 | 32.7% |
| Hotel | Resort Hotel | 40,060 | 6,092 | 15.2% |

**Reasoning.** A mechanical extraction fault (for example a join that multiplies rows) would tend to spread duplicates evenly. These are heavily concentrated in Groups and Offline TA/TO bookings, non-refundable deposits and Transient-Party customers, which is where one reservation covers several rooms. Of non-refundable cancellations (14,494), 97.4% were cancelled on the same date as nine or more other rooms with the same arrival date and agent; the largest such cluster is 180 rooms (City Hotel, cancellation date 2016-04-04, arrival 7 November 2016, no agent). That pattern looks like the release of a group or allotment block. This is an inference from the data, not a documented fact.

**Why not simply delete them.** If they are genuine separate rooms, deleting them removes real demand and changes the answer: the cancellation rate is 37.0% on all rows and 27.5% de-duplicated (City Hotel 41.7% versus 30.0%; Resort Hotel 27.8% versus 23.5%; `results/q1_rates_by_hotel.csv`). If they are record errors, keeping them overstates the rate. Neither can be proven, so the decision is:

- the primary analysis keeps all rows (the authors' published counts include them);
- every key result is repeated on the 87,396-row de-duplicated table as a sensitivity analysis;
- confidence intervals treat booking batches as clusters, so duplicated rows do not create false precision.

The headline cancellation rate is therefore reported as a range, not a single number.

## 5. Placeholder strings

Every column was read as text so that placeholders stayed visible. `n_empty` is 0 in every column of `raw_profile.csv`: no empty strings occur.

| Column | Placeholder | Rows | Reading | Treatment |
|---|---|---|---|---|
| `agent` | `NULL` | 16,340 (13.7%) | Not applicable: booking made without an agent (authors' definition). 334 distinct values including `NULL` | Recoded to `none`; derived `has_agent` |
| `company` | `NULL` | 112,593 (94.3%) | Not applicable: no company attached. 353 distinct values including `NULL` | Recoded to `none`; derived `has_company` |
| `country` | `NULL` | 488 | The authors' rule covers agent and company only, so treated as unknown | Recoded to `UNK` |
| `children` | `NA` | 4 | Missing; all City Hotel; all four cancelled | Set to 0 (modal value; 110,796 rows are 0), flagged |
| `meal` | `Undefined` | 1,169 | Same meaning as `SC` (no meal package) | Recoded to `SC` |
| `market_segment` | `Undefined` | 2 | No documented meaning | Kept as own level |
| `distribution_channel` | `Undefined` | 5 | No documented meaning; one is a Resort Hotel row, which the article also lists | Kept as own level |

Treating `agent` and `company` `NULL` as missing values and dropping or imputing would have removed or distorted most of the file (company is `NULL` in 94.3% of rows). The decisive evidence is the authors' own definition, not the frequency. The four `children` rows cannot move any rate; the authors state the reservation system has no missing data, so whether the `NA` originates in the source or in parsing is unknown.

## 6. Numeric anomalies

### 6.1 ADR (average daily rate)

Range 0 to 5,400 overall, with a minimum of -6.38 (`results/raw_profile.csv`). The five highest values are 450, 451.5, 508, 510 and 5,400.

| Observation | Reading | Verdict | Treatment |
|---|---|---|---|
| ADR 5,400 (one City Hotel booking, 1 night, Offline TA/TO, cancelled, 2016) | Next-highest value is 510; an order of magnitude above the rest; almost certainly an entry error | Error | `adr_clean` missing, flagged `dq_adr_invalid`, excluded from revenue |
| ADR -6.38 (one Resort Hotel Groups booking, 10 nights, checked out, 2017) | Possibly a refund or correction posted to the stay | Error (or posting artefact) | Same |
| ADR = 0 (1,959 rows) | 680 are Complementary, 367 Online TA, 332 Offline TA/TO, 252 Groups, 240 Direct, 82 Corporate, 6 Aviation. Complimentary and package stays are plausible | Business anomaly | Kept, flagged `dq_adr_zero`; contributes zero booked revenue |

Check: `adr_clean` outside 0 to 1,000 is 0 rows (`results/data_quality_checks.csv`). The 1,000 cut-off is a judgement made from the gap between 510 and 5,400; no valid-looking value lies between them, so any threshold in that gap gives the same two rows. The currency is not stated in the article, so money values are reported as currency units.

### 6.2 Zero-night stays, zero-guest bookings and party size

| Anomaly | Rows | Cancellation rate | Reading | Treatment |
|---|---|---|---|---|
| Zero nights (weekend and week nights both 0) | 715 | 4.9% | Mostly checked out; could be day use or a recording artefact | Kept, flagged; booked revenue = 0 |
| Zero guests (adults, children and babies all 0) | 180 | 13.9% | Placeholder or entry error cannot be told apart | Kept, flagged |
| Adults > 4 | 16 | 100% | Single-room grain makes these suspicious; likely group placeholders | Kept, flagged |
| Babies > 3 | 2 | 0% | As above | Kept, flagged |
| `children` = `NA` | 4 | 100% | See section 5 | Imputed, flagged |

The adults maximum is 55 and the babies maximum is 10 (`raw_profile.csv`). None of these groups is large enough to move a headline rate (the audit counts 180 and 18 rows against 119,390), so the flag-and-keep treatment is low risk. The high cancellation rate among large parties is itself consistent with group blocks being released.

## 7. Arrival-date coverage

Arrival dates run from 2015-07-01 to 2017-08-31 for both hotels, with zero rows outside that window. Every calendar month in the window has bookings for both hotels. Because the window starts in July and ends in August:

- July and August occur in three arrival years; every other month occurs in two.
- Calendar-month **totals** are therefore not comparable (for example, City Hotel arrivals in July 2015 are 1,398 against 3,559 in July 2017). Rates are comparable.
- Year-on-year comparisons use two complete September-to-August periods rather than calendar years; 2015 (21,996 rows) and 2017 (40,687 rows) are partial years.

`arrival_date_week_number` matches SQL Server's `DATEPART(week)` convention (Sunday-start, week 1 contains 1 January) in 100% of rows, not ISO 8601. That is consistent with the documented T-SQL extraction but is an inference. Models use the arrival date itself instead of the week number.

## 8. Outcome definition and consistency

`is_canceled` agrees with `reservation_status` in every row (0 disagreements):

| `reservation_status` | `is_canceled` = 0 | `is_canceled` = 1 |
|---|---|---|
| Check-Out | 75,166 | 0 |
| Canceled | 0 | 43,017 |
| No-Show | 0 | 1,207 |

`is_canceled` = 1 therefore combines cancellations and no-shows. In this project "cancellation rate" means both; no-shows (1,207) are reported separately where the distinction matters, because a no-show cannot be resold in advance.

## 9. Status-date checks

`reservation_status_date` records the date of the final status. Checks:

| Check | Rows checked | Rows failing |
|---|---|---|
| Check-out date = arrival + nights | 75,166 | 27 |
| No-show date = arrival date | 1,207 | 1 |
| Cancellation on or before arrival | 43,017 | 0 |
| Cancellation on or after booking date | 43,017 | 0 |

The 28 failing rows (27 check-outs, most plausibly early departures where the stay was not updated, plus one no-show dated 111 days before arrival) are flagged, not altered. Cancellations always fall between the booking date and the arrival date; half of cancellations occur 56 or more days before arrival (mean 88.3, maximum 526), which matters for how much revenue is truly unrecoverable.

## 10. Leakage screen

The records are a snapshot taken at or after the stay outcome, and the authors warn that some attributes are updated at check-in. A field only filled in on arrival looks like a perfect predictor of not cancelling. The screen in notebook 01 compares cancellation rates with and without each suspect condition:

| Condition | Rows | Rate with | Rate without | Decision |
|---|---|---|---|---|
| `required_car_parking_spaces` > 0 | 7,416 | 0.0% | 39.5% | Out of main model; tested separately |
| `assigned_room_type` differs from `reserved_room_type` | 14,917 | 5.4% | 41.6% | Never used (set at check-in) |
| `country` = PRT | 48,590 | 56.6% | 23.6% | Out of main model; tested separately |
| `booking_changes` > 0 | 18,076 | 15.7% | 40.9% | Out of main model; tested separately |
| `days_in_waiting_list` > 0 | 3,698 | 63.8% | 36.2% | Out of main model; tested separately |
| `total_of_special_requests` > 0 | 49,072 | 21.7% | 47.7% | Out of main model; tested separately |

`reservation_status` and `reservation_status_date` describe the outcome itself and are never model inputs.

## 11. Automated checks and before/after

All eleven checks in `results/data_quality_checks.csv` pass: raw rows (119,390) and columns (32); no rows dropped; zero arrival dates outside the window; zero outcome disagreements; 31,994 duplicates flagged; no `NULL` left in agent, company or country; no `Undefined` left in `meal`; 2 invalid ADR rows flagged; zero `adr_clean` values outside 0 to 1,000; stored processed table equal to pipeline output.

| Measure | Raw | Clean |
|---|---|---|
| Rows | 119,390 | 119,390 |
| Columns | 32 | 59 (source plus derived and flag columns) |
| Cancellation rate, all rows | 37.0% | 37.0% |
| Distinct rows | 87,396 | 87,396 |
| Rows with any `dq_*` flag | n/a | 2,023 |

The 19-step audit with records affected per operation is in `results/cleaning_audit.csv` and is reproduced in `docs/cleaning_log.md`.

## 12. Residual limitations

- Identical rows cannot be classified as errors or genuine repeated bookings with the available columns; both views are reported.
- The data have no booking, guest or hotel identifiers, so repeat bookings by the same guest and linked room blocks cannot be reconstructed.
- Attributes updated at check-in may leak the outcome; the main model excludes them.
- The source covers two Portuguese hotels over 26 months; the article does not state a currency.
- The four `children` imputations, 180 zero-guest rows and 18 large-party rows are retained on a judgement that they are too few to matter; the flags allow that to be tested.

## Reference

Antonio, N., de Almeida, A. and Nunes, L. (2019a) 'Hotel booking demand datasets', *Data in Brief*, 22, pp. 41-49. (Full citation details are in `docs/data_provenance.md`.)
