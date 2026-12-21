# What Does It Actually Cost? Hospital Price Variation vs. Quality in California

**[Open the interactive dashboard →](https://chinmayibolisetty-cmd.github.io/hospital-price-transparency/)**

An end-to-end data project using real U.S. hospital price transparency data, CMS quality ratings and Census data.

## Key findings

- **Stars vs. price:** each additional CMS star is associated with [+3.4% higher commercial prices (95% CI −2.1% to +9.2%)](analysis/RESULTS.md#primary-result-rq2-stars-and-price). Under the pre-registered rule this is **inconclusive**: the data rule out a premium larger than about 9% per star, but not a modest one.
- **Market concentration:** hospitals in a county at the 90th percentile of concentration are associated with [about 36% higher prices than hospitals in a median county (95% CI +15% to +61%)](analysis/RESULTS.md#rq3-which-traits-go-with-price-and-who-is-high-quality-and-low-price). This is an association, not evidence that concentration causes higher prices.
- **Health systems:** [more than three-quarters (78%) of the price variation between hospitals is at the health-system level](analysis/RESULTS.md#rq1-how-much-do-prices-vary-and-where).
- **Hospital vs. payer:** [procedures vary more by hospital than by payer, while imaging and lab tests vary more by payer](analysis/RESULTS.md#rq1-how-much-do-prices-vary-and-where).
- **Scope:** negotiated facility rates, not patient costs, for 200 California acute care hospitals; analysis plan in [PLAN.md](analysis/PLAN.md), fixed before any real fit and tagged [preregistration-v1](../../tree/preregistration-v1), [v2](../../tree/preregistration-v2) and [v3](../../tree/preregistration-v3).

## Dashboard

[Open it online](https://chinmayibolisetty-cmd.github.io/hospital-price-transparency/), or double-click [dashboard/index.html](dashboard/index.html) to use it offline (details in [dashboard/README.md](dashboard/README.md)).

![Overview: key findings and the price spread for each service](dashboard/screenshots/overview.png)
*Overview: headline results and how far prices for each service spread across acute care hospitals.*

![Quality vs. price: the star-rating estimate with every sensitivity check, and star rating vs. price index](dashboard/screenshots/quality_vs_price.png)
*Quality vs. price: the per-star estimate with every sensitivity check, and each hospital's star rating against its price index.*

![Price explorer: a map and sortable table of hospital prices for one service](dashboard/screenshots/price_explorer.png)
*Price explorer: pick a service to map each hospital's median negotiated rate against the state median, with stars and insurer counts.*

![Markets and health systems: county concentration, concentration vs. price, and the variance split](dashboard/screenshots/markets_systems.png)
*Markets and health systems: county market concentration, its link to price, and how much variation sits between systems.*

![Hospital vs. insurer: variance in negotiated rates split by hospital, insurer and other, for each service](dashboard/screenshots/hospital_vs_insurer.png)
*Hospital or insurer: procedures vary mostly by hospital; imaging and lab tests vary more by insurer.*

## Question

Does paying more at a hospital buy better quality, and how much do prices for the same service vary across hospitals and payers?

1. How much do negotiated prices for the same service vary across hospitals and payers in one market?
2. Is a higher price associated with higher CMS quality ratings, after controlling for hospital type, size and location?
3. Which hospital and market traits explain price, and which hospitals are high quality and low price?
4. How reliable is the data itself, and can an LLM reliably standardize its messy free-text fields?

## Scope

- **Region:** California
- **Services:** 15 services: 10 in the pre-registered quality analysis, plus 3 that may include physician fees and 2 childbirth DRGs (807, 788) added after the real fit, descriptive only.
- **Out of scope:** physician fees billed separately; any one patient's out-of-pocket cost

## Status

Complete: pre-registered analysis (v3) and interactive dashboard.

## Data sources

All sources are public. File names, row counts and SHA-256 hashes are in [data/MANIFEST.md](data/MANIFEST.md).

| Data | Source | Version | Downloaded |
| --- | --- | --- | --- |
| Negotiated prices (California, 13 services) and facilities | [Trilliant Health](https://oria-data.trillianthealth.com/docs) price transparency data lake, filtered in Colab | Data as of 2026-10-27 | 2026-12-16 |
| Star ratings, hospital type and ownership | [CMS Hospital General Information](https://data.cms.gov/provider-data/dataset/xubh-q36u) | Current release | 2026-12-15 |
| Certified beds, county and ZIP | [CMS Provider of Services file, Hospital and Other](https://data.cms.gov/sites/default/files/2026-10/e5a8afbb-a1f4-4d3b-bdb9-3968e194da0e/Hospital_and_other.DATA.Q3_2026.csv) | Q3 2026 | 2026-12-17 |
| Safety-net status (DSH patient percentage) | [CMS FY 2026 IPPS Final Rule Impact File](https://www.cms.gov/medicare/payment/prospective-payment-systems/acute-inpatient-pps/fy-2026-ipps-final-rule-home-page) | August 2025 | 2026-12-17 |
| Health system membership | [AHRQ Compendium of U.S. Health Systems](https://www.ahrq.gov/chsp/data-resources/compendium.html), hospital linkage file | 2023 | 2026-12-17 |
| County median household income | [U.S. Census ACS 5-year](https://api.census.gov/data/2024/acs/acs5), table B19013 | 2020–2024 | 2026-12-17 |
| Rural status | [USDA ERS Rural-Urban Commuting Area codes](https://www.ers.usda.gov/data-products/rural-urban-commuting-area-codes), ZIP file | 2020 | 2026-12-17 |
| Facility license to CMS number crosswalk | [CHHS Licensed and Certified Healthcare Facility Crosswalk](https://data.chhs.ca.gov/dataset/licensed-facility-crosswalk) | Updated 2025-11-07 | 2026-12-16 |
| Facility locations | [CHHS Licensed and Certified Healthcare Facility Listing](https://data.chhs.ca.gov/dataset/healthcare-facility-locations) | Updated 2026-11-30 | 2026-12-16 |

**What is in this repository.** No source file is committed: downloads go to `data/raw/` and `data/processed/`, which are gitignored, and the scripts in `ingest/` rebuild them. The CSV files that are committed are derived, hospital-level summaries, not source data:
- `analysis/results/`: model estimates and hospital-level tables (one row per hospital, service, model term or summary group) computed from the sources above. They contain no individual price records and no patient data.
- `dbt/seeds/`: small hand-made lookup tables (the service list and documented CCN and health-system overrides).

The sources above remain subject to their providers' terms. The MIT license in [LICENSE](LICENSE) covers the code in this repository only.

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
Negotiated facility rates at California hospitals, not what a patient pays. Hospitals are CMS hospitals (CCNs): price lists linked to the same CCN are pooled, and price lists with no usable CMS match are left out. Each hospital's median comes first; the table shows the spread of those medians. Services marked † may include physician fees and are left out of the quality analysis. Services marked ‡ are the 2 childbirth DRGs (807, 788) added after the real fit, descriptive only. Fewer than 30 hospitals is marked thin.

| Service | Code | Comparable rates | Hospitals | 10th pct | Median | 90th pct |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Complete blood count with differential | CPT 85025 | 9,943 | 246 | $8 | $9 | $36 |
| Comprehensive metabolic panel | CPT 80053 | 10,342 | 245 | $10 | $12 | $52 |
| Screening mammogram | CPT 77067 | 14,159 | 213 | $103 | $169 | $446 |
| MRI lower-limb joint (knee), no contrast | CPT 73721 | 13,794 | 216 | $270 | $386 | $1,167 |
| CT abdomen and pelvis, with contrast | CPT 74177 | 8,405 | 246 | $397 | $500 | $1,150 |
| MRI brain, with and without contrast | CPT 70553 | 9,573 | 240 | $397 | $594 | $2,061 |
| Diagnostic colonoscopy | CPT 45378 | 6,046 | 196 | $423 | $1,190 | $4,693 |
| Cataract removal with lens | CPT 66984 | 3,716 | 154 | $1,838 | $2,954 | $8,132 |
| Knee arthroscopy, meniscectomy | CPT 29881 | 4,475 | 179 | $1,762 | $4,188 | $9,597 |
| Major joint replacement or reattachment of lower extremity, without MCC | MS-DRG 470 | 3,497 | 162 | $18,348 | $21,272 | $32,731 |
| New patient office visit, moderate † | CPT 99204 | 5,112 | 122 | $79 | $153 | $384 |
| Vaginal delivery, routine care † | CPT 59400 | 1,503 | 101 | $1,994 | $3,534 | $9,869 |
| Cesarean delivery, routine care † | CPT 59510 | 1,582 | 96 | $1,995 | $3,795 | $10,986 |
| Vaginal delivery without sterilization or D&C, without CC/MCC ‡ | MS-DRG 807 | 3,222 | 150 | $6,498 | $7,557 | $11,575 |
| Cesarean section without sterilization, without CC/MCC ‡ | MS-DRG 788 | 3,317 | 151 | $8,858 | $10,502 | $16,246 |
<!-- price-summary:end -->
