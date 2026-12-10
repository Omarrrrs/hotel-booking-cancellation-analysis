# Data

## Source

The data are the "Hotel booking demand datasets" published by Antonio, de Almeida and Nunes (2019). They are real, anonymised booking records from the property management systems of two Portuguese hotels: H1, a resort hotel in the Algarve, and H2, a city hotel in Lisbon. Bookings cover arrival dates from 1 July 2015 to 31 August 2017 and include both bookings that were honoured and bookings that were cancelled. One row is one booking. The authors collected the data to build models that classify how likely a booking is to be cancelled.

This repository uses the combined file `hotels.csv` as redistributed by the TidyTuesday project (week 7, 2020-02-11): https://github.com/rfordatascience/tidytuesday/tree/main/data/2020/2020-02-11

Changes made by TidyTuesday: column names converted to snake_case, a `hotel` column added (Resort Hotel = H1, City Hotel = H2), and the two files stacked into one table. The raw file is not modified by this project. All further cleaning is documented in `docs/`.

## Licence and attribution

The data article is open access under CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/). Redistribution of the file in this repository is therefore done with attribution, as follows.

> Data: Antonio, N., de Almeida, A. and Nunes, L. (2019) 'Hotel booking demand datasets', Data in Brief, 22, pp. 41-49, https://doi.org/10.1016/j.dib.2018.11.126, licensed under CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/). Combined file `hotels.csv` obtained from TidyTuesday 2020-02-11 (Data Science Learning Community, https://github.com/rfordatascience/tidytuesday/tree/main/data/2020/2020-02-11). Changes made by TidyTuesday are listed above.

The MIT licence in the repository root applies to the code and written material only, not to the data. The article's own page did not separately state that CC BY 4.0 covers the supplementary data files; the authors do state that the hotels' administration allowed the data to be shared publicly.

The business scenario analysed in this repository is independently formulated on this public dataset. No organisation commissioned it.

## Files

| Path | Tracked in Git | Description |
|---|---|---|
| `raw/hotels.csv` | yes | Original combined file, 119,390 rows, 32 columns, 16.9 MB. Read-only; never edited. |
| `sample/hotels_sample.csv` | yes | Stratified sample of the raw file (250 bookings for each hotel and cancellation status, 1,000 rows) for quick inspection. Not used by the analysis. |
| `processed/hotels_clean.csv` | no (git-ignored) | Cleaned table with data-quality flag columns, produced by `run_all.py`. Rows are never dropped; questionable records are flagged. |

## Obtaining or restoring the raw file

`raw/hotels.csv` is already in the repository. To restore it, or to confirm that it matches the public source, run from the repository root:

```bash
python scripts/download_data.py          # verifies SHA-256 of the existing file
python scripts/download_data.py --force  # re-download and verify
```

The script downloads from the TidyTuesday repository and refuses to save a file whose SHA-256 checksum or size (16,855,599 bytes) differs from the expected values.

To rebuild the processed file and the sample, run `python run_all.py` (see the main README).

## Reference

Antonio, N., de Almeida, A. and Nunes, L. (2019) 'Hotel booking demand datasets', Data in Brief, 22, pp. 41-49. Available at: https://doi.org/10.1016/j.dib.2018.11.126 (Accessed: 10 December 2026).
