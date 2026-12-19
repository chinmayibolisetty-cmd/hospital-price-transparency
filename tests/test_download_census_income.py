"""Tests for ingest/download_census_income.py. No network; the key and data are made up."""

import io
import sys
import urllib.error
from pathlib import Path
from typing import Any

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ingest"))

import download_census_income as census  # noqa: E402

FAKE_KEY = "not-a-real-key-123"
HEADER = ["NAME", census.INCOME_VARIABLE, "state", "county"]


def http_error(code: int) -> urllib.error.HTTPError:
    """An HTTPError whose URL carries the key, as a real one would."""
    url = f"https://api.census.gov/data/2025/acs/acs5?key={FAKE_KEY}"
    return urllib.error.HTTPError(url, code, "error", {}, io.BytesIO(b""))  # type: ignore[arg-type]


def test_get_api_key_reads_env_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("CENSUS_API_KEY", raising=False)
    env = tmp_path / ".env"
    env.write_text(f"CENSUS_API_KEY={FAKE_KEY}\n")
    assert census.get_api_key(env) == FAKE_KEY


def test_get_api_key_missing_raises(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("CENSUS_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="not set"):
        census.get_api_key(tmp_path / "absent.env")


def test_build_query_has_no_key() -> None:
    endpoint, params = census.build_query(2024)
    assert endpoint == "https://api.census.gov/data/2024/acs/acs5"
    assert "key" not in params
    assert params["in"] == "state:06"


def test_fetch_year_404_returns_none(monkeypatch: pytest.MonkeyPatch) -> None:
    def raise_404(*args: Any, **kwargs: Any) -> None:
        raise http_error(404)

    monkeypatch.setattr(census.urllib.request, "urlopen", raise_404)
    assert census.fetch_year(2025, FAKE_KEY) is None


def test_fetch_year_error_hides_key(monkeypatch: pytest.MonkeyPatch) -> None:
    def raise_500(*args: Any, **kwargs: Any) -> None:
        raise http_error(500)

    monkeypatch.setattr(census.urllib.request, "urlopen", raise_500)
    with pytest.raises(RuntimeError) as info:
        census.fetch_year(2025, FAKE_KEY)
    assert FAKE_KEY not in str(info.value)
    assert info.value.__cause__ is None and info.value.__suppress_context__


def test_fetch_newest_falls_back(monkeypatch: pytest.MonkeyPatch) -> None:
    answers = {2025: None, 2024: [HEADER, ["Alameda County, California", "1", "06", "001"]]}
    monkeypatch.setattr(census, "fetch_year", lambda year, key: answers[year])
    year, rows = census.fetch_newest(FAKE_KEY, (2025, 2024))
    assert year == 2024 and len(rows) == 2


def test_fetch_newest_none_published(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(census, "fetch_year", lambda year, key: None)
    with pytest.raises(RuntimeError, match="No ACS"):
        census.fetch_newest(FAKE_KEY, (2025, 2024))


def test_parse_rows_builds_fips_and_nulls_sentinels() -> None:
    rows = [
        HEADER,
        ["Butte County, California", "66000", "06", "7"],
        ["Alpine County, California", "-666666666", "06", "003"],
    ]
    frame = census.parse_rows(rows, 2024)
    assert frame["county_fips"].tolist() == ["06003", "06007"]
    assert frame["median_household_income"].isna().tolist() == [True, False]
    assert frame.loc[1, "median_household_income"] == 66000
    assert set(frame["acs_year"]) == {2024}


def test_parse_rows_rejects_empty_and_bad_header() -> None:
    with pytest.raises(ValueError, match="no data"):
        census.parse_rows([HEADER], 2024)
    with pytest.raises(ValueError, match="missing"):
        census.parse_rows([["NAME", "state"], ["x", "06"]], 2024)
