# Cleaning log

Scenario note: the business scenario (a two-property hotel group's revenue-management team) is independently formulated on a public dataset. No organisation commissioned this work.

Principles: the raw file (`data/raw/hotels.csv`, 119,390 rows x 32 columns, checksum verified in `src/hotel_cancellation/config.py`) is never edited. Cleaning is implemented in `src/hotel_cancellation/data.py` (`clean()`), which returns the clean table and the audit trail. **No row is dropped**: questionable records are flagged (`dq_*` columns) so that every analysis can state which rows it uses. Placeholder meanings follow the dataset authors' description (see `docs/data_provenance.md`); where the authors give no rule, the value is kept and flagged.

## 1. Cleaning plan

| Data issue | Evidence | Business impact | Proposed treatment | Justification | Validation |
|---|---|---|---|---|---|
| Text 'NA' in `children` | 4 rows, all City Hotel | Negligible; party size feeds the `kids` feature | Set to 0 (modal value), flag `dq_children_imputed` | Four of 119,390 rows; cannot move any rate | Flag count = 4; no missing `children` after cleaning |
| 'NULL' in `agent`, `company` | 16,340 and 112,593 rows | Treating it as missing would drop most rows or hide that the booking had no intermediary | Recode to 'none'; derive `has_agent`, `has_company` | The data authors state 'NULL' means not applicable | `data_quality_checks.csv`: no 'NULL' left in agent/company/country |
| 'NULL' in `country` | 488 rows | Country is not used in the main model (see methodology) | Recode to 'UNK' | The authors' not-applicable rule does not cover country, so it is treated as unknown | As above |
| `meal` 'Undefined' vs 'SC' | 1,169 rows 'Undefined' | Splits one category into two | Recode 'Undefined' to 'SC' | The authors state both mean no meal package | No 'Undefined' left in `meal` |
| `market_segment` 'Undefined' (2 rows), `distribution_channel` 'Undefined' (5 rows) | Undocumented category | Too few rows to matter | Keep as own level; pooled with rare levels in models; excluded from a hotel's chi-square if under 30 rows | No documented meaning, so no basis for recoding | Level counts before and after unchanged |
| Impossible ADR values | 2 rows with ADR < 0 or > 1,000 (next-highest value is 510) | One negative or extreme rate distorts revenue totals | `adr_clean` set to missing, flagged `dq_adr_invalid`; excluded from revenue | An invalid rate cannot be corrected; two rows | `adr_clean` outside 0-1,000: 0 rows |
| ADR = 0 | 1,959 rows | Contributes zero revenue | Keep, flag `dq_adr_zero` | Complimentary and other zero-rate stays are plausible | Flag count equals count of ADR = 0 |
| Zero-night stays | 715 rows | Booked revenue is 0 | Keep, flag | May be day-use or recording artefacts; unknowable | Flag count; revenue = 0 for these rows |
| Zero-guest bookings | 180 rows | None for rates | Keep, flag | Placeholder versus error cannot be told apart | Flag count |
| Implausible party size (adults > 4 or babies > 3) | 18 rows | Likely group placeholder records | Keep, flag | Single-room grain makes them suspicious but not provably wrong | Flag count |
| No revenue column | Source has ADR and nights only | Q1 needs revenue | Derive `booked_revenue = adr_clean x total_nights` (missing where ADR invalid) | Labelled "booked revenue at risk", not lost revenue (rooms may be resold) | Independent SQL recomputation matches (see `docs/validation.md`) |
| Outcome consistency | `is_canceled` versus `reservation_status` | A mismatch would corrupt the target | Verify only; derive `is_no_show` | Cancelled and No-Show both count as `is_canceled = 1` | 0 disagreements |
| Status-date inconsistencies | Check-out date differs from arrival + nights; no-show date not arrival; cancellation after arrival or before booking: 28 rows | Affects only cancellation-timing analysis | Keep, flag | Early departures are a plausible explanation | Flag count = 28 |
| Week number convention | `arrival_date_week_number` undocumented | Unused in models | Verified against the SQL Server week convention; unchanged | No change needed | Check logged in audit |
| **Exact duplicate rows** | 31,994 rows identical on all 32 columns; no booking ID | Inflates counts and shifts rates (all rows: 37.0% cancelled; de-duplicated: 27.5%) | Keep in the primary table, flag `is_exact_duplicate`; repeat key results on the de-duplicated table (87,396 rows); use booking-batch clustering for intervals | Identical rows may be genuinely separate bookings (for example group blocks: 75% of Groups-segment rows are duplicates), so deleting them is itself an assumption | `results/duplicate_profile.csv`; de-duplicated figures reproduced independently in SQL |

## 2. Audit trail

Source: `results/cleaning_audit.csv`. Rows before and after are 119,390 at every step; the table reports how many records each operation touched.

| Step | Operation | Records affected |
|---|---|---|
| 1 | Parse types | 0 (all values parsed) |
| 2 | Impute children | 4 |
| 3 | Assemble arrival date | 0 (all rows valid) |
| 4 | Check week number | 0 |
| 5 | Recode agent NULL | 16,340 |
| 6 | Recode company NULL | 112,593 |
| 7 | Recode country NULL | 488 |
| 8 | Recode meal Undefined | 1,169 |
| 9 | Keep market_segment Undefined | 2 |
| 10 | Keep distribution_channel Undefined | 5 |
| 11 | Invalidate ADR outliers | 2 |
| 12 | Flag zero ADR | 1,959 |
| 13 | Flag zero-night stays | 715 |
| 14 | Flag zero-guest bookings | 180 |
| 15 | Flag implausible party size | 18 |
| 16 | Derive booked revenue | 2 (missing where ADR invalid) |
| 17 | Check outcome consistency | 0 |
| 18 | Flag status-date inconsistencies | 28 |
| 19 | Flag exact duplicates | 31,994 |

## 3. Before and after

| Measure | Raw | Clean |
|---|---|---|
| Rows | 119,390 | 119,390 |
| Columns | 32 | 32 source columns plus derived and flag columns |
| 'NULL' placeholders in agent / company / country | present | 0 |
| 'Undefined' in `meal` | 1,169 | 0 |
| Rows with at least one `dq_*` flag | n/a | 2,023 (`results/headline_metrics.csv`) |
| Invalid ADR used in revenue | 2 rows | 0 (set to missing) |
| Exact duplicates | 31,994 (unflagged) | 31,994 flagged, retained |

Cancellation rates, all rows versus de-duplicated (`results/q1_rates_by_hotel.csv`): City Hotel 41.7% versus 30.0%; Resort Hotel 27.8% versus 23.5%; both hotels 37.0% versus 27.5%.

## 4. Open limitations

- Duplicates cannot be classified as errors or genuine repeated bookings with the available columns. Both views are reported.
- Flagged rows (2,023) are retained; their effect is checked by the unaffected row counts and the revenue exclusion only.
