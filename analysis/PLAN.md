# Analysis plan

**Status: approved with changes on 2026-12-16. No models have been run.** Counts below come from the dbt build of 2026-12-16 (`stg_prices`, `int_facility_ccn`, `stg_cms_hospitals`). Rates are negotiated facility rates, not what a patient pays.

## 1. Research questions and hypotheses

RQ4 (LLM standardization) has its own plan and is not covered here.

| | Question | Hypothesis | How it is tested |
| --- | --- | --- | --- |
| RQ1 | How much do negotiated prices for the same service vary across hospitals and payers? | Differences between hospitals account for more of the variation in log commercial rates than differences between payers at the same hospital. | Per service: spread of hospital medians (10th, 50th and 90th percentiles; 90th/10th ratio), and the share of variance in log rates that falls between hospitals versus between payers within a hospital (6.4). Descriptive, no p-values. |
| RQ2 | Is a higher price associated with a higher CMS star rating, after controls? | The overall star rating is associated with log commercial price at acute care hospitals after controlling for ownership, beds and county income (β_stars ≠ 0, two-sided). | Mixed-effects model (6.1); Holm-corrected per-service models (6.2) and quantile regression (6.3) as checks. |
| RQ3 | Which hospital and market traits explain price, and which hospitals are high quality and low price? | Ownership, size and market traits (county income, hospital concentration) together explain more of the variation between hospitals in the price index than the star rating does. | Partial R² for each block of predictors of the price index (6.5). Hospitals with high ratings and low prices are listed with their quality, a price-index confidence interval and data coverage, never ranked on price alone. |

## 2. Unit of analysis and sample

**Unit:** one CMS hospital (CCN) × one service. Comparable rates from every price list linked to a CCN are pooled. The 9 "names differ" crosswalk matches are kept.

**Hospitals:**
- **Primary analysis: acute care hospitals only.** *Why:* critical access hospitals are paid differently by Medicare (cost-based), are small and rural, and only 9 of them have both a commercial rate and a star rating, too few to estimate a separate effect.
- **Critical access hospitals** are described separately (prices, ratings and coverage) and added back in a sensitivity check.
- Children's, psychiatric and cancer hospitals are excluded throughout.

**Services:** the 10 quality-model services. CPT 59400, 59510 and 99204 are excluded because they may include physician fees.

| Step | Hospital × service rows | Hospitals (CCNs) |
| --- | ---: | ---: |
| Acute care, 10 services, comparable rates (all payers) | 1,828 | 212 |
| … with at least one comparable commercial rate | 1,750 | 211 |
| … and an overall star rating (**primary model sample**) | 1,704 | 204 |
| … and at least 5 services (**price index sample**, 6.3 and 6.5) | – | 192 |
| Critical access with a commercial rate (described separately) | 147 | 22 |
| … and a star rating (sensitivity check) | 57 | 9 |

These counts are before joining beds, county income and health systems. Hospitals lost in those joins will be reported (section 9).

Commercial services per hospital in the primary sample: 10 services: 57; 9: 69; 8: 30; 7: 22; 6: 12; 5: 2; 4: 4; 3: 5; 2: 3. Sixteen of the 204 hospitals pool more than one price list.

## 3. Price measure

**Primary: the median comparable commercial rate** (`line_of_business = 'Commercial'`) for each hospital and service, on the natural log scale.
- *Why commercial only:* Medicare, Medicare Advantage and Medi-Cal rates are largely set by government formulas, so mixing them in would measure a hospital's payer mix as much as its pricing. Commercial rates are negotiated, which is where price differences between hospitals are expected to show. Of 93,672 comparable rows, 38,895 are commercial.
- *Why the median:* payer rates within a hospital are skewed, and a few high contracts would move a mean.
- *Why the log:* prices are right-skewed and services differ in scale by three orders of magnitude. On the log scale a coefficient is a percentage difference, exp(β) − 1, which is comparable across services.
- **All payers** (every comparable rate) is a sensitivity check.
- **"Commercial" includes Exchange/individual plans** (`line_of_business` in `Commercial`, `Exchange/individual`; decided 2026-12-16). *Why:* Exchange plans are commercial insurers' products with rates negotiated the same way, not set by a government formula. They add 4,433 comparable rates to the 38,895 group commercial rates (43,328 in all).
  - *Check:* a sensitivity check excludes them (section 8).
  - *Reported:* each hospital's exchange share (Exchange/individual rates ÷ all commercial rates, per hospital and overall), so a reader can see where Exchange plans carry weight in a median.
  - *To refresh:* the sample counts and the coverage table in sections 2–4 were computed before this decision, with group commercial only. They are recomputed in the next dbt build.

**Commercial coverage by service (acute care hospitals):**

| Service | Code | Hospitals, all payers | Hospitals with commercial | Commercial rates / all rates |
| --- | --- | ---: | ---: | ---: |
| Complete blood count | CPT 85025 | 210 | 205 | 3,762 / 9,351 |
| Comprehensive metabolic panel | CPT 80053 | 208 | 203 | 3,873 / 9,651 |
| MRI brain | CPT 70553 | 208 | 198 | 4,016 / 8,802 |
| CT abdomen and pelvis | CPT 74177 | 210 | 196 | 3,330 / 7,716 |
| MRI knee | CPT 73721 | 184 | 173 | 5,287 / 12,543 |
| Screening mammogram | CPT 77067 | 184 | 171 | 5,675 / 13,030 |
| Diagnostic colonoscopy | CPT 45378 | 173 | 169 | 2,262 / 5,812 |
| Knee arthroscopy | CPT 29881 | 160 | 156 | 1,943 / 4,291 |
| Hip or knee replacement | MS-DRG 470 | 155 | 147 | 1,344 / 3,430 |
| Cataract removal | CPT 66984 | 136 | 132 | 1,610 / 3,580 |

The final report shows this table again, including the critical access hospitals.

**Hospital price index** (one value per hospital, for 6.3, 6.5 and the high-quality, low-price list):
1. Within each service, standardize log hospital medians: z = (log median − service mean) / service SD, across hospitals in the sample. *Why:* services differ both in price level and in spread, and without standardization the services with the widest spread would dominate the index.
2. Index = mean of a hospital's z-scores across the services it has.
3. A hospital needs **at least 5 of the 10 services** to get an index. *Why:* with fewer services the index rests on a handful of codes. This removes 12 of the 204 hospitals.
4. **95% confidence interval for each hospital's index** from a bootstrap with 2,000 replicates. Each replicate resamples the commercial rates within every hospital and service, recomputes the medians, re-standardizes within service and recomputes the index. The 2.5th and 97.5th percentiles form the interval.
   - *Why:* a hospital's index rests on a limited number of payer rates, and the interval shows how much it could move.
   - *Limit:* a hospital-service with a single commercial rate contributes no resampling variation, so the number of rates is shown beside each interval.

The index compares different service baskets for different hospitals. The number of services is reported with every index value, and one sensitivity check uses only hospitals with 8 or more services.

## 4. Quality measure

The CMS overall hospital star rating (1–5) comes from Hospital General Information (downloaded 2026-12-15).

**Coverage, reported with every quality result:**

| | Hospitals |
| --- | ---: |
| California CMS hospitals with a rating (all types) | 279 of 378 (74%) |
| Acute care hospitals with a commercial rate and a rating | 204 of 211 (97%) |
| Rating 1 / 2 / 3 / 4 / 5 (primary sample) | 24 / 44 / 54 / 65 / 17 |
| Critical access hospitals with a commercial rate and a rating | 9 of 22 |

**Coding:** stars enter as a number from 1 to 5. *Why:* one coefficient, read as the percentage price difference per star, which is the quantity RQ2 asks about. A sensitivity check uses stars as categories, with 3 stars as the reference, to test whether the relationship is non-linear.

## 5. Covariates and groupings

| Variable | Source | Coding | Why |
| --- | --- | --- | --- |
| Ownership | CMS General Information | Nonprofit (private, church, other); for-profit (proprietary, physician); government (district, local, state, federal) | Several CMS categories have only 1 hospital |
| Beds | **CMS Provider of Services (POS) file, Q3 2026, certified beds**, by CCN (main count). IPPS FY 2026 impact file beds as a cross-check. | log(beds) | Size effects are proportional, and a few large hospitals would otherwise have high leverage. POS covers every hospital, including critical access, so one source serves both size and county HHI. |
| County income | ACS 5-year **2020–2024** (2021–2025 was not on the Census API on 2026-12-17), county median household income, joined on county FIPS | log(income) | Proxy for local commercial demand and costs |
| County concentration (HHI) | POS beds and AHRQ systems for all California acute care and critical access hospitals, linked or not | HHI = Σ (system share of county beds)² × 10,000. Hospitals in the same system are combined before squaring. | Market power is the standard explanation for commercial price differences. Systems, not single hospitals, negotiate contracts. All hospitals in a county count, not just those with prices. Bed shares are used because POS has beds for every hospital, while patient volumes are not public at this level. |
| Health system | AHRQ Compendium of U.S. Health Systems, 2023 hospital linkage file, by CCN. **System assignments are as of 2023.** | System ID; a hospital not in a system is its own cluster | Hospitals in a system often share contracts and prices, so their prices are not independent |
| Safety-net | IPPS FY 2026 impact file (DSH patient percentage), top quartile | Subgroup comparison (50 hospitals in the primary sample). **DSH comes from IPPS, so it covers acute care hospitals only**; critical access and other non-IPPS hospitals have no value and are not classified. | CLAUDE.md requires reporting these hospitals separately |
| Rural | USDA 2020 RUCA codes by ZIP; rural = primary RUCA 4–10 | **Reported descriptively only, not a model term** (14 hospitals in the primary sample) | Same rule; RUCA is used instead of critical access status as a rural proxy |

**HHI choices (decided 2026-12-16):**
- **System level, not hospital level.** Beds are summed within an AHRQ system in each county before squaring. *Why:* systems negotiate commercial contracts for all their hospitals. A hospital-level HHI would make a county with three hospitals from one system look competitive.
- **Every hospital counts, including those without price data.** All California acute care and critical access hospitals in POS go into the county shares, whether or not they are linked to a price file. *Why:* market power depends on every competitor in the county. Leaving out the 65 unlinked hospitals (23 of them Sutter) would overstate concentration wherever they operate.

**Bed count cross-check (dbt `int_hospital_beds`, 2026-12-17):** of 273 acute care hospitals with both counts, 106 (39%) differ by more than 20% of the POS count: IPPS is lower for 76 and higher for 30, and 26 differ by more than 50%. The median IPPS/POS ratio is 0.94, and the correlation of the log counts is 0.91, so the two sources rank hospitals by size much the same way. *Why:* POS counts certified beds, while IPPS counts average available beds from cost reports (bed days available ÷ days in the period), leaving out units not paid under IPPS, so IPPS running lower is expected. Where IPPS is higher, the CCN may cover several campuses. See `docs/data_quality.md`. *Use:* POS stays the main count. A sensitivity check refits 6.1 with log(IPPS beds) for acute care hospitals, and the hospitals that differ are listed in `docs/data_quality.md`. Four acute care CCNs are no longer active in POS: three UCI Health hospitals and Stanislaus Surgical Hospital. They keep their POS beds and are flagged. POS has no active record with a new CCN at the UCI addresses (searched 2026-12-17).

**Safety-net scope:** DSH comes from the IPPS impact file, so only IPPS (acute care) hospitals get a safety-net flag, with the top quartile computed among California acute care hospitals. Critical access hospitals are reported separately anyway (section 2) and are not called safety-net or not.

**Subgroups (decided 2026-12-17):**
- **Safety-net: subgroup comparison.** 50 of the 204 primary-sample hospitals.
  - A table compares safety-net and other hospitals on price index (with CIs), stars, ownership, beds and data coverage.
  - β_stars is reported for each group from a stars × safety-net interaction added to 6.1.
  - *Why:* 50 hospitals are enough to estimate a separate slope with a usable CI, and CLAUDE.md requires reporting these hospitals separately.
- **Rural: descriptive only.** 14 of the 204 primary-sample hospitals.
  - They are listed with stars, price index (with CI), number of services and rates, and system.
  - The flag is not a model term and is not interacted with stars.
  - *Why:* 14 hospitals, several of which may share a system, are too few for a stable coefficient. A rural term would mostly reflect a handful of hospitals, and its CI would be too wide to interpret.

County HHI uses counties as markets. *Limit:* counties are a rough market definition, large in Southern California and small in the Bay Area. HHI is reported but not tuned to any alternative market definition.

## 6. Models

### 6.1 Primary: linear mixed-effects model (RQ2)

Sample: acute care hospitals, commercial rates, 10 services (1,704 rows from 204 hospitals before covariate joins).

```
log(commercial_price_hs) = β0 + β1·stars_h + β2·ownership_h + β3·log(beds_h)
                           + β4·log(county_income_h)
                           + w_system(h) + u_h + v_s + ε_hs

w_system ~ N(0, σ²_system)      random intercept for health system (an independent hospital is its own system)
u_h      ~ N(0, σ²_hospital)    random intercept for hospital, nested in system
v_s      ~ N(0, σ²_service)     random intercept for service, crossed with hospital
```

- *Why mixed effects:* each hospital contributes up to 10 rows, and hospitals in the same system often share contracts. Rows within a hospital, and hospitals within a system, are correlated. Treating them as independent would understate standard errors on hospital-level predictors such as stars. The system and hospital intercepts model that correlation. The service intercept absorbs the large differences in price level between services.
- *Software:* statsmodels `MixedLM`. Crossed and nested effects are fit as variance components within one group, which is feasible for about 1,700 rows.
- *Fitting:* REML for the reported estimates; ML only when comparing models with different fixed effects.
- *Effect size:* % price difference per star = exp(β1) − 1, with a 95% CI. Also reported: each variance component and the share of variance at system, hospital and service level, plus marginal and conditional R².
- *Diagnostics:* residual Q-Q and residual-vs-fitted plots, Q-Q plots of the system and hospital random effects, and refits that leave out the most influential systems, so Kaiser as a whole can be checked.

**Check with cluster-robust standard errors:** OLS of the same outcome with service fixed effects and the same covariates, with standard errors clustered by health system. *Why:* this makes no assumption about the shape of the system and hospital effects. If its CI for β_stars is close to the mixed model's, the result does not depend on that structure.

### 6.2 Per-service models (consistency across services)

For each of the 10 services, an OLS regression with one row per acute care hospital: `log(commercial median) ~ stars + ownership + log(beds) + log(county_income)`. Standard errors are clustered by health system.
- *Why:* the pooled model gives one average slope. These models show whether the slope is consistent across services or driven by a few of them.
- *Why cluster by system:* hospitals in a system share contracts, so they are not independent within a service either.
- The 10 p-values for β_stars are Holm-corrected (section 7).

### 6.3 Quantile regression (robustness check)

One row per hospital: `price_index ~ stars + ownership + log(beds) + log(county_income)` at τ = 0.25, 0.50 and 0.75. Standard errors come from a bootstrap that resamples health systems (2,000 replicates).
- *Why:* it is robust to outliers and to non-normal errors, and it shows whether the star relationship differs between low-price and high-price hospitals. If the median regression slope agrees in sign and rough size with 6.1, the main result does not depend on the normality assumption.
- *Why resample systems:* it keeps hospitals in the same system together, matching the clustering in 6.1.

### 6.4 Variance decomposition (RQ1)

This descriptive model is the one exception to the hospital × service unit: it uses one row per commercial comparable rate. Per service, a random-intercept model of log rate with crossed hospital and payer (`payer_parent`) intercepts reports the share of variance between hospitals, between payers, and residual.

### 6.5 Hospital traits and the high-quality, low-price list (RQ3)

- `price_index ~ stars + ownership + log(beds) + log(county_income) + county_HHI`, fit by OLS with standard errors clustered by system. Partial R² is reported for each block:

  | Block | Variables |
  | --- | --- |
  | Quality | stars |
  | Ownership | ownership group |
  | Size | log beds |
  | Market | log county income, county HHI |

- **High quality, low price:** 4–5 stars **and** a price index below the sample median. Each hospital is listed with its stars, price index **with its bootstrap 95% CI**, number of services, number of commercial rates and payers, health system, and safety-net and rural flags.
  - A hospital whose CI crosses the median is marked "uncertain".
  - The list is sorted by name or region, not by price.

## 7. Significance and reporting

- α = 0.05, two-sided.
- **Primary test:** β_stars in the mixed model (6.1). It is a single pre-specified test, so it is not corrected.
- **Per-service tests (6.2):** Holm correction across the 10 services to control the family-wise error rate. *Why Holm:* it controls the same error rate as Bonferroni but is uniformly more powerful, and it makes no assumption about dependence between tests.
- Effect sizes with 95% CIs are the main result, and p-values are secondary. Coefficients for the controls are reported with CIs but are not presented as findings.
- **Smallest effect of interest: ±5% price difference per star.** A non-significant result whose CI lies entirely within ±5% is reported as "no meaningful association", not just "not significant". A CI that extends beyond ±5% is reported as inconclusive.

## 8. Sensitivity checks

Each check reruns 6.1 and reports β_stars with its CI and the sample size next to the main result.

| Check | Change from the main analysis | Why |
| --- | --- | --- |
| All payers | Median of all comparable rates instead of commercial only | Shows whether the commercial restriction drives the result |
| Exchange plans excluded | Commercial = group `Commercial` only, without `Exchange/individual` | Exchange rates may differ in level from group plans, and hospitals differ in how many they list |
| Critical access added | Add critical access hospitals with a type indicator | Primary model is acute care only |
| Stale files included | Add back the rates excluded by `is_stale_file` (410 rows, 3 price lists) | Shows the 12-month staleness rule does not drive the result |
| Unknown billing class excluded | Drop rows with `billing_class_unknown` (180,225 rows, 180 price lists) | Some of these may be physician fees. This could remove many hospitals, so sample loss is reported. |
| Single price lists only | Drop the 16 CCNs in the primary sample that pool more than one price list | Pooling could mix campuses with different prices |
| Stars as categories | 5 levels, 3 stars as reference | Tests whether the relationship is non-linear |
| Service fixed effects | Replace the service random intercept | Only 10 service levels |
| IPPS bed count | log(IPPS beds) instead of log(POS certified beds), acute care only | POS and IPPS bed counts differ by more than 20% for 106 of 273 hospitals |
| Cluster-robust SEs | OLS with SEs clustered by system (6.1) | No assumption about the shape of the random effects |
| Index with 8+ services | Restrict 6.3 and 6.5 | Basket composition |

*Implementation:* `hospital_service_prices` is built on `is_comparable_dollar` for all payers. The commercial primary measure and the flag-based checks need hospital medians rebuilt from `stg_prices` with options for payer group and flags. The plan is one dbt model or Python function with these options, plus a pytest for each option.

## 9. Missing data

- **No star rating (7 of 211 acute care hospitals with commercial rates; 13 of 22 critical access):** complete-case analysis without imputation. CMS withholds ratings when a hospital reports too few measures, so missingness is not random, and an imputed rating would be an invented quality score for the predictor of interest. Rated and unrated hospitals are compared on ownership and price index.
- **Services a hospital does not list, or lists with no commercial rate:** the mixed model handles an unbalanced panel directly. The index uses the services available, with a minimum of 5 (section 3).
- **No commercial rate at all:** 1 acute care hospital with comparable rates has none. It is in the all-payer sensitivity check only.
- **Beds, income or system missing after joining:** complete case for beds and income, with the number dropped reported. The approach is revisited if more than 5% of hospitals are lost. A CCN not in the AHRQ file is treated as an independent hospital, and the count is reported, because the Compendium predates the price files.
- **Price data coverage:** 65 California acute care and critical access hospitals are not in Trilliant's data, including 23 Sutter Health hospitals. Results describe linked hospitals, not all California hospitals. Linked and unlinked hospitals are compared on stars, type and ownership. Unlinked hospitals still count in county HHI.

## 10. Limits

- **Association, not causation.** Both price and star rating reflect size, system, case mix, payer mix and market power. No result is worded as "quality causes price" or the reverse.
- **Not patient cost.** These are negotiated facility rates, not anyone's out-of-pocket cost.
- **No volume weights.** A hospital's median treats a rarely used plan the same as its largest contract, because the files have no claims volume.
- **Stars are hospital-wide.** They do not measure the quality of a specific service such as a knee MRI.
- **System membership is as of 2023.** The AHRQ Compendium (2023 hospital linkage file) predates the 2024–2026 price files, so mergers, acquisitions and exits since 2023 are not reflected. This affects the system random intercept, the system-clustered standard errors and county HHI.
- **County HHI is approximate.** Counties are a rough market definition, and beds stand in for volume.
- **Gaps in coverage.** Missing Sutter hospitals mean Northern California nonprofits are under-represented, and critical access results are descriptive only.
- **One state and one snapshot:** price files are dated mid-2024 to 2026 and the CMS file 2026-12-15. County income is an area measure, not the income of a hospital's patients.

## 11. Status before any model runs

1. **Package:** statsmodels, approved 2026-12-16.
2. **Downloads, approved 2026-12-16 and run 2026-12-17** (each recorded in `data/MANIFEST.md`):

   | Data | Source | Status |
   | --- | --- | --- |
   | Beds | CMS Provider of Services file, Q3 2026 | Streamed and filtered to 972 California hospital records; 377 of 378 California CMS hospitals found |
   | County income | ACS 5-year 2020–2024 | 58 counties, none missing |
   | Safety-net | IPPS FY 2026 impact file | 3,103 hospitals, 278 in California |
   | Rural | USDA 2020 RUCA codes by ZIP | 41,146 ZIP codes |
   | Health systems | AHRQ Compendium 2023 hospital linkage file | Downloaded by hand (the AHRQ site blocks scripts); system assignments as of 2023. Waiting for the file. |

3. **Sample after the joins (dbt, 2026-12-17), acute care, 10 services:**

   | Step | Hospital × service rows | Hospitals |
   | --- | ---: | ---: |
   | Commercial rate (Exchange included) | 1,753 | 211 |
   | … and a star rating | 1,707 | 204 |
   | … and POS certified beds | 1,707 | 204 |
   | … and county income | 1,707 | 204 |

   - **No hospitals lost:** none of the 204 is missing beds, county income, DSH or RUCA.
   - **Subgroups:** 50 are safety-net and 14 are rural.
   - **Exchange plans:** they add 3 hospital-service rows that have only Exchange rates. Without them the sample is 1,704 rows. Exchange plans are 10.5% of commercial rates overall (median per hospital 3%, 90th percentile 27%, highest 71%).
   - **Price index:** 192 hospitals have 5 or more services.
   - **Recompute:** the counts in sections 2–4 predate the Exchange decision and are recomputed for the final report.
   - **Health systems:** the AHRQ join is not built yet. System coverage will be reviewed before any model is fit.
4. **Next:** AHRQ staging and the system join, county HHI, then system coverage (hospitals in a system, number of systems, largest systems) is reviewed before any model is fit.
