"""Write the service price summary from dbt into README.md.

Usage, after dbt build: ~/venvs/hpt/bin/python analysis/readme_price_table.py
"""

import re
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
DATABASE = ROOT / "data" / "processed" / "hpt.duckdb"
README = ROOT / "README.md"
START, END = "<!-- price-summary:start -->", "<!-- price-summary:end -->"
NOTE = (
    "Negotiated facility rates at California hospitals, not what a patient pays. "
    "Hospitals are CMS hospitals (CCNs): price lists linked to the same CCN are pooled, "
    "and price lists with no usable CMS match are left out. "
    "Each hospital's median comes first; the table shows the spread of those medians. "
    "Services marked † may include physician fees and are left out of the quality analysis. "
    "Services marked ‡ are the 2 childbirth DRGs (807, 788) added after the real fit, descriptive only. "
    "Fewer than 30 hospitals is marked thin."
)


# Footnote mark for each services.csv billing note. An unknown note fails loudly, so a new
# note cannot silently inherit the wrong footnote.
MARKS = {
    "may include professional fees": "†",
    "added after pre-registration; descriptive only": "‡",
}


def mark(note: str | None) -> str:
    """Footnote mark for a service's billing note, or an empty string when it has none."""
    if not note:
        return ""
    if note not in MARKS:
        raise ValueError(f"no footnote mark for billing note {note!r}")
    return " " + MARKS[note]


def dollars(value: float | None) -> str:
    """Format a dollar amount, or a dash when there is none."""
    return "–" if value is None else f"${value:,.0f}"


def render(rows: list[tuple]) -> str:
    """Return the markdown table for summary rows."""
    lines = [
        "| Service | Code | Comparable rates | Hospitals | 10th pct | Median | 90th pct |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for service, code, code_type, note, rows_, hospitals, thin, p10, p50, p90 in rows:
        count = f"{hospitals} (thin)" if thin else str(hospitals)
        lines.append(
            f"| {service}{mark(note)} | {code_type} {code} | {rows_:,} | {count} "
            f"| {dollars(p10)} | {dollars(p50)} | {dollars(p90)} |"
        )
    return "\n".join(lines)


def replace_section(text: str, table: str) -> str:
    """Put the table between the markers, adding them at the end if missing."""
    block = f"{START}\n{NOTE}\n\n{table}\n{END}"
    if START not in text:
        return text.rstrip() + "\n\n## Prices by service\n\n" + block + "\n"
    return re.sub(re.escape(START) + ".*?" + re.escape(END), lambda _: block, text, flags=re.S)


def main() -> None:
    """Read the summary model and update the README."""
    with duckdb.connect(str(DATABASE), read_only=True) as con:
        rows = con.execute(
            """SELECT service, code, code_type, code_billing_note, comparable_rows, hospitals,
                      is_thin, p10_hospital_median, median_hospital_median, p90_hospital_median
               FROM service_price_summary
               WHERE comparable_rows > 0
               ORDER BY in_quality_model DESC, median_hospital_median"""
        ).fetchall()
    README.write_text(replace_section(README.read_text(), render(rows)))
    print(f"README updated with {len(rows)} services")


if __name__ == "__main__":
    main()
