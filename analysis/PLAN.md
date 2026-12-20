# Analysis plan

> **Status note (added 2026-12-20):** The real models were fit on 2026-12-17 (Pacific; 2026-12-18 05:35 UTC per run_info.json) under `preregistration-v3`; results are in [RESULTS.md](RESULTS.md). The plan text below is unchanged from the tagged version.

**Status: approved as final on 2026-12-17 (`preregistration-v1`), amended on 2026-12-17 (`preregistration-v2`, section 13; `preregistration-v3`, section 14). No models have been fit on the real star ratings.** Any later change is a new decision log entry and a new tag. Counts come from the dbt build of 2026-12-17 (`int_hospital_service_commercial`, `int_hospital_covariates`). Commercial includes Exchange/individual plans. Section 12 lists every pre-specified model and check. Rates are negotiated facility rates, not what a patient pays.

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
| Acute care, 10 services, comparable rates (all payers) | 1,800 | 208 |
| … with at least one comparable commercial rate (Exchange included) | 1,730 | 207 |
| … and an overall star rating (**primary model sample**) | 1,684 | 200 |
| … and at least 5 services (**price index sample**, 6.3 and 6.5) | – | 189 |
| Critical access with a commercial rate (described separately) | 150 | 23 |
| … and a star rating (sensitivity check) | 57 | 9 |

Joining beds, county income, DSH, RUCA and health system loses no hospital (section 11).

Commercial services per hospital in the primary sample: 10 services: 59; 9: 67; 8: 29; 7: 22; 6: 11; 5: 1; 4: 4; 3: 4; 2: 3. Sixteen of the 200 hospitals pool more than one price list.

## 3. Price measure

**Primary: the median comparable commercial rate** (`line_of_business` in `Commercial`, `Exchange/individual`) for each hospital and service, on the natural log scale.
- *Why commercial only:* Medicare, Medicare Advantage and Medi-Cal rates are largely set by government formulas, so mixing them in would measure a hospital's payer mix as much as its pricing. Commercial rates are negotiated, which is where price differences between hospitals are expected to show. Of 93,509 comparable rows, 43,234 are commercial (38,811 group plus 4,423 Exchange).
- *Why the median:* payer rates within a hospital are skewed, and a few high contracts would move a mean.
- *Why the log:* prices are right-skewed and services differ in scale by three orders of magnitude. On the log scale a coefficient is a percentage difference, exp(β) − 1, which is comparable across services.
- **All payers** (every comparable rate) is a sensitivity check.
- **Comparable rates exclude rates under 1/50 of the median** for the same service and setting (`is_under_50th_median`; amendment v2, section 13). This mirrors the existing rule that excludes rates over 50 times the median. S13 keeps these rates.
- **Comparable rates exclude price lists whose dollar field shows systematic non-dollar values** (`is_nondollar_price_list`; amendment v3, section 14). A price list is flagged when **the same value under $2 appears as a fee-schedule or case-rate amount on at least 3 different services that have a gross charge over $100**. *Why these thresholds:* a real negotiated rate under $2 for a service the hospital itself charges more than $100 for is implausible, and one such value could be a typo, but the same sub-$2 value repeated across several unrelated services is a pattern (a multiplier or percentage stored in the dollar field), not a price. Every rate on a flagged list is excluded, because a list that stores non-dollar values in its dollar field cannot be trusted for its other values either. The rule catches exactly 4 price lists, all Sharp HealthCare, and the same 4 at any threshold from 2 to 5 services. S14 keeps these lists.
- **"Commercial" includes Exchange/individual plans** (`line_of_business` in `Commercial`, `Exchange/individual`; decided 2026-12-16). *Why:* Exchange plans are commercial insurers' products with rates negotiated the same way, not set by a government formula. They add 4,423 comparable rates to the 38,811 group commercial rates (43,234 in all, counted after amendment v3).
  - *Check:* a sensitivity check excludes them (section 8).
  - *Reported:* each hospital's exchange share (Exchange/individual rates ÷ all commercial rates, per hospital and overall), so a reader can see where Exchange plans carry weight in a median.
  - *Measured:* Exchange plans are 10.5% of commercial rates in the primary sample. The median hospital share is 3%, 86 hospitals list none, the 90th percentile is 27% and the highest is 71%. Exchange plans add 2 hospital-service rows that have only Exchange rates.

**Commercial coverage by service (acute care hospitals):**

| Service | Code | Hospitals, all payers | Hospitals with commercial | Commercial rates / all rates |
| --- | --- | ---: | ---: | ---: |
| Complete blood count | CPT 85025 | 206 | 201 | 4,178 / 9,339 |
| Comprehensive metabolic panel | CPT 80053 | 205 | 200 | 4,306 / 9,641 |
| MRI brain | CPT 70553 | 204 | 194 | 4,450 / 8,788 |
| CT abdomen and pelvis | CPT 74177 | 206 | 195 | 3,703 / 7,705 |
| MRI knee | CPT 73721 | 180 | 170 | 5,873 / 12,523 |
| Screening mammogram | CPT 77067 | 180 | 169 | 6,333 / 13,019 |
| Diagnostic colonoscopy | CPT 45378 | 169 | 165 | 2,560 / 5,773 |
| Knee arthroscopy | CPT 29881 | 160 | 156 | 2,159 / 4,291 |
| Hip or knee replacement | MS-DRG 470 | 154 | 148 | 1,489 / 3,429 |
| Cataract removal | CPT 66984 | 136 | 132 | 1,782 / 3,562 |

The final report shows this table again, including the critical access hospitals.

**Hospital price index** (one value per hospital, for 6.3, 6.5 and the high-quality, low-price list):
1. Within each service, standardize log hospital medians: z = (log median − service mean) / service SD, across hospitals in the sample. *Why:* services differ both in price level and in spread, and without standardization the services with the widest spread would dominate the index.
2. Index = mean of a hospital's z-scores across the services it has.
3. A hospital needs **at least 5 of the 10 services** to get an index. *Why:* with fewer services the index rests on a handful of codes. This removes 11 of the 200 hospitals.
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
| Acute care hospitals with a commercial rate and a rating | 200 of 207 (97%) |
| Rating 1 / 2 / 3 / 4 / 5 (primary sample) | 24 / 44 / 54 / 61 / 17 |
| Critical access hospitals with a commercial rate and a rating | 9 of 23 |

**Coding:** stars enter as a number from 1 to 5. *Why:* one coefficient, read as the percentage price difference per star, which is the quantity RQ2 asks about. A sensitivity check uses stars as categories, with 3 stars as the reference, to test whether the relationship is non-linear.

## 5. Covariates and groupings

| Variable | Source | Coding | Why |
| --- | --- | --- | --- |
| Ownership | CMS General Information | Nonprofit (private, church, other); for-profit (proprietary, physician); government (district, local, state, federal) | Several CMS categories have only 1 hospital |
| Beds | **CMS Provider of Services (POS) file, Q3 2026, certified beds**, by CCN (main count). IPPS FY 2026 impact file beds as a cross-check. | log(beds) | Size effects are proportional, and a few large hospitals would otherwise have high leverage. POS covers every hospital, including critical access, so one source serves both size and county HHI. |
| County income | ACS 5-year **2020–2024** (2021–2025 was not on the Census API on 2026-12-17), county median household income, joined on county FIPS | log(income) | Proxy for local commercial demand and costs |
| County concentration (HHI) | POS beds and system clusters (below) for all California acute care and critical access hospitals, linked or not | HHI = Σ (cluster share of county beds)² × 10,000. Hospitals in the same cluster are combined before squaring. | Market power is the standard explanation for commercial price differences. Systems, not single hospitals, negotiate contracts. All hospitals in a county count, not just those with prices. Bed shares are used because POS has beds for every hospital, while patient volumes are not public at this level. |
| Health system (cluster) | AHRQ Compendium of U.S. Health Systems, 2023 hospital linkage file, by CCN. **System assignments are as of 2023.** | `system_cluster_id`, in order: (1) AHRQ system ID or a hand-checked override; (2) a multi-hospital corporate parent when there is no system ID (deviation below); (3) otherwise the hospital is its own cluster | Hospitals in a system often share contracts and prices, so their prices are not independent |
| Safety-net | IPPS FY 2026 impact file (DSH patient percentage), top quartile | Subgroup comparison (50 hospitals in the primary sample). **DSH comes from IPPS, so it covers acute care hospitals only**; critical access and other non-IPPS hospitals have no value and are not classified. | CLAUDE.md requires reporting these hospitals separately |
| Rural | USDA 2020 RUCA codes by ZIP; rural = primary RUCA 4–10 | **Reported descriptively only, not a model term** (14 hospitals in the primary sample) | Same rule; RUCA is used instead of critical access status as a rural proxy |

**HHI choices (decided 2026-12-16):**
- **System level, not hospital level.** Beds are summed within a system cluster in each county before squaring. *Why:* systems negotiate commercial contracts for all their hospitals. A hospital-level HHI would make a county with three hospitals from one system look competitive.
- **Every hospital counts, including those without price data.** All California acute care and critical access hospitals in POS go into the county shares, whether or not they are linked to a price file. This includes the 4 Sharp hospitals whose price lists amendment v3 excludes (section 14): HHI uses beds, not prices, so they stay in San Diego County's HHI. *Why:* market power depends on every competitor in the county. Leaving out the 65 unlinked hospitals (23 of them Sutter) would overstate concentration wherever they operate.

**Bed count cross-check (dbt `int_hospital_beds`, 2026-12-17):** of 273 acute care hospitals with both counts, 106 (39%) differ by more than 20% of the POS count: IPPS is lower for 76 and higher for 30, and 26 differ by more than 50%. The median IPPS/POS ratio is 0.94, and the correlation of the log counts is 0.91, so the two sources rank hospitals by size much the same way. *Why:* POS counts certified beds, while IPPS counts average available beds from cost reports (bed days available ÷ days in the period), leaving out units not paid under IPPS, so IPPS running lower is expected. Where IPPS is higher, the CCN may cover several campuses. See `docs/data_quality.md`. *Use:* POS stays the main count. A sensitivity check refits 6.1 with log(IPPS beds) for acute care hospitals, and the hospitals that differ are listed in `docs/data_quality.md`. Four acute care CCNs are no longer active in POS: three UCI Health hospitals and Stanislaus Surgical Hospital. They keep their POS beds and are flagged. POS has no active record with a new CCN at the UCI addresses (searched 2026-12-17).

**Safety-net scope:** DSH comes from the IPPS impact file, so only IPPS (acute care) hospitals get a safety-net flag, with the top quartile computed among California acute care hospitals. Critical access hospitals are reported separately anyway (section 2) and are not called safety-net or not.

**Subgroups (decided 2026-12-17):**
- **Safety-net: subgroup comparison.** 50 of the 200 primary-sample hospitals.
  - A table compares safety-net and other hospitals on price index (with CIs), stars, ownership, beds and data coverage.
  - β_stars for each group comes from a **separate, pre-specified secondary model (6.6)**. The primary model (6.1) has no interaction, so its β_stars stays the overall association.
  - *Why:* 50 hospitals are enough to estimate a separate slope with a usable CI, and CLAUDE.md requires reporting these hospitals separately.
- **Rural: descriptive only.** 14 of the 200 primary-sample hospitals.
  - They are listed with stars, price index (with CI), number of services and rates, and system.
  - The flag is not a model term and is not interacted with stars.
  - *Why:* 14 hospitals, several of which may share a system, are too few for a stable coefficient. A rural term would mostly reflect a handful of hospitals, and its CI would be too wide to interpret.

**System clusters (decided 2026-12-17):**
- **Override:** Kaiser Foundation Hospital – San Marcos (050855) is not in the AHRQ 2023 file. It is assigned to Kaiser Permanente (HSI00000536) in the seed `system_overrides.csv`, which records the reason. All 30 other California CCNs named Kaiser Foundation Hospital are in that system.
- **Deviation from the AHRQ definition: corporate parents.** If a hospital has no AHRQ system ID but its corporate parent owns 2 or more California acute care or critical access hospitals without one, the parent is its cluster and HHI unit. *Why:* these chains negotiate as a group, so treating each hospital as independent would understate both the correlation of their prices and county concentration. AHRQ's "N/A" placeholder is not a parent. Counting only the hospital types analyzed keeps out VA, military, psychiatric and rehab chains. A dbt test fails if any parent other than these two is selected.

  | Corporate parent | CCN | Hospital | In primary sample |
  | --- | --- | --- | --- |
  | AHMC Healthcare | 050102 | Parkview Community Hospital Medical Center | yes |
  | AHMC Healthcare | 050132 | San Gabriel Valley Medical Center | yes |
  | AHMC Healthcare | 050226 | AHMC Anaheim Regional Medical Center | yes |
  | AHMC Healthcare | 050281 | Alhambra Hospital Medical Center | yes |
  | AHMC Healthcare | 050736 | Monterey Park Hospital | yes |
  | AHMC Healthcare | 050737 | Garfield Medical Center | yes |
  | AHMC Healthcare | 050738 | Greater El Monte Community Hospital | yes |
  | KPC Healthcare | 050390 | Hemet Global Medical Center | no (HHI only) |
  | KPC Healthcare | 050517 | Victor Valley Global Medical Center | yes |
  | KPC Healthcare | 050744 | Anaheim Global Medical Center | yes |
  | KPC Healthcare | 050745 | Chapman Global Medical Center | yes |
  | KPC Healthcare | 050746 | Orange County Global Medical Center | yes |
  | KPC Healthcare | 050747 | Coastal Communities Hospital | yes |

County HHI uses counties as markets. *Limit:* counties are a rough market definition, large in Southern California and small in the Bay Area. HHI is reported but not tuned to any alternative market definition.

## 6. Models

### 6.1 Primary: linear mixed-effects model (RQ2)

Sample: acute care hospitals, commercial rates (Exchange included), 10 services: 1,684 rows from 200 hospitals in 61 system clusters. No hospital is lost in the covariate joins.

```
log(commercial_price_hs) = β0 + β1·stars_h + β2·ownership_h + β3·log(beds_h)
                           + β4·log(county_income_h)
                           + w_system(h) + u_h + v_s + ε_hs

w_system ~ N(0, σ²_system)      random intercept for system cluster (section 5)
u_h      ~ N(0, σ²_hospital)    random intercept for hospital, nested in system
v_s      ~ N(0, σ²_service)     random intercept for service, crossed with hospital
```

- *Why mixed effects:* each hospital contributes up to 10 rows, and hospitals in the same system often share contracts. Rows within a hospital, and hospitals within a system, are correlated. Treating them as independent would understate standard errors on hospital-level predictors such as stars. The system and hospital intercepts model that correlation. The service intercept absorbs the large differences in price level between services.
- *Software:* statsmodels `MixedLM`. Crossed and nested effects are fit as variance components within one group, which is feasible for about 1,700 rows.
- *Fitting:* REML for the reported estimates; ML only when comparing models with different fixed effects.
- *Effect size:* % price difference per star = exp(β1) − 1, with a 95% CI. Also reported: each variance component and the share of variance at system, hospital and service level, plus marginal and conditional R².
- *Diagnostics:* residual Q-Q and residual-vs-fitted plots, Q-Q plots of the system and hospital random effects, and refits that leave out each of the 5 largest system clusters in turn. Kaiser also has its own named sensitivity check (section 8).

**Check with cluster-robust standard errors:** OLS of the same outcome with service fixed effects and the same covariates, with standard errors clustered by system cluster. *Why:* this makes no assumption about the shape of the system and hospital effects. If its CI for β_stars is close to the mixed model's, the result does not depend on that structure.

### 6.2 Per-service models (consistency across services)

For each of the 10 services, an OLS regression with one row per acute care hospital: `log(commercial median) ~ stars + ownership + log(beds) + log(county_income)`. Standard errors are clustered by system cluster.
- *Why:* the pooled model gives one average slope. These models show whether the slope is consistent across services or driven by a few of them.
- *Why cluster by system:* hospitals in a system share contracts, so they are not independent within a service either.
- The 10 p-values for β_stars are Holm-corrected (section 7).

### 6.3 Quantile regression (robustness check)

One row per hospital: `price_index ~ stars + ownership + log(beds) + log(county_income)` at τ = 0.25, 0.50 and 0.75. Standard errors come from a bootstrap that resamples system clusters (2,000 replicates).
- *Why:* it is robust to outliers and to non-normal errors, and it shows whether the star relationship differs between low-price and high-price hospitals. If the median regression slope agrees in sign and rough size with 6.1, the main result does not depend on the normality assumption.
- *Why resample systems:* it keeps hospitals in the same system together, matching the clustering in 6.1.

### 6.4 Variance decomposition (RQ1)

This descriptive model is the one exception to the hospital × service unit: it uses one row per commercial comparable rate. Per service, a random-intercept model of log rate with crossed hospital and payer (`payer_parent`) intercepts reports the share of variance between hospitals, between payers, and residual.

### 6.5 Hospital traits and the high-quality, low-price list (RQ3)

- `price_index ~ stars + ownership + log(beds) + log(county_income) + county_HHI`, fit by OLS on the 189 hospitals in the price index sample, with standard errors clustered by system cluster. Partial R² is reported for each block:

  | Block | Variables |
  | --- | --- |
  | Quality | stars |
  | Ownership | ownership group |
  | Size | log beds |
  | Market | log county income, county HHI |

- **High quality, low price:** 4–5 stars **and** a price index below the sample median. Each hospital is listed with its stars, price index **with its bootstrap 95% CI**, number of services, number of commercial rates and payers, health system, and safety-net and rural flags.
  - A hospital whose CI crosses the median is marked "uncertain".
  - The list is sorted by name or region, not by price.

### 6.6 Secondary: safety-net interaction (pre-specified)

Same outcome, sample, covariates and random effects as 6.1, plus `safety_net_h` and `stars_h × safety_net_h` (decided 2026-12-17).
- *Why separate from 6.1:* with the interaction in the model, the stars coefficient would become the slope for non-safety-net hospitals only. Keeping 6.1 without it preserves β_stars as the overall association, which is the question RQ2 asks.
- *Reported:*
  - β_stars for safety-net and for other hospitals, each as exp(β) − 1 with a 95% CI. The safety-net slope is β_stars + β_interaction, with its CI from the coefficient covariance matrix.
  - The interaction coefficient with its CI.
  - The descriptive safety-net table (section 5).
- *Reading:* a secondary analysis, so its p-value is not part of the primary test. 50 safety-net hospitals give limited power to detect a difference in slopes, so a non-significant interaction is not read as "the same slope" unless its CI lies within ±5% per star.

## 7. Significance and reporting

- α = 0.05, two-sided.
- **Primary test:** β_stars in the mixed model (6.1). It is a single pre-specified test, so it is not corrected.
- **Secondary model (6.6):** the safety-net interaction is pre-specified but secondary. It is reported with its CI and uncorrected p-value, labeled as secondary.
- **Per-service tests (6.2):** Holm correction across the 10 services to control the family-wise error rate. *Why Holm:* it controls the same error rate as Bonferroni but is uniformly more powerful, and it makes no assumption about dependence between tests.
- Effect sizes with 95% CIs are the main result, and p-values are secondary. Coefficients for the controls are reported with CIs but are not presented as findings.
- **Smallest effect of interest: ±5% price difference per star.** A non-significant result whose CI lies entirely within ±5% is reported as "no meaningful association", not just "not significant". A CI that extends beyond ±5% is reported as inconclusive.

## 8. Sensitivity checks

Each check reruns 6.1 unless noted and reports β_stars with its CI and the sample size in one table next to the main result.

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
| **Kaiser excluded** | Drop all 32 Kaiser Permanente hospitals (168 hospitals, 1,396 rows remain) | Kaiser is 16% of the sample and also an insurer, so its commercial rates may differ in kind from other systems'. Kaiser stays in the primary model; this check is reported next to it (decided 2026-12-17). |
| Cluster-robust SEs | OLS with SEs clustered by system (6.1) | No assumption about the shape of the random effects |
| Index with 8+ services | Restrict 6.3 and 6.5 | Basket composition |
| **Low rates kept (S13)** | Keep rates under 1/50 of the service median (the amendment v2 rule switched off) | Shows the new lower bound does not drive the result (amendment v2, section 13) |
| **Non-dollar price lists kept (S14)** | Keep the 4 price lists caught by the non-dollar rule (amendment v3 rule switched off; the primary model as in v2) | Shows the excluded Sharp lists do not drive the result (amendment v3, section 14) |

*Implementation:* `int_hospital_service_commercial` gives the primary measure and the group-only median for the Exchange check. All payers comes from `hospital_service_prices`. The flag-based checks (stale files, unknown billing class) still need medians rebuilt from `stg_prices` with those options, in one Python function with a pytest for each option.

## 9. Missing data

- **No star rating (7 of 207 acute care hospitals with commercial rates; 14 of 23 critical access):** complete-case analysis without imputation. CMS withholds ratings when a hospital reports too few measures, so missingness is not random, and an imputed rating would be an invented quality score for the predictor of interest. Rated and unrated hospitals are compared on ownership and price index.
- **Services a hospital does not list, or lists with no commercial rate:** the mixed model handles an unbalanced panel directly. The index uses the services available, with a minimum of 5 (section 3).
- **No commercial rate at all:** 1 acute care hospital with comparable rates has none. It is in the all-payer sensitivity check only.
- **Beds, income or system missing after joining:** complete case for beds and income, with the number dropped reported. The approach is revisited if more than 5% of hospitals are lost. A CCN not in the AHRQ file is treated as an independent hospital unless a hand-checked override assigns it (1 hospital, Kaiser San Marcos), and the count is reported, because the Compendium predates the price files. In the primary sample, 1 hospital is missing from AHRQ and is covered by the override.
- **Price data coverage:** 65 California acute care and critical access hospitals are not in Trilliant's data, including 23 Sutter Health hospitals. Results describe linked hospitals, not all California hospitals. Linked and unlinked hospitals are compared on stars, type and ownership. Unlinked hospitals still count in county HHI.

## 10. Limits

- **Association, not causation.** Both price and star rating reflect size, system, case mix, payer mix and market power. No result is worded as "quality causes price" or the reverse.
- **Not patient cost.** These are negotiated facility rates, not anyone's out-of-pocket cost.
- **No volume weights.** A hospital's median treats a rarely used plan the same as its largest contract, because the files have no claims volume.
- **Stars are hospital-wide.** They do not measure the quality of a specific service such as a knee MRI.
- **System membership is as of 2023.** The AHRQ Compendium (2023 hospital linkage file) predates the 2024–2026 price files, so mergers, acquisitions and exits since 2023 are not reflected. This affects the system random intercept, the system-clustered standard errors and county HHI.
- **County HHI is approximate.** Counties are a rough market definition, and beds stand in for volume.
- **Gaps in coverage.** Missing Sutter hospitals mean Northern California nonprofits are under-represented, and critical access results are descriptive only.
- **San Diego coverage gap (amendment v3).** The non-dollar rule removes all 4 Sharp HealthCare acute care hospitals (Sharp Memorial, Grossmont, Chula Vista, Coronado) from the price analysis, because each has one price list and all four are flagged. Sharp is San Diego County's largest system, with 1,781 of the county's 5,869 acute care beds (30%). 11 of the county's 15 acute care hospitals remain in the primary sample (Scripps, Kaiser, UC San Diego, Palomar, Tri-City and Paradise Valley). Price results for San Diego therefore describe the county without its largest system. Sharp still counts in San Diego County's HHI (1,948), and S14 shows the primary result with Sharp's lists kept.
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
   | Health systems | AHRQ Compendium 2023 hospital linkage file | Downloaded by hand (the AHRQ site blocks scripts); 6,800 hospitals; system assignments as of 2023 |

3. **Sample after the joins (dbt, 2026-12-17, after amendment v3), acute care, 10 services:**

   | Step | Hospital × service rows | Hospitals |
   | --- | ---: | ---: |
   | Commercial rate (Exchange included) | 1,730 | 207 |
   | … and a star rating | 1,684 | 200 |
   | … and POS certified beds | 1,684 | 200 |
   | … and county income | 1,684 | 200 |

   - **No hospitals lost:** none of the 200 is missing beds, county income, DSH, RUCA or a system cluster.
   - **Subgroups:** 50 are safety-net and 14 are rural.
   - **Price index:** 189 hospitals have 5 or more services (155 have 8 or more).

4. **System coverage (primary sample, 200 hospitals, after amendment v3), reviewed 2026-12-17:**

   | | Hospitals | Clusters |
   | --- | ---: | ---: |
   | In an AHRQ system (including 1 override) | 173 | 44 systems |
   | In a corporate-parent cluster (AHMC, KPC) | 12 | 2 |
   | Independent (own cluster) | 15 | 15 |
   | **Total** | **200** | **61** |

   - **Largest clusters:** Kaiser Permanente 32, CommonSpirit Health 25, Prime Healthcare 14, Providence 14, Adventist Health 13, AHMC 7, University of California Health 6, KPC 5. HCA, LA County DHS, Pipeline, Scripps and Universal Health Services have 4 each. Sharp (4 hospitals before amendment v3) has none.
   - **Cluster sizes:** 21 of the 45 AHRQ systems have one sample hospital, and 8 have two.
   - **Subgroups:** 43 of the 50 safety-net hospitals and 10 of the 14 rural hospitals are in a multi-hospital cluster. No Kaiser hospital is safety-net or rural.
   - **County HHI set** (313 California acute care and critical access hospitals): 246 are in 61 AHRQ systems, 13 in 2 corporate-parent clusters and 54 are independent, giving 117 units.

5. **Still to build before 6.5:** the county HHI model (dbt). The flag-based medians for the stale-file and billing-class checks are also still to build (section 8). Neither changes the plan.

## 12. Pre-specified analyses (summary for approval)

Every model and check that will be run. Nothing outside this table is fit without a new decision log entry. "Primary sample" = 200 acute care hospitals, 1,684 hospital × service rows, 61 system clusters (after amendment v3).

| # | Analysis | Role | Sample | Specification | Reported | Multiplicity |
| --- | --- | --- | --- | --- | --- | --- |
| 6.1 | Linear mixed model | **Primary (RQ2)** | Primary sample | log commercial median ~ stars + ownership + log beds + log county income; random intercepts: system cluster, hospital in cluster, service; REML | exp(β_stars) − 1 with 95% CI; variance components; marginal and conditional R²; diagnostics | Single test, α = 0.05, uncorrected; ±5% per star smallest effect of interest |
| 6.6 | Safety-net interaction | Secondary, pre-specified | Primary sample | 6.1 + safety_net + stars × safety_net | β_stars for safety-net and other hospitals (CI from coefficient covariance); interaction with CI | Labeled secondary; uncorrected p-value |
| 6.1b | Cluster-robust OLS | Robustness | Primary sample | Same covariates, service fixed effects, SEs clustered by system cluster | β_stars with CI next to 6.1 | – |
| 6.2 | Per-service OLS (×10) | Robustness (consistency) | One row per hospital per service | log commercial median ~ stars + ownership + log beds + log county income; SEs clustered by system cluster | 10 β_stars with CIs | Holm across 10 |
| 6.3 | Quantile regression | Robustness | Price index sample (189) | price index ~ stars + ownership + log beds + log county income at τ = 0.25, 0.50, 0.75 | β_stars per τ; cluster bootstrap (2,000) | – |
| 6.4 | Variance decomposition | Descriptive (RQ1) | All commercial comparable rates, acute care | Per service: log rate with crossed hospital and payer intercepts | Variance shares; spread of hospital medians (p10, p50, p90, p90/p10) | No p-values |
| 6.5 | Price index OLS + partial R² | RQ3 | Price index sample (189) | price index ~ stars + ownership + log beds + log county income + county HHI; SEs clustered by system cluster | Partial R² by block (quality, ownership, size, market) | – |
| 6.5b | High quality, low price list | Descriptive (RQ3) | Price index sample | 4–5 stars and index below the median | Stars, index with bootstrap CI ("uncertain" if CI crosses median), services, rates, payers, system, safety-net and rural flags; sorted by name or region | – |
| S1 | All payers | Sensitivity of 6.1 | Acute care with a rating | Median of all comparable rates | β_stars, CI, n | – |
| S2 | Exchange plans excluded | Sensitivity of 6.1 | 1,682 rows, 200 hospitals | Group Commercial only | β_stars, CI, n | – |
| S3 | Critical access added | Sensitivity of 6.1 | + 9 rated critical access hospitals | Type indicator added | β_stars, CI, n | – |
| S4 | Stale files included | Sensitivity of 6.1 | Primary + 410 stale rates | Medians rebuilt with stale files | β_stars, CI, n | – |
| S5 | Unknown billing class excluded | Sensitivity of 6.1 | Primary minus those rows | Medians rebuilt | β_stars, CI, n, hospitals lost | – |
| S6 | Single price lists only | Sensitivity of 6.1 | Primary minus 16 pooled CCNs | – | β_stars, CI, n | – |
| S7 | Stars as categories | Sensitivity of 6.1 | Primary sample | 5 levels, 3 stars as reference | 4 contrasts with CIs | – |
| S8 | Service fixed effects | Sensitivity of 6.1 | Primary sample | Service fixed instead of random | β_stars, CI | – |
| S9 | IPPS bed count | Sensitivity of 6.1 | Primary sample | log(IPPS beds) instead of log(POS beds) | β_stars, CI, n | – |
| S10 | **Kaiser excluded** | Sensitivity of 6.1, shown next to the primary result | 168 hospitals, 1,396 rows | All 32 Kaiser hospitals dropped | β_stars, CI, n | – |
| S11 | Leave out largest clusters | Diagnostic for 6.1 | Primary sample | Refit without each of the 5 largest clusters in turn | β_stars range | – |
| S12 | Index with 8+ services | Sensitivity of 6.3 and 6.5 | Price index sample, 8+ services (155) | Same models | β_stars (6.3), partial R² (6.5) | – |
| S13 | Low rates kept | Sensitivity of 6.1 (amendment v2) | Primary sample with rates under 1/50 of the median kept | Lower-bound rule switched off | β_stars, CI, n | – |
| S14 | Non-dollar price lists kept | Sensitivity of 6.1 (amendment v3) | Primary sample with the 4 flagged Sharp price lists kept (the primary model as in v2) | Non-dollar list rule switched off | β_stars, CI, n | – |
| D1 | Safety-net comparison table | Descriptive | Primary sample (50 vs 150) | – | Price index with CI, stars, ownership, beds, coverage | – |
| D2 | Rural hospital list | Descriptive only | 14 rural hospitals | Not a model term | Stars, index with CI, services, rates, system | – |
| D3 | Critical access description | Descriptive | 23 with a commercial rate | – | Prices, ratings, coverage | – |
| D4 | Coverage comparisons | Descriptive | Linked vs unlinked; rated vs unrated | – | Stars, type, ownership, price index | – |
| D5 | Exchange share | Descriptive | Primary sample | – | Overall and per hospital | – |

## 13. Amendment v2 (2026-12-17, tag `preregistration-v2`)

**Decided after the shuffled-ratings dry run only, before any model was fit on the real star ratings.** The dry run gives no information about the stars–price relationship, because ratings were randomly permuted among hospitals of the same type.

- **What changed:** comparable rates now exclude rates under 1/50 of the median for the same service and setting (`stg_prices.is_under_50th_median`), mirroring the existing over-50× rule. S13 refits 6.1 with these rates kept.
- **Why:** the dry run showed three Sharp hospitals with the three lowest price indexes (−3.4 to −4.6 SD). Their commercial "rates" included values such as $1.00, $1.15 and $1.30 for MRI and colonoscopy, which are not prices (see `docs/data_quality.md`).
- **Effect on the data:** 443 rates in 38 price lists are flagged, and 123 of them had been comparable. The primary sample goes from 1,707 to 1,697 rows, still 204 hospitals. The price index sample goes from 192 to 190.
- **Known limit, recorded at the time of the amendment:** the rule does not catch Sharp's multiplier-like values on the two lab tests (CBC, CMP), where $1.00–$1.15 is above 1/50 of a $10–$14 median. Several Sharp hospital-service medians are still implausible after the amendment (`docs/data_quality.md`).

## 14. Amendment v3 (2026-12-17, tag `preregistration-v3`)

**Decided before any model was fit on the real star ratings.** The only model results seen so far came from the shuffled-ratings dry runs.

- **What changed:** comparable rates now exclude every rate on a price list whose dollar field shows systematic non-dollar values (`stg_prices.is_nondollar_price_list`, rule in section 3): the same value under $2 as a fee-schedule or case-rate amount on at least 3 services with a gross charge over $100. S14 refits 6.1 with these lists kept, which is the primary model as specified in v2.
- **Why:** after amendment v2, Sharp lab-test values such as a $1.07 CBC were still in the data (the known limit recorded in section 13). A rule keyed to the median could not catch them, because $1.00–$1.15 is above 1/50 of a $10–$14 median. The new rule describes the problem directly, a recurring sub-dollar value that is not a price, and applies to every price list, not just Sharp.
- **Lists caught:** exactly 4, all Sharp HealthCare: Sharp Memorial (`0adc1d02…`), Sharp Chula Vista (`8c7564ad…`), Sharp Grossmont (`9c77daff…`) and Sharp Coronado (`a7632246…`). The same 4 are caught at any threshold from 2 to 5 services; no other list repeats a sub-$2 value on more than 1 service. A dbt test (`assert_nondollar_lists_reviewed`) fails if the rule ever flags a different set, so a new list cannot be excluded without review.
- **Effect on the data:** 1,616 rows on the 4 lists are flagged; 40 of them were comparable (25 commercial). Each Sharp hospital has only this one price list, so all 4 leave the price analysis. The primary sample goes from 1,697 rows and 204 hospitals to **1,684 rows, 200 hospitals and 61 system clusters**. The price index sample goes from 190 to 189 (155 with 8+ services). S10 (Kaiser excluded) goes to 168 hospitals and 1,396 rows.
- **Unchanged:** the 4 hospitals stay in county HHI (section 5), so San Diego County's HHI still counts Sharp's beds. The San Diego coverage gap is recorded in section 10.
