"""Tests for analysis/readme_price_table.py."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "analysis"))

import pytest  # noqa: E402

import readme_price_table as table  # noqa: E402

ROWS = [
    ("MRI brain", "70553", "CPT", None, 1500, 120, False, 300.0, 500.0, 900.0),
    ("Office visit", "99204", "CPT", "may include professional fees", 40, 12, True, None, 150.0, 1234.5),
]


def test_render_marks_notes_thin_services_and_missing_values() -> None:
    lines = table.render(ROWS).splitlines()
    assert lines[2] == "| MRI brain | CPT 70553 | 1,500 | 120 | $300 | $500 | $900 |"
    assert lines[3] == "| Office visit † | CPT 99204 | 40 | 12 (thin) | – | $150 | $1,234 |"


def test_replace_section_adds_then_replaces() -> None:
    first = table.replace_section("# Title\n", "old")
    second = table.replace_section(first, "new")
    assert first.count(table.START) == 1 and "old" in first
    assert second.count(table.START) == 1 and "new" in second and "old" not in second


def test_mark_by_note() -> None:
    assert table.mark(None) == ""
    assert table.mark("may include professional fees") == " †"
    assert table.mark("added after pre-registration; descriptive only") == " ‡"
    with pytest.raises(ValueError):
        table.mark("some new note")
