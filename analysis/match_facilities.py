"""Match Trilliant facilities to CMS Certification Numbers (CCNs).

Usage, after dbt build: ~/venvs/hpt/bin/python analysis/match_facilities.py

Methods, tried in order, each only for facilities still unmatched:
1. license: the facility's California license number equals a state record's, or
   hcai_id: psychiatric health facilities publish their HCAI ID (106...) instead.
2. ccn_in_license_field: the hospital published a CCN where its license should be.
3. npi: an NPI the hospital published, then one from Trilliant's directory, equals a
   state record's NPI.
4. name_zip: the most similar hospital name within the same ZIP code.

State records are California hospitals from the CDPH locations file (Nov 2026), plus
crosswalk (Oct 2024) hospitals missing from it. A record's CCN comes from the locations
file unless that CCN is not in the CMS hospital file, is outside the hospital CCN
ranges, or was inherited from a parent while the crosswalk has the facility's own; then
the crosswalk's is used. Every disagreement between the two is logged.

Writes, to data/processed/:
- facility_ccn_matches_<date>.parquet: one row per Trilliant facility
- crosswalk_review_<date>.csv: unmatched, ambiguous or doubtful matches
- ccn_disagreements_<date>.csv: records where the two state files give different CCNs
"""

import re
from datetime import date
from pathlib import Path

import duckdb
import pandas as pd
from rapidfuzz import fuzz, process

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
DATABASE = PROCESSED / "hpt.duckdb"
LOCATIONS = RAW / "cdph_facility_locations_2026-12-16.parquet"
CROSSWALK = RAW / "chhs_elms_aspen_crosswalk_2026-12-16.parquet"

# Hospital types only; hospices, nursing homes and clinics are left out.
HOSPITAL_TYPES = (
    "GENERAL ACUTE CARE HOSPITAL",
    "ACUTE PSYCHIATRIC HOSPITAL",
    "CHEMICAL DEPENDENCY RECOVERY HOSPITAL",
)

# Name similarity is rapidfuzz token_set_ratio, 0-100, which ignores word order and
# extra words such as "a campus of".
# Accept at 90 or more when the runner-up in the ZIP code is at least 5 points lower:
# below that, same-ZIP campuses of one system are too easy to confuse.
ACCEPT_SCORE = 90
MIN_MARGIN = 5
# 70-89 goes to review rather than being accepted or discarded.
REVIEW_SCORE = 70
# A license or NPI match whose names score below this is kept but sent to review.
DOUBTFUL_NAME_SCORE = 60

NAME_NOISE = re.compile(
    r"\b(the|inc|llc|lp|corp|corporation|of|and|d/p|dba|a|campus|ca|california)\b"
)


def normalize_name(name: str | None) -> str:
    """Lowercase a name and remove punctuation and legal or filler words."""
    if not name:
        return ""
    text = re.sub(r"[^a-z0-9/ ]", " ", name.lower().replace("&", " and "))
    text = re.sub(r"\bst\b", "saint", text)
    return " ".join(NAME_NOISE.sub(" ", text).split())


def name_score(left: str | None, right: str | None) -> float:
    """Similarity of two hospital names, 0-100."""
    return fuzz.token_set_ratio(normalize_name(left), normalize_name(right))


# Last four digits of hospital CCNs (CMS State Operations Manual, section 2779A1):
# short-term 0001-0879, critical access 1300-1399, long-term 2000-2299,
# rehabilitation 3025-3099, children's 3300-3399, psychiatric 4000-4499.
# Others, such as 98xx and 99xx, are not hospitals.
HOSPITAL_CCN_RANGES = ((1, 879), (1300, 1399), (2000, 2299), (3025, 3099), (3300, 3399),
                       (4000, 4499))


def is_hospital_ccn(ccn: str | None) -> bool:
    """True when a CCN is six digits and its last four fall in a hospital range."""
    if not ccn or not re.fullmatch(r"\d{6}", ccn):
        return False
    suffix = int(ccn[2:])
    return any(low <= suffix <= high for low, high in HOSPITAL_CCN_RANGES)


def choose_ccn(
    location_ccn: str | None,
    crosswalk_ccn: str | None,
    uses_parent: bool,
    cms_ccns: set[str],
) -> tuple[str | None, str | None]:
    """Return the CCN to use and which file it came from.

    The newer locations file wins unless its CCN is not in the CMS hospital file, is
    outside the hospital ranges, or is a parent's CCN while the crosswalk has the
    facility's own. Then the crosswalk wins, if it has a CCN.
    """
    if location_ccn and crosswalk_ccn and location_ccn != crosswalk_ccn:
        location_doubtful = (
            location_ccn not in cms_ccns or not is_hospital_ccn(location_ccn) or uses_parent
        )
        if location_doubtful:
            return crosswalk_ccn, "crosswalk"
    if location_ccn:
        return location_ccn, "locations"
    if crosswalk_ccn:
        return crosswalk_ccn, "crosswalk"
    return None, None


def facility_name_score(fac: pd.Series, state_name: str) -> float:
    """Best similarity across the facility's names.

    hospital_name is often the legal owner (for example DIGNITY HEALTH), so the
    location and directory names are tried too.
    """
    names = [fac["hospital_name"], fac.get("location_name"), fac.get("directory_organization_name")]
    for part in str(fac.get("location_name") or "").split("; "):
        names.append(part)
    return max(name_score(n, state_name) for n in names if isinstance(n, str) and n)


def best_name_match(
    name: str, candidates: pd.DataFrame
) -> tuple[pd.Series | None, float, float]:
    """Return the best-scoring candidate, its score and the runner-up's score."""
    if candidates.empty:
        return None, 0.0, 0.0
    scores = process.extract(
        normalize_name(name),
        [normalize_name(n) for n in candidates["facname"]],
        scorer=fuzz.token_set_ratio,
        limit=None,
    )
    # Several records can share one CCN (campuses); they are not real competitors.
    ranked = sorted(scores, key=lambda item: -item[1])
    best = candidates.iloc[ranked[0][2]]
    others = [s for _, s, i in ranked[1:] if candidates.iloc[i]["ccn"] != best["ccn"]]
    return best, ranked[0][1], (others[0] if others else 0.0)


def load_state_records(
    con: duckdb.DuckDBPyConnection, cms_ccns: set[str]
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return California hospital records with chosen CCNs, and the CCN disagreements."""
    types = ", ".join(f"'{t}'" for t in HOSPITAL_TYPES)
    records = con.execute(
        f"""
        WITH loc AS (FROM read_parquet('{LOCATIONS}')),
        cw AS (FROM read_parquet('{CROSSWALK}')),
        located AS (
            SELECT l.FACID AS facid, l.FACNAME AS facname, l.LICENSE_NUMBER AS license_number,
                   l.NPI AS npi, l.ZIP AS zip, l.CITY AS city, l.FAC_FDR AS facility_type,
                   l.CRITICAL_ACCESS_HOSPITAL = 'Y' AS is_critical_access,
                   -- Campuses flagged USE PARENT MATCH are certified under their parent.
                   CASE WHEN l.FLAG = 'USE PARENT MATCH' THEN coalesce(p.CCN, l.CCN)
                        ELSE l.CCN END AS location_ccn,
                   l.FLAG = 'USE PARENT MATCH' AS uses_parent,
                   'locations' AS record_source, l.HCAI_ID AS hcai_id
            FROM loc l LEFT JOIN loc p ON p.FACID = l.PARENT_FACID
            WHERE l.FAC_FDR IN ({types})
        ),
        crosswalk_only AS (
            SELECT ELMS_FACID, FACNAME, LICENSE_NUMBER, NPI, NULL, NULL, FAC_FDR, false,
                   NULL, false, 'crosswalk', HCAI_ID
            FROM cw
            WHERE FAC_FDR IN ({types}) AND ELMS_FACID NOT IN (SELECT facid FROM located)
        ),
        unioned AS (SELECT * FROM located UNION ALL SELECT * FROM crosswalk_only)
        SELECT u.*, c.CCN AS crosswalk_ccn
        FROM unioned u LEFT JOIN cw c ON c.ELMS_FACID = u.facid
        """
    ).df()
    chosen = [
        choose_ccn(a if present(a) else None, b if present(b) else None, present(u) and bool(u), cms_ccns)
        for a, b, u in zip(records["location_ccn"], records["crosswalk_ccn"], records["uses_parent"])
    ]
    records["ccn"] = [c for c, _ in chosen]
    records["ccn_source"] = [s for _, s in chosen]
    disagreements = records[
        records["location_ccn"].notna()
        & records["crosswalk_ccn"].notna()
        & (records["location_ccn"] != records["crosswalk_ccn"])
    ][["facid", "facname", "license_number", "location_ccn", "crosswalk_ccn", "uses_parent",
       "ccn", "ccn_source"]]
    return records, disagreements


def unique_ccn(rows: pd.DataFrame) -> tuple[str | None, str]:
    """Return the single CCN among matching records, or explain why there is none."""
    ccns = rows["ccn"].dropna().unique()
    if len(ccns) == 1:
        return ccns[0], "matched"
    if len(ccns) > 1:
        return None, "ambiguous"
    return None, "no_ccn" if len(rows) else "unmatched"


def present(value: object) -> bool:
    """True for a real value; false for None, NaN, pandas NA or an empty list."""
    if value is None:
        return False
    if isinstance(value, (list, tuple)) or hasattr(value, "__len__") and not isinstance(value, str):
        return len(value) > 0
    return not pd.isna(value)


def match_by_ids(fac: pd.Series, records: pd.DataFrame, cms_ccns: set[str]) -> dict | None:
    """Try license, CCN in the license field, then NPIs. Return a result, or None."""
    tries = []
    if present(fac["license_number"]):
        tries.append(("license", records[records["license_number"] == fac["license_number"]]))
        tries.append(("hcai_id", records[records["hcai_id"] == fac["license_number"]]))
    if present(fac["ccn_in_license_field"]) and fac["ccn_in_license_field"] in cms_ccns:
        return {"method": "ccn_in_license_field", "status": "matched",
                "ccn": fac["ccn_in_license_field"]}
    for column in ("npi_published", "npi_directory"):
        if present(fac[column]):
            tries.append((column, records[records["npi"].isin(list(fac[column]))]))

    fallback = None  # An ambiguous or CCN-less hit, kept if nothing better turns up.
    for method, rows in tries:
        ccn, status = unique_ccn(rows)
        if status == "unmatched":
            continue
        first = rows[rows["ccn"] == ccn].iloc[0] if ccn else rows.iloc[0]
        result = {"method": method, "status": status, "ccn": ccn,
                  "state_facid": first["facid"], "state_name": first["facname"]}
        if status == "matched":
            return result
        fallback = fallback or result
    return fallback


def match_by_name(fac: pd.Series, records: pd.DataFrame) -> dict | None:
    """Find the most similar hospital name in the same ZIP code."""
    if not present(fac["zip_code"]):
        return None
    best, score, runner_up = best_name_match(
        fac["hospital_name"], records[records["zip"] == fac["zip_code"]]
    )
    if best is None or score < REVIEW_SCORE:
        return {"score": score, "runner_up": runner_up} if best is not None else None
    accepted = score >= ACCEPT_SCORE and score - runner_up >= MIN_MARGIN and present(best["ccn"])
    return {"method": "name_zip", "status": "matched" if accepted else "review",
            "ccn": best["ccn"], "state_facid": best["facid"], "state_name": best["facname"],
            "score": score, "runner_up": runner_up}


def match_facility(fac: pd.Series, records: pd.DataFrame, cms_ccns: set[str]) -> dict:
    """Try IDs first, then name and ZIP, and return one result row."""
    result = {"method": None, "status": "unmatched", "ccn": None, "state_facid": None,
              "state_name": None, "score": None, "runner_up": None}
    by_ids = match_by_ids(fac, records, cms_ccns)
    if by_ids and by_ids["status"] == "matched":
        result.update(by_ids)
    else:
        by_name = match_by_name(fac, records)
        if by_name and by_name.get("status") == "matched":
            result.update(by_name)
        else:
            # Keep the most informative partial result for review.
            result.update(by_ids or {})
            if by_name:
                result.update({k: v for k, v in by_name.items()
                               if k in ("score", "runner_up") or not by_ids})
    if result["status"] == "matched" and result["score"] is None and result["state_name"]:
        result["score"] = facility_name_score(fac, result["state_name"])
    if result["status"] == "matched" and result["ccn"] not in cms_ccns:
        result["status"] = "ccn_not_in_cms"
    return result


def outcome(row: pd.Series) -> str:
    """One label per facility for reporting."""
    if row["status"] == "matched":
        return "review: names differ" if row["doubtful_name"] else "matched"
    return {"ccn_not_in_cms": "CCN not in CMS ratings file", "no_ccn": "state record has no CCN",
            "ambiguous": "review: several CCNs", "review": "review: name match"}.get(
        row["status"], "unmatched")


def rates_by_method(matches: pd.DataFrame) -> pd.DataFrame:
    """Facilities and price lists by method and outcome."""
    table = matches.assign(method=matches["method"].fillna("none"), outcome=matches.apply(outcome, axis=1))
    return table.groupby(["method", "outcome"]).agg(
        facilities=("facility_id", "size"), price_lists=("price_list_id", "nunique")
    ).reset_index()


def rates_by_cms_type(matches: pd.DataFrame, cms: pd.DataFrame) -> pd.DataFrame:
    """Share of California CMS hospitals, by type, linked to a price list."""
    confident = matches[matches.apply(outcome, axis=1).eq("matched")]
    linked = set(confident["ccn"])
    priced = set(confident.loc[confident["has_comparable_prices"], "ccn"])
    table = cms.assign(linked=cms["ccn"].isin(linked), priced=cms["ccn"].isin(priced))
    out = table.groupby("hospital_type").agg(
        cms_hospitals=("ccn", "size"), linked=("linked", "sum"), with_comparable_prices=("priced", "sum")
    )
    out["linked_pct"] = (100 * out["linked"] / out["cms_hospitals"]).round(1)
    out["priced_pct"] = (100 * out["with_comparable_prices"] / out["cms_hospitals"]).round(1)
    return out.sort_values("cms_hospitals", ascending=False).reset_index()


def main() -> None:
    """Match every facility, print rates and write the output files."""
    today = date.today().isoformat()
    with duckdb.connect(str(DATABASE), read_only=True) as con:
        facilities = con.execute(
            """SELECT f.*, exists(SELECT 1 FROM stg_prices p
                                  WHERE p.price_list_id = f.price_list_id
                                    AND p.is_comparable_dollar) AS has_comparable_prices
               FROM stg_facilities f"""
        ).df()
        cms = con.execute("SELECT ccn, hospital_type FROM stg_cms_hospitals WHERE state = 'CA'").df()
        cms_ccns = set(cms["ccn"])
        records, disagreements = load_state_records(con, cms_ccns)

    results = pd.DataFrame([match_facility(f, records, cms_ccns) for _, f in facilities.iterrows()])
    matches = pd.concat([facilities[["facility_id", "price_list_id", "hospital_name",
                                     "location_name", "directory_organization_name",
                                     "license_number_raw", "zip_code", "has_comparable_prices"]],
                         results], axis=1)
    matches = matches.merge(cms, on="ccn", how="left")
    matches["doubtful_name"] = (
        matches["status"].eq("matched")
        & matches["method"].isin(["license", "hcai_id", "npi_published", "npi_directory"])
        & (matches["score"] < DOUBTFUL_NAME_SCORE)
    )

    matches["outcome"] = matches.apply(outcome, axis=1)

    PROCESSED.mkdir(exist_ok=True)
    matches["facility_id"] = matches["facility_id"].astype(str)
    matches.to_parquet(PROCESSED / f"facility_ccn_matches_{today}.parquet", index=False)
    review = matches[matches["outcome"].ne("matched")].sort_values(["outcome", "hospital_name"])
    review.drop(columns=["facility_id"]).to_csv(PROCESSED / f"crosswalk_review_{today}.csv", index=False)
    disagreements.to_csv(PROCESSED / f"ccn_disagreements_{today}.csv", index=False)

    pd.set_option("display.width", 200)
    print(f"State hospital records: {len(records):,} | CCN disagreements: {len(disagreements)}")
    print(f"Review rows: {len(review)} | written to data/processed/\n")
    print(rates_by_method(matches).to_string(index=False), "\n")
    print(rates_by_cms_type(matches, cms).to_string(index=False))


if __name__ == "__main__":
    main()
