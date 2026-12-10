# Data provenance

This document separates **verified** information (read in the source or confirmed against the file),
**reasonable assumptions**, and **unknowns**. Nothing here is inferred about how the data were
collected beyond what the sources state.

## Provenance chain

```
Hotel PMS databases (two anonymised Portuguese hotels, Microsoft SQL Server)
  -> T-SQL extraction by the data authors -> H1.csv (Resort Hotel), H2.csv (City Hotel)
     published with Antonio, de Almeida and Nunes (2019a), Data in Brief 22, 41-49 (CC BY 4.0)
  -> TidyTuesday 2020-02-11: column names to snake_case, `hotel` column added, files stacked
     -> hotels.csv (16,855,599 bytes) -> data/raw/hotels.csv in this repository
```

## Verified

| Item | Value | Source |
|---|---|---|
| Primary source | Antonio, N., de Almeida, A. and Nunes, L. (2019a) 'Hotel booking demand datasets', *Data in Brief*, 22, pp. 41-49. doi:10.1016/j.dib.2018.11.126 | Crossref record of the DOI |
| Authors / curators | Nuno Antonio, Ana de Almeida, Luis Nunes (Instituto Universitário de Lisboa, ISCTE-IUL, and affiliated research centres) | Article |
| Publisher | Elsevier (Data in Brief, ISSN 2352-3409); article PMCID PMC6297060 | Crossref, PubMed Central |
| Licence of the article | Creative Commons Attribution 4.0 (CC BY 4.0) | PMC licence element; Crossref licence record |
| Data owners | The two hotels; their administrations allowed public sharing | Article acknowledgements |
| Real or synthetic | Real hotel data; all elements identifying the hotel or the customer were deleted | Article |
| Hotels | H1: resort hotel in the Algarve (40,060 bookings); H2: city hotel in Lisbon (79,330 bookings); same 31-variable structure | Article |
| Unit of observation | One row = one hotel booking (not a guest, not a stay-night) | Article |
| Period | Bookings due to arrive between 1 July 2015 and 31 August 2017, both those that arrived and those cancelled | Article; file (arrival dates span exactly this window for both hotels) |
| Collection method | Values extracted from the hotels' PMS databases with T-SQL; taken from the bookings table, replaced by the booking change-log value where a change existed relative to the day before arrival; lookups from transactions, nationalities, distribution channels, market segments, meals and customer-profile tables; some variables engineered (ADR, booking changes, deposit type, repeat guest, lead time, previous cancellations / bookings, weekend / week nights) | Article |
| Observation time | The day before arrival (chosen by the authors to limit leakage of future information) | Article |
| Original purpose | Developing models that classify how likely a booking is to be cancelled; the authors note other uses such as segmentation and seasonality | Article |
| NULL semantics | The PMS guaranteed no missing data; `NULL` in categorical variables such as Agent and Company means *not applicable* (e.g. no travel agent) | Article |
| Outcome definition | `is_canceled = 1` includes no-shows: the article's own counts give 11,122 = 10,831 Canceled + 291 No-Show (H1) and 33,102 = 32,186 + 916 (H2) | Article; reproduced from the file in `results/provenance_reconciliation.csv` |
| Variable definitions | ADR = lodging transactions / staying nights (USALI); Deposit type derived from payments found before arrival or cancellation (none = No Deposit; at least the total stay cost = Non Refund; otherwise Refundable); booking changes counted until check-in or cancellation; repeat guest = customer profile existed before the booking; previous cancellations / bookings = 0 when no profile is linked | Article, Table 1 |
| Authors' caution | Adults, children, stays, meal, country and assigned room type may be updated at check-in, so their distributions differ between cancelled and non-cancelled bookings | Article |
| TidyTuesday changes | `janitor::clean_names()`, `hotel` column added first ('Resort Hotel' = H1, 'City Hotel' = H2), `bind_rows()`; no rows filtered, no values recoded | TidyTuesday 2020-02-11 readme (cleaning script) |
| File identity | `data/raw/hotels.csv` is byte-identical to TidyTuesday's `hotels.csv` (16,855,599 bytes, git blob 1dabe018...; SHA-256 7c2ae42a...fc06 recorded in `src/hotel_cancellation/config.py`) | GitHub contents API; local checksum |
| Content agreement | Bookings, cancellations, Canceled / No-Show counts, Agent and Company `NULL` counts, Non Refund counts and ADR extremes per hotel all match the article's tables (18 of 18 values) | `results/provenance_reconciliation.csv` (notebook 01) |
| TidyTuesday repository licence | CC0 1.0; the project asks users to cite "Data Science Learning Community (2024) Tidy Tuesday" | TidyTuesday repository |

## Licence and redistribution

- The article that supplies the data is CC BY 4.0 (verified). Redistribution is permitted with
  attribution, a link to the licence and an indication of changes.
- The TidyTuesday repository is CC0, but TidyTuesday cannot waive the original authors' rights, so
  **CC BY 4.0 attribution to Antonio, de Almeida and Nunes (2019a) is treated as binding**.
- *Not verified*: an explicit statement that CC BY 4.0 also covers the supplementary data files
  (the Data in Brief guide for authors was not reachable). It is a reasonable reading, not a
  verified fact. On that basis the 16.9 MB CSV is committed with full attribution in
  `data/README.md`; `scripts/download_data.py` restores it from TidyTuesday if it is removed.

## Reasonable assumptions (labelled wherever used)

| Assumption | Why it is reasonable | Where it matters |
|---|---|---|
| ADR is in euros | Both hotels are in Portugal; the article does not state the currency | All revenue figures are labelled "presumably EUR" |
| Fully identical rows are mostly separate rooms of group / allotment blocks | They concentrate in Groups and Offline TA/TO segments and are released together (notebook 01) | Primary analysis keeps them; de-duplicated sensitivity reported |
| `arrival_date_week_number` follows SQL Server `DATEPART(week)` | Matches 100% of rows and the documented T-SQL extraction | Not used in models (the date itself is used) |
| `NULL` country means *unknown* | The authors' not-applicable rule covers Agent and Company, not Country | Recoded `UNK` |

## Unknown (cannot be resolved from the sources)

- How ADR is filled for cancelled and no-show bookings (zero, expected rate or deposits).
- Whether the 4 `NA` values in `children` come from the original H2 file or from parsing.
- Whether every booking in the window was extracted or some were filtered (e.g. internal or complimentary bookings).
- Why `hotels.csv` (16.9 MB) is smaller than H1.csv + H2.csv (24.0 MB); content agrees, so likely formatting.
- The exact No-Show definition: the article's wording may contain a typo ("did inform the hotel of the reason").
- Hotel identities, star ratings and room counts (capacity), so occupancy cannot be computed.
- Update frequency: the dataset appears to be a one-off static release (no TidyTuesday commits since 2020-02-10).
- Whether these two hotels are among those used in the authors' other studies.

## Known limitations and biases

1. **Two hotels in one country** (2015-2017, pre-COVID); results do not generalise. An independent
   study of nine hotels of one Finnish chain reports an overall cancellation rate of 8% (Falk and
   Vieru, 2018), far below the rates here.
2. **Unequal coverage**: the 26-month window contains July and August three times and other months
   twice, so totals by calendar month are not comparable (rates are).
3. **Unbalanced hotels**: the City Hotel has about twice the bookings of the Resort; pooled rates are
   dominated by it, so results are reported per hotel.
4. **No booking identifier** and 31,994 fully identical rows: duplicates and group blocks cannot be
   told apart with certainty.
5. **Timing / leakage**: values are as of the day before arrival, not at booking time.
6. **Derived labels**: `deposit_type` is inferred from payments, not the rate plan.
7. **Profile-dependent history**: repeat-guest and previous-booking variables are 0 when no customer
   profile exists, so 0 can mean "no history" or "unknown customer".
8. **Country** is often confirmed only at check-in, so it is partly outcome-dependent; the article
   labels the standard "ISO 3155-3:2013" in Table 1, while the codes are ISO 3166-1 alpha-3 style.
