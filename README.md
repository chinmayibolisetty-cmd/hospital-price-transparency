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

Week 1: setup.

## Data sources

| Data | Source | Downloaded |
| --- | --- | --- |
| Negotiated prices | Trilliant Health free DuckDB data lake (filtered in the cloud) | TBD |
| Hospital quality | CMS Hospital General Information | TBD |
| Local context | U.S. Census ACS 5-year | TBD |

## How to run

```bash
python3 -m venv ~/venvs/hpt
source ~/venvs/hpt/bin/activate
pip install -r requirements.txt
```

## Responsible use

Prices shown are negotiated facility rates, not anyone's out-of-pocket cost. This project uses only public, hospital-level data and no patient data.
