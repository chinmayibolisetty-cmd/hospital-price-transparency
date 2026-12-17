"""Download CMS Hospital General Information and save it as Parquet.

Usage: ~/venvs/hpt/bin/python ingest/download_cms_hospitals.py

Writes a dated CSV and Parquet file to data/raw/ and records the CSV in
data/MANIFEST.md. Keeps all states; filtering to California happens in dbt.
"""

import hashlib
import json
import shutil
import urllib.request
from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
MANIFEST = ROOT / "data" / "MANIFEST.md"

DATASET_ID = "xubh-q36u"
METADATA_URL = (
    "https://data.cms.gov/provider-data/api/1/metastore/schemas/dataset/items/"
    f"{DATASET_ID}"
)
SOURCE = f"[CMS Hospital General Information](https://data.cms.gov/provider-data/dataset/{DATASET_ID})"
TIMEOUT_SECONDS = 60

# CMS column name -> name used in this project.
COLUMNS: dict[str, str] = {
    "Facility ID": "facility_id",
    "Facility Name": "facility_name",
    "Address": "address",
    "City/Town": "city",
    "State": "state",
    "ZIP Code": "zip_code",
    "County/Parish": "county",
    "Hospital Type": "hospital_type",
    "Hospital Ownership": "hospital_ownership",
    "Emergency Services": "emergency_services",
    "Meets criteria for birthing friendly designation": "birthing_friendly",
    "Hospital overall rating": "overall_rating",
    "Hospital overall rating footnote": "overall_rating_footnote",
}


def parse_csv_url(metadata: dict[str, Any]) -> str:
    """Return the CSV download link from a CMS dataset metadata response."""
    for item in metadata.get("distribution", []):
        url = item.get("downloadURL") or item.get("data", {}).get("downloadURL")
        if url and url.lower().endswith(".csv"):
            return url
    raise ValueError("No CSV download link found in the CMS metadata")


def get_csv_url() -> str:
    """Ask CMS for the current CSV link, which can change at each refresh."""
    with urllib.request.urlopen(METADATA_URL, timeout=TIMEOUT_SECONDS) as response:
        return parse_csv_url(json.load(response))


def download_file(url: str, destination: Path) -> None:
    """Download to a temporary name, then rename, so partial files never look complete."""
    partial = destination.with_name(destination.name + ".part")
    with (
        urllib.request.urlopen(url, timeout=TIMEOUT_SECONDS) as response,
        partial.open("wb") as output,
    ):
        shutil.copyfileobj(response, output)
    partial.replace(destination)


def read_and_select(csv_path: Path) -> pd.DataFrame:
    """Read the needed columns as text and rename them.

    Text keeps leading zeros in IDs and ZIP codes. "Not Available" is kept as
    written so missing ratings can be counted; only empty cells become null.
    """
    frame = pd.read_csv(csv_path, dtype=str, keep_default_na=False, na_values=[""])
    missing = [name for name in COLUMNS if name not in frame.columns]
    if missing:
        raise ValueError(f"CMS file is missing expected columns: {missing}")
    if frame.empty:
        raise ValueError("CMS file has no rows")
    return frame[list(COLUMNS)].rename(columns=COLUMNS)


def write_parquet(frame: pd.DataFrame, path: Path) -> None:
    """Write the selected columns to Parquet."""
    frame.to_parquet(path, index=False)


def sha256_of(path: Path) -> str:
    """Return the SHA-256 hash of a file."""
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def update_manifest(
    manifest: Path, csv_path: Path, rows: int, day: date, source: str = SOURCE
) -> None:
    """Add a file's manifest line, replacing any earlier line for the same file."""
    prefix = f"| {csv_path.name} |"
    entry = f"{prefix} {source} | {day.isoformat()} | {rows} | {sha256_of(csv_path)} |"
    lines = manifest.read_text(encoding="utf-8").rstrip().splitlines()
    kept = [line for line in lines if not line.startswith(prefix)]
    manifest.write_text("\n".join([*kept, entry]) + "\n", encoding="utf-8")


def main() -> None:
    """Download, convert and record today's CMS hospital file."""
    today = date.today()
    csv_path = RAW_DIR / f"cms_hospital_general_information_{today.isoformat()}.csv"
    parquet_path = csv_path.with_suffix(".parquet")

    download_file(get_csv_url(), csv_path)
    hospitals = read_and_select(csv_path)
    write_parquet(hospitals, parquet_path)
    update_manifest(MANIFEST, csv_path, len(hospitals), today)
    print(f"Rows: {len(hospitals):,}")
    print(f"Saved: {parquet_path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
