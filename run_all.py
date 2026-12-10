"""Rebuild every output of the project from data/raw/hotels.csv.

Steps
  1. Verify the raw file checksum, clean it, write data/processed/ and the cleaning audit.
  2. Execute the notebooks 01-05 top to bottom (outputs saved in place); they write results/
     and visuals/.
  3. Re-compute the headline numbers with independent methods (SQLite, numpy).
  4. Run the test suite.
  5. Render reports/report.md to reports/final_report.pdf.

Usage
  python run_all.py                    # everything
  python run_all.py --skip-pdf         # no PDF (needs Google Chrome)
  python run_all.py --only 03          # one notebook (after step 1 has run once)
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

NOTEBOOKS = [
    "01_data_quality.ipynb",
    "02_eda.ipynb",
    "03_statistical_inference.ipynb",
    "04_cancellation_model.ipynb",
    "05_policy_scenarios.ipynb",
]


def _use_current_interpreter_kernel(tmp: str) -> None:
    """Point the `python3` kernel at this interpreter (avoids picking up a system Python)."""
    spec_dir = Path(tmp) / "kernels" / "python3"
    spec_dir.mkdir(parents=True)
    spec = {"argv": [sys.executable, "-m", "ipykernel_launcher", "-f", "{connection_file}"],
            "display_name": "Python 3", "language": "python"}
    (spec_dir / "kernel.json").write_text(json.dumps(spec))
    os.environ["JUPYTER_PATH"] = os.pathsep.join(filter(None, [tmp,
                                                               os.environ.get("JUPYTER_PATH")]))


def _clean_metadata(nb) -> None:
    nb.metadata = {
        "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
        "language_info": {"name": "python", "version": platform.python_version()},
    }
    for cell in nb.cells:
        cell.metadata.pop("execution", None)


def execute_notebook(path: Path) -> None:
    import nbformat
    from nbclient import NotebookClient

    nb = nbformat.read(path, as_version=4)
    client = NotebookClient(nb, kernel_name="python3", timeout=1800, record_timing=False,
                            resources={"metadata": {"path": str(path.parent)}})
    client.execute()
    _clean_metadata(nb)
    nbformat.write(nb, path)


def step(title: str) -> float:
    print(f"\n== {title}", flush=True)
    return time.time()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--only", help="run a single notebook by prefix, e.g. 03")
    ap.add_argument("--skip-tests", action="store_true")
    ap.add_argument("--skip-pdf", action="store_true")
    args = ap.parse_args()

    from hotel_cancellation import data

    with tempfile.TemporaryDirectory() as tmp:
        _use_current_interpreter_kernel(tmp)
        notebooks = NOTEBOOKS
        if args.only:
            notebooks = [n for n in NOTEBOOKS if n.startswith(args.only)]
        else:
            t = step("1/5 Verify, clean and audit the raw data")
            df, audit = data.build_processed()
            print(f"   {len(df):,} rows, {len(audit)} audited operations ({time.time() - t:.0f}s)")

        for name in notebooks:
            t = step(f"2/5 Execute notebooks/{name}")
            execute_notebook(ROOT / "notebooks" / name)
            print(f"   done ({time.time() - t:.0f}s)")

    if args.only:
        return

    step("3/5 Independent re-computation (SQLite + numpy)")
    subprocess.run([sys.executable, str(ROOT / "scripts" / "cross_validate.py")], check=True,
                   cwd=ROOT)

    if not args.skip_tests:
        step("4/5 Tests")
        subprocess.run([sys.executable, "-m", "pytest", "-q"], check=True, cwd=ROOT)

    if not args.skip_pdf:
        step("5/5 Report PDF")
        subprocess.run([sys.executable, str(ROOT / "scripts" / "build_report_pdf.py"),
                        "reports/report.md", "reports/final_report.pdf",
                        "--title", "Hotel booking cancellations: risk drivers and revenue "
                                   "protection"], check=True, cwd=ROOT)
    print("\nAll steps completed.")


if __name__ == "__main__":
    main()
