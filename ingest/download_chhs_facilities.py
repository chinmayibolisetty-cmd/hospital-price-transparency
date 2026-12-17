"""Download California facility lists used to link price data to CMS hospitals.

Usage: ~/venvs/hpt/bin/python ingest/download_chhs_facilities.py

- Licensed and Certified Healthcare Facility Crosswalk (ELMS-ASPEN): state license
  number to CMS Certification Number (CCN). Primary matching source.
- Licensed and Certified Healthcare Facility Locations (CDPH): license number and NPI.
  Fallback matching source.

Saves a Parquet copy (needed columns only, as text) to data/raw/ with today's date,
saves the data dictionaries beside them, and records the original files' checksums in
data/MANIFEST.md. The locations file lists administrator names and contact details, so
its original CSV is deleted once its checksum is recorded; those columns never reach
the Parquet copy. The crosswalk has no personal fields, so its original is kept.
"""

import json
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import pandas as pd

from download_cms_hospitals import MANIFEST, RAW_DIR, ROOT, download_file, update_manifest

CATALOG = "https://data.chhs.ca.gov/api/3/action/package_show?id="
TIMEOUT_SECONDS = 60


@dataclass(frozen=True)
class Resource:
    """One file in a CHHS dataset."""

    dataset: str
    resource_id: str
    stem: str
    is_data: bool = True
    columns: tuple[str, ...] | None = None  # None keeps every column.
    keep_original: bool = True


RESOURCES = [
    Resource("licensed-facility-crosswalk", "d90d1858-fb94-45cd-ba62-eb8ff997384b",
             "chhs_elms_aspen_crosswalk"),
    Resource("licensed-facility-crosswalk", "5da6b920-b646-4324-b86c-3c4b1405fc42",
             "chhs_elms_aspen_crosswalk_dictionary", is_data=False),
    Resource(
        "healthcare-facility-locations", "f0ae5731-fef8-417f-839d-54a0ed3a126e",
        "cdph_facility_locations",
        columns=(
            "FACID", "FACNAME", "LICENSE_NUMBER", "LICENSE_STATUS_DESCRIPTION",
            "LICENSED_CERTIFIED", "CCN", "NPI", "FLAG", "PARENT_FACID", "ISFACMAIN",
            "FAC_FAC_RELATIONSHIP_TYPE_CODE", "FAC_TYPE_CODE", "FAC_FDR",
            "CRITICAL_ACCESS_HOSPITAL", "TERMINAT_SW", "CAPACITY", "ADDRESS", "CITY", "ZIP",
            "COUNTY_NAME", "LATITUDE", "LONGITUDE", "HCAI_ID", "DATA_DATE",
        ),
        keep_original=False,
    ),
    Resource("healthcare-facility-locations", "dcc79560-c7ae-49f3-9b04-d498667e5572",
             "cdph_facility_locations_dictionary", is_data=False),
]


def resource_url(package: dict, resource_id: str) -> str:
    """Return a resource's download link from a CHHS catalog response."""
    for item in package["result"]["resources"]:
        if item["id"] == resource_id:
            return item["url"]
    raise ValueError(f"Resource {resource_id} is no longer in the catalog")


def fetch_package(dataset: str) -> dict:
    """Read one dataset's catalog entry."""
    with urllib.request.urlopen(CATALOG + dataset, timeout=TIMEOUT_SECONDS) as response:
        return json.load(response)


def without_default_port(url: str) -> str:
    """Remove ':443' from an https link.

    CHHS redirects to a signed storage link that names port 443. Python then sends
    that port in the Host header, and the storage service rejects the signature.
    """
    parts = urllib.parse.urlsplit(url)
    if parts.scheme == "https" and parts.port == 443:
        parts = parts._replace(netloc=parts.hostname)
    return urllib.parse.urlunsplit(parts)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Stop at the first redirect so its link can be read."""

    def redirect_request(self, *args: object) -> None:
        return None


def storage_url(url: str) -> str:
    """Follow the CHHS download link one step and return the fixed storage link."""
    try:
        with urllib.request.build_opener(_NoRedirect).open(url, timeout=TIMEOUT_SECONDS):
            return url  # Served directly, no redirect.
    except urllib.error.HTTPError as error:
        if error.code not in (301, 302, 303, 307, 308):
            raise
        return without_default_port(error.headers["Location"])


def read_table(path: Path) -> pd.DataFrame:
    """Read a CSV or the first sheet of an Excel file, every column as text.

    Text keeps leading zeros in license numbers, CCNs and ZIP codes.
    """
    if path.suffix == ".csv":
        frame = pd.read_csv(path, dtype=str, keep_default_na=False, na_values=[""])
    else:
        frame = pd.read_excel(path, dtype=str, keep_default_na=False, na_values=[""])
    if frame.empty:
        raise ValueError(f"{path.name} has no rows")
    return frame


def select_columns(frame: pd.DataFrame, columns: tuple[str, ...] | None) -> pd.DataFrame:
    """Keep only the listed columns, and stop if any is missing."""
    if columns is None:
        return frame
    missing = [name for name in columns if name not in frame.columns]
    if missing:
        raise ValueError(f"Expected columns are missing: {missing}")
    return frame[list(columns)]


def source_label(package: dict) -> str:
    """Describe the dataset for the manifest, with its catalog link."""
    result = package["result"]
    link = f"https://data.chhs.ca.gov/dataset/{result['name']}"
    return f"[{result['title']}]({link}), updated {result['metadata_modified'][:10]}"


def main() -> None:
    """Download every resource and convert the data files."""
    today = date.today()
    packages = {r.dataset: fetch_package(r.dataset) for r in RESOURCES}
    for resource in RESOURCES:
        url = resource_url(packages[resource.dataset], resource.resource_id)
        path = RAW_DIR / f"{resource.stem}_{today.isoformat()}{Path(url).suffix.lower()}"
        download_file(storage_url(url), path)
        if not resource.is_data:
            print(f"Saved {path.relative_to(ROOT)}")
            continue
        table = select_columns(read_table(path), resource.columns)
        parquet = path.with_suffix(".parquet")
        table.to_parquet(parquet, index=False)
        # The checksum is of the original file, so it is recorded before any deletion.
        update_manifest(MANIFEST, path, len(table), today, source_label(packages[resource.dataset]))
        print(f"Saved {parquet.relative_to(ROOT)}: {len(table):,} rows, {table.shape[1]} columns")
        if not resource.keep_original:
            path.unlink()
            print(f"Deleted {path.relative_to(ROOT)} (checksum is in the manifest)")


if __name__ == "__main__":
    main()
