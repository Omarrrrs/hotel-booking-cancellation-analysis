"""Download the raw data file and verify its checksum.

The repository already contains data/raw/hotels.csv (redistributed under CC BY 4.0 with
attribution, see data/README.md). Use this script only to restore the file or to confirm that it
matches the public source.

Source: TidyTuesday 2020-02-11 redistribution of Antonio, de Almeida and Nunes (2019),
"Hotel booking demand datasets", Data in Brief 22, 41-49, https://doi.org/10.1016/j.dib.2018.11.126

Usage: python scripts/download_data.py [--force]
"""
from __future__ import annotations

import argparse
import hashlib
import sys
import urllib.request
from pathlib import Path

URL = ("https://raw.githubusercontent.com/rfordatascience/tidytuesday/main/"
       "data/2020/2020-02-11/hotels.csv")
SHA256 = "7c2ae42a7353905ea136e5c2287f17c92c5435826598bfbb8491c6f0c7b1fc06"
SIZE_BYTES = 16_855_599
TARGET = Path(__file__).resolve().parents[1] / "data" / "raw" / "hotels.csv"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--force", action="store_true", help="download even if a valid file exists")
    args = ap.parse_args()

    if TARGET.exists() and not args.force and sha256(TARGET) == SHA256:
        print(f"{TARGET.name} already present and verified (SHA-256 {SHA256[:12]}...)")
        return
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    partial = TARGET.with_suffix(".part")
    print(f"Downloading {URL}")
    with urllib.request.urlopen(URL, timeout=120) as response, open(partial, "wb") as out:
        while chunk := response.read(1 << 20):
            out.write(chunk)
    found = sha256(partial)
    if found != SHA256 or partial.stat().st_size != SIZE_BYTES:
        partial.unlink()
        sys.exit(f"Checksum or size mismatch (got {found}); file not saved.")
    partial.replace(TARGET)
    print(f"Saved and verified {TARGET.relative_to(TARGET.parents[2])}")


if __name__ == "__main__":
    main()
