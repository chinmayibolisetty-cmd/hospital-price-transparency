"""Stream the CMS Provider of Services (POS) hospital file and keep California hospitals.

Usage: ~/venvs/hpt/bin/python ingest/download_cms_pos.py

The national file is read in chunks straight from the network and never saved:
the laptop has little free disk space, and only California hospitals are needed.
Writes a dated Parquet file to data/raw/ and records it in data/MANIFEST.md.
"""

import sys
import urllib.request
from collections.abc import Iterable
from datetime import date
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from download_cms_hospitals import update_manifest  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
MANIFEST = ROOT / "data" / "MANIFEST.md"

QUARTER = "2026q3"
# Found 2026-12-16 in the data.cms.gov catalog (data.json): "Provider of Services
# File - Quality Improvement and Evaluation System", 2026-07-01, published 2026-10-16.
# This file covers hospitals; the iQIES file covers home health, ASCs and hospices.
POS_URL = (
    "https://data.cms.gov/sites/default/files/2026-10/"
    "e5a8afbb-a1f4-4d3b-bdb9-3968e194da0e/Hospital_and_other.DATA.Q3_2026.csv"
)
SOURCE = (
    f"[CMS Provider of Services File, Hospital and Other, Q3 2026]({POS_URL}); "
    "California hospitals (category 01) only, national file streamed and not saved"
)
TIMEOUT_SECONDS = 120
CHUNK_ROWS = 50_000
HOSPITAL_CATEGORY = "01"  # PRVDR_CTGRY_CD 01 = hospital in the POS data dictionary

# POS column name -> name used in this project.
COLUMNS: dict[str, str] = {
    "PRVDR_NUM": "ccn",
    "FAC_NAME": "facility_name",
    "ST_ADR": "address",
    "CITY_NAME": "city",
    "STATE_CD": "state",
    "ZIP_CD": "zip_code",
    "FIPS_STATE_CD": "fips_state",
    "FIPS_CNTY_CD": "fips_county",
    "SSA_CNTY_CD": "ssa_county",
    "PRVDR_CTGRY_CD": "provider_category",
    "PRVDR_CTGRY_SBTYP_CD": "provider_subtype",
    "GNRL_CNTL_TYPE_CD": "control_type",
    "PGM_TRMNTN_CD": "termination_code",
    "CRTFD_BED_CNT": "certified_beds",
    "BED_CNT": "total_beds",
}


def filter_california_hospitals(chunk: pd.DataFrame) -> pd.DataFrame:
    """Keep California rows in the hospital category and rename the columns.

    Codes are compared after zero-padding because CSV readers can drop the
    leading zero ("1" for "01"). Terminated hospitals are kept, with their
    termination code, so dbt can decide which ones count in county HHI.
    """
    missing = [name for name in COLUMNS if name not in chunk.columns]
    if missing:
        raise ValueError(f"POS file is missing expected columns: {missing}")
    is_ca = chunk["STATE_CD"].str.strip().str.upper() == "CA"
    is_hospital = chunk["PRVDR_CTGRY_CD"].str.strip().str.zfill(2) == HOSPITAL_CATEGORY
    kept = chunk.loc[is_ca & is_hospital, list(COLUMNS)].rename(columns=COLUMNS)
    kept["provider_category"] = kept["provider_category"].str.strip().str.zfill(2)
    kept["provider_subtype"] = kept["provider_subtype"].str.strip().str.zfill(2)
    kept["ccn"] = kept["ccn"].str.strip().str.zfill(6)
    return kept


def collect(chunks: Iterable[pd.DataFrame]) -> tuple[pd.DataFrame, int]:
    """Filter each chunk and return the California hospitals and the national row count."""
    kept: list[pd.DataFrame] = []
    national_rows = 0
    for chunk in chunks:
        national_rows += len(chunk)
        kept.append(filter_california_hospitals(chunk))
    if not kept:
        raise ValueError("POS file has no rows")
    hospitals = pd.concat(kept, ignore_index=True)
    if hospitals.empty:
        raise ValueError("No California hospitals found in the POS file")
    if hospitals["ccn"].duplicated().any():
        raise ValueError("Duplicate CCNs among California hospitals in the POS file")
    return hospitals, national_rows


def stream_and_filter(url: str) -> tuple[pd.DataFrame, int]:
    """Read the POS CSV from the network in chunks; nothing national touches disk."""
    with urllib.request.urlopen(url, timeout=TIMEOUT_SECONDS) as response:
        chunks = pd.read_csv(
            response,
            dtype=str,  # keeps leading zeros in CCNs, ZIPs and FIPS codes
            keep_default_na=False,
            na_values=[""],
            usecols=list(COLUMNS),
            chunksize=CHUNK_ROWS,
            encoding="latin-1",  # older CMS files are not valid UTF-8
        )
        return collect(chunks)


def write_parquet(frame: pd.DataFrame, path: Path) -> None:
    """Write to a temporary name, then rename, so partial files never look complete."""
    partial = path.with_name(path.name + ".part")
    frame.to_parquet(partial, index=False)
    partial.replace(path)


def main() -> None:
    """Stream, filter and record today's California POS hospital file."""
    today = date.today()
    parquet_path = RAW_DIR / f"cms_pos_hospitals_ca_{QUARTER}_{today.isoformat()}.parquet"

    hospitals, national_rows = stream_and_filter(POS_URL)
    write_parquet(hospitals, parquet_path)
    update_manifest(MANIFEST, parquet_path, len(hospitals), today, SOURCE)
    print(f"National rows read: {national_rows:,}")
    print(f"California hospitals kept: {len(hospitals):,}")
    print(f"Saved: {parquet_path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
