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
Negotiated facility rates at California hospitals, not what a patient pays. Hospitals are CMS hospitals (CCNs): price lists linked to the same CCN are pooled, and price lists with no usable CMS match are left out. Each hospital's median comes first; the table shows the spread of those medians. Services marked † may include physician fees and are left out of the quality analysis. Fewer than 30 hospitals is marked thin.

| Service | Code | Comparable rates | Hospitals | 10th pct | Median | 90th pct |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Complete blood count with differential | CPT 85025 | 9,955 | 250 | $8 | $9 | $37 |
| Comprehensive metabolic panel | CPT 80053 | 10,352 | 248 | $10 | $12 | $52 |
| Screening mammogram | CPT 77067 | 14,170 | 217 | $103 | $168 | $432 |
| MRI lower-limb joint (knee), no contrast | CPT 73721 | 13,814 | 220 | $270 | $380 | $1,153 |
| CT abdomen and pelvis, with contrast | CPT 74177 | 8,416 | 250 | $390 | $499 | $1,144 |
| MRI brain, with and without contrast | CPT 70553 | 9,587 | 244 | $397 | $591 | $2,006 |
| Diagnostic colonoscopy | CPT 45378 | 6,087 | 201 | $331 | $1,190 | $4,649 |
| Cataract removal with lens | CPT 66984 | 3,734 | 154 | $1,838 | $2,954 | $8,132 |
| Knee arthroscopy, meniscectomy | CPT 29881 | 4,475 | 179 | $1,762 | $4,188 | $9,597 |
| Major joint replacement or reattachment of lower extremity, without MCC | MS-DRG 470 | 3,498 | 163 | $18,329 | $21,237 | $32,668 |
| New patient office visit, moderate † | CPT 99204 | 5,131 | 126 | $69 | $152 | $360 |
| Vaginal delivery, routine care † | CPT 59400 | 1,509 | 101 | $1,994 | $3,534 | $9,869 |
| Cesarean delivery, routine care † | CPT 59510 | 1,582 | 96 | $1,995 | $3,795 | $10,986 |
<!-- price-summary:end -->
