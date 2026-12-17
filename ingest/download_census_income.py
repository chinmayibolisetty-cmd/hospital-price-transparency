"""Download ACS 5-year median household income for California counties.

Usage: ~/venvs/hpt/bin/python ingest/download_census_income.py

Reads CENSUS_API_KEY from .env. The key is never printed, logged or written to
disk, and error messages show the request without it. Tries the newest ACS
5-year release first and falls back one year if it is not published yet.
Writes the raw JSON response and a Parquet file to data/raw/ and records the
JSON in data/MANIFEST.md.
"""

import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parent))

from download_cms_hospitals import update_manifest  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
MANIFEST = ROOT / "data" / "MANIFEST.md"
ENV_FILE = ROOT / ".env"

# 2025 = ACS 2021-2025 (returned 404 on 2026-12-17); 2024 = ACS 2020-2024.
ACS_YEARS: tuple[int, ...] = (2025, 2024)
STATE_FIPS = "06"  # California
INCOME_VARIABLE = "B19013_001E"  # median household income, past 12 months, inflation-adjusted
TIMEOUT_SECONDS = 60
# The Census API uses large negative codes (e.g. -666666666) for estimates that
# are suppressed or cannot be computed; they are not incomes.
MIN_VALID_INCOME = 0


def get_api_key(env_file: Path = ENV_FILE) -> str:
    """Return CENSUS_API_KEY from .env or the environment, without echoing it."""
    load_dotenv(env_file)
    key = os.getenv("CENSUS_API_KEY", "").strip()
    if not key:
        raise RuntimeError("CENSUS_API_KEY is not set in .env")
    return key


def build_query(year: int) -> tuple[str, dict[str, str]]:
    """Return the endpoint and query parameters for one ACS year, without the key."""
    endpoint = f"https://api.census.gov/data/{year}/acs/acs5"
    params = {
        "get": f"NAME,{INCOME_VARIABLE}",
        "for": "county:*",
        "in": f"state:{STATE_FIPS}",
    }
    return endpoint, params


def fetch_year(year: int, key: str) -> list[list[str]] | None:
    """Fetch one ACS year. Returns None if that release is not published (HTTP 404).

    Errors are re-raised without the request URL, which contains the key.
    """
    endpoint, params = build_query(year)
    url = f"{endpoint}?{urllib.parse.urlencode({**params, 'key': key})}"
    try:
        with urllib.request.urlopen(url, timeout=TIMEOUT_SECONDS) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return None
        raise RuntimeError(f"Census API returned HTTP {error.code} for {endpoint}") from None
    except (urllib.error.URLError, json.JSONDecodeError) as error:
        raise RuntimeError(
            f"Census API request failed for {endpoint}: {type(error).__name__}"
        ) from None


def fetch_newest(key: str, years: tuple[int, ...] = ACS_YEARS) -> tuple[int, list[list[str]]]:
    """Return the newest published ACS year and its rows."""
    for year in years:
        rows = fetch_year(year, key)
        if rows is not None:
            return year, rows
    raise RuntimeError(f"No ACS 5-year release found for years {years}")


def parse_rows(rows: list[list[Any]], year: int) -> pd.DataFrame:
    """Turn the API's list of lists into one row per county.

    The first row is the header. County FIPS is state + county (5 digits) and
    joins to the CMS county through a name or FIPS crosswalk in dbt.
    """
    if len(rows) < 2:
        raise ValueError("Census response has no data rows")
    frame = pd.DataFrame(rows[1:], columns=rows[0])
    expected = {"NAME", INCOME_VARIABLE, "state", "county"}
    if not expected.issubset(frame.columns):
        raise ValueError(f"Census response is missing columns: {expected - set(frame.columns)}")
    income = pd.to_numeric(frame[INCOME_VARIABLE], errors="coerce")
    return pd.DataFrame(
        {
            "county_fips": frame["state"].str.zfill(2) + frame["county"].str.zfill(3),
            "county_name": frame["NAME"],
            "median_household_income": income.where(income >= MIN_VALID_INCOME).astype("Int64"),
            "acs_year": year,
        }
    ).sort_values("county_fips", ignore_index=True)


def write_json(rows: list[list[Any]], path: Path) -> None:
    """Save the raw response (it does not contain the key)."""
    path.write_text(json.dumps(rows), encoding="utf-8")


def main() -> None:
    """Download, convert and record California county income."""
    today = date.today()
    year, rows = fetch_newest(get_api_key())
    stem = f"census_acs5_{year}_county_income_ca_{today.isoformat()}"
    json_path = RAW_DIR / f"{stem}.json"
    parquet_path = RAW_DIR / f"{stem}.parquet"

    counties = parse_rows(rows, year)
    write_json(rows, json_path)
    counties.to_parquet(parquet_path, index=False)
    source = (
        f"[Census ACS 5-year {year - 4}-{year}, {INCOME_VARIABLE}]"
        f"(https://api.census.gov/data/{year}/acs/acs5); California counties"
    )
    update_manifest(MANIFEST, json_path, len(counties), today, source)
    print(f"ACS 5-year release: {year - 4}-{year}")
    print(f"Counties: {len(counties)}; missing income: {counties['median_household_income'].isna().sum()}")
    print(f"Saved: {parquet_path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
