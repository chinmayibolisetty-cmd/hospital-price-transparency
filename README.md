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

## Responsible use

Prices shown are negotiated facility rates, not anyone's out-of-pocket cost. This project uses only public, hospital-level data and no patient data.
