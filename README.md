# What Does It Actually Cost? Hospital Price Variation vs. Quality in California

An end-to-end data project using real U.S. hospital price transparency data, CMS quality ratings and Census data.

## Question

Does paying more at a hospital buy better quality, and how much do prices for the same service vary across hospitals and payers?

1. How much do negotiated prices for the same service vary across hospitals and payers in one market?
2. Is a higher price associated with higher CMS quality ratings, after controlling for hospital type, size and location?
3. Which hospital and market traits explain price, and which hospitals are high quality and low price?
4. How reliable is the data itself, and can an LLM reliably standardize its messy free-text fields?

## Scope

- **Region:** California
- **Services:** about 13 CMS "shoppable" services (imaging, labs, procedures, childbirth, joint replacement, office visit)
- **Out of scope:** physician fees billed separately; any one patient's out-of-pocket cost

## Status

Week 1: setup done; CMS hospital data downloaded and tested.

## Data sources

| Data | Source | Downloaded |
| --- | --- | --- |
| Negotiated prices | Trilliant Health free DuckDB data lake (filtered in the cloud) | TBD |
| Hospital quality | CMS Hospital General Information | 2026-12-15 |
| Local context | U.S. Census ACS 5-year | TBD |

## Data quality notes

### CMS Hospital General Information (downloaded 2026-12-15)

- **Coverage:** 5,435 hospitals nationally, 378 in California. No duplicate Facility IDs; every ID has 6 characters, and all California IDs start with `05`. CSV and Parquet row counts match, and the CSV hash is recorded in `data/MANIFEST.md`.
- **Missing star ratings:** 99 of 378 California hospitals (26%) have no overall rating, so the price vs. quality comparison can include at most 279 hospitals. Every quality result will report this coverage.
- **Hospital types in scope:** the core comparison uses acute care (275) and critical access (38) hospitals. Psychiatric, children's, VA, military and cancer hospitals do not compete on the same services, so they are excluded from the main analysis and reported separately where relevant.
- **Safety-net and rural status:** this file has neither. Planned sources:
  - Safety-net: CMS IPPS Final Rule Impact File (share of low-income, DSH, patients); top quartile flagged as safety-net.
  - Rural: USDA Rural-Urban Commuting Area (RUCA) codes joined by ZIP code, instead of using critical access status as a proxy.

## How to run

```bash
python3 -m venv ~/venvs/hpt
source ~/venvs/hpt/bin/activate
pip install -r requirements.txt
```

Then, in order:

```bash
python ingest/download_cms_hospitals.py         # CMS hospitals
python ingest/download_chhs_facilities.py       # California license and CCN lists
# Run ingest/colab_filter_prices.ipynb in Colab; put its two Parquet files in data/processed/
cd dbt && dbt build && cd ..                    # staging models
python analysis/match_facilities.py             # facility to CCN matching
cd dbt && dbt build && cd ..                    # crosswalk and marts
python analysis/readme_price_table.py           # refresh the table below
```

## Responsible use

Prices shown are negotiated facility rates, not anyone's out-of-pocket cost. This project uses only public, hospital-level data and no patient data.

## Prices by service

<!-- price-summary:start -->
Negotiated facility rates at California hospitals, not what a patient pays. Each hospital's median comes first; the table shows the spread of those medians. Services marked † may include physician fees and are left out of the quality analysis. Fewer than 30 hospitals is marked thin.

| Service | Code | Comparable rates | Hospitals | 10th pct | Median | 90th pct |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Complete blood count with differential | CPT 85025 | 10,416 | 271 | $8 | $9 | $37 |
| Comprehensive metabolic panel | CPT 80053 | 10,629 | 269 | $10 | $12 | $52 |
| Screening mammogram | CPT 77067 | 14,215 | 233 | $103 | $160 | $354 |
| MRI lower-limb joint (knee), no contrast | CPT 73721 | 14,090 | 237 | $261 | $376 | $1,123 |
| CT abdomen and pelvis, with contrast | CPT 74177 | 8,507 | 267 | $364 | $494 | $1,135 |
| MRI brain, with and without contrast | CPT 70553 | 9,725 | 261 | $397 | $560 | $1,847 |
| Diagnostic colonoscopy | CPT 45378 | 6,087 | 216 | $335 | $1,177 | $4,211 |
| Cataract removal with lens | CPT 66984 | 3,734 | 168 | $1,832 | $2,898 | $7,569 |
| Knee arthroscopy, meniscectomy | CPT 29881 | 4,475 | 194 | $1,721 | $4,188 | $9,473 |
| Major joint replacement or reattachment of lower extremity, without MCC | MS-DRG 470 | 3,530 | 176 | $17,651 | $21,134 | $32,480 |
| New patient office visit, moderate † | CPT 99204 | 5,173 | 135 | $69 | $155 | $400 |
| Vaginal delivery, routine care † | CPT 59400 | 1,509 | 108 | $1,994 | $3,534 | $9,802 |
| Cesarean delivery, routine care † | CPT 59510 | 1,582 | 103 | $1,995 | $3,639 | $10,844 |
<!-- price-summary:end -->
