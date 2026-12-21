# Project rules for Claude Code

## Goal
Analyze real U.S. hospital price transparency data (California, ~13 shoppable services) against CMS quality ratings. Portfolio project for data analyst / data scientist roles.

## Layout
- `ingest/` Python scripts that download sources into `data/raw/` (date in file name) and log row counts
- `dbt/` models: staging -> intermediate -> marts (star schema)
- `llm/` prompts (versioned), gold labels, model labels, evaluation
- `analysis/` notebooks and SQL for statistics and ML
- `dashboard/` offline interactive dashboard: index.html (data embedded) plus plotly.min.js beside it, built by dashboard/build_dashboard.py; keep the two files together for offline use; screenshots in `dashboard/screenshots/`
- `docs/decision_log.md` one line per session: what Claude suggested vs. what I chose

## Rules
- Never commit anything in `data/raw/` or `data/processed/`, any `.duckdb` file, or `.env`.
- The laptop has little free disk space. Never download the full national price dataset locally; filtering happens in Colab or Codespaces, and only small Parquet files come back.
- Prefer Parquet over CSV. Keep only needed columns.
- Python: type hints, docstrings, small functions. Write a pytest for every transform.
- Explain every statistical choice in a comment (why this model, test or threshold).
- Before installing a new package, ask me first and add it to `requirements.txt`.
- The project lives at `~/Projects/hospital-price-transparency`. The Python environment lives at `~/venvs/hpt`, outside the project.
- Show me each command before running anything that deletes files or uses the network.

## Ethics
- Never present a negotiated rate as a patient's cost.
- Never rank hospitals on price alone; always show quality and data coverage.
- Report safety-net and rural hospitals separately.
- No patient-level data, ever.
