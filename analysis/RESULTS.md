# Results: hospital prices and CMS star ratings in California

Analysis plan: [PLAN.md](PLAN.md), final as tagged `preregistration-v3`. All models were fit once on the real star ratings, at commit `1fd3139` ([run_info.json](results/run_info.json)), after two dry runs on shuffled ratings. Every number below links to the row it comes from in [results/estimates.csv](results/estimates.csv) or a companion file in [results/](results/). Numbers derived from saved estimates (percentages from the price index, variance shares) are computed in [derived_results.py](derived_results.py) without refitting, and each row of [derived_results.csv](results/derived_results.csv) names the estimate it comes from.

**What the prices are.** Negotiated commercial facility rates (group and Exchange plans) published in hospital price transparency files, for 10 shoppable services. They are not what any patient pays, and hospitals are not ranked on price here.

**Sample.** 200 acute care hospitals in 61 system clusters, 1,684 hospital × service medians ([6.1 row](results/estimates.csv#L2)). 248 of 313 California acute care and critical access hospitals have linked price data, and 200 of the 207 acute care hospitals with a commercial rate have a star rating ([coverage](results/d4_coverage_comparisons.csv)). Sutter Health (23 hospitals) and Sharp HealthCare (4, excluded by plan amendment v3) are missing from the price data.

## Primary result (RQ2): stars and price

**Inconclusive.** Each additional CMS star is associated with **+3.4%** higher commercial prices (95% CI **−2.1% to +9.2%**, p = 0.23), after controlling for ownership, beds and county income, with random intercepts for system, hospital and service ([6.1](results/estimates.csv#L2)). The association is not statistically significant. The confidence interval extends beyond the pre-registered smallest effect of interest (±5% per star), so the data can neither show an association nor rule out one of meaningful size. Per the plan, this is reported as inconclusive, not as "no association".

Shown next to the primary result, as pre-registered:

| Check | % per star | 95% CI | Hospitals | Source |
| --- | ---: | --- | ---: | --- |
| **6.1 Primary** | **+3.4%** | **−2.1% to +9.2%** | 200 | [L2](results/estimates.csv#L2) |
| S10 Kaiser excluded | +6.4% | −0.5% to +13.8% | 168 | [L39](results/estimates.csv#L39) |
| S14 Sharp's non-dollar price lists kept (the v2 primary) | +3.3% | −2.6% to +9.6% | 204 | [L46](results/estimates.csv#L46) |

The estimate is positive in almost every specification (section [Sensitivity](#sensitivity-checks)), but no specification reaches significance. Of the checks that keep most of the sample, excluding Kaiser Permanente moves the estimate most. Kaiser is also an insurer and publishes one rate set for Southern and one for Northern California (see [Limitations](#limitations)).

**Consistency across services (6.2).** All 10 per-service slopes are positive, from +2.9% to +8.4% per star, and all 10 CIs include zero; Holm-adjusted p = 1.0 for every service ([L9–L18](results/estimates.csv#L9)).

**Safety-net hospitals (6.6, secondary).** The stars slope is +4.4% for other hospitals (−1.7% to +10.9%, [L19](results/estimates.csv#L19)) and −2.0% for the 50 safety-net hospitals (−11.7% to +8.8%, [L20](results/estimates.csv#L20)); the interaction is −6.1% (−16.2% to +5.2%, p = 0.28, [L21](results/estimates.csv#L21)). Safety-net hospitals have lower star ratings on average (2.4 vs 3.2) and lower prices (median index −0.55 vs −0.04, [D1](results/d1_safety_net_comparison.csv)). With 50 hospitals the test has little power, and the interaction CI is too wide to say the slopes are the same.

**Diagnostics.** Residuals are symmetric with heavier tails than normal ([Q-Q](results/plots/residual_qq.png), [vs fitted](results/plots/residuals_vs_fitted.png)); system and hospital effects are close to normal ([system](results/plots/system_effects_qq.png), [hospital](results/plots/hospital_effects_qq.png)). The cluster-robust OLS check, which assumes nothing about the random effects, gives +5.3% (−4.9% to +16.5%, [6.1b](results/estimates.csv#L8)).

## RQ1: how much do prices vary, and where?

Prices for the same service vary several-fold across hospitals: the 90th-percentile hospital median is 2.5 to 7.8 times the 10th percentile ([6.4](results/variance_decomposition_6_4.csv)).

Share of variance in log commercial rates, per service (6.4, one row per rate, crossed hospital and payer intercepts):

| Service | Code | Between hospitals | Between payers | Residual | Hospital medians p10 / p50 / p90 | p90 / p10 |
| --- | --- | ---: | ---: | ---: | --- | ---: |
| Hip or knee replacement | MS-DRG 470 | **47%** | 8% | 45% | $18,363 / $27,378 / $45,765 | 2.5 |
| Cataract removal | CPT 66984 | **45%** | 19% | 36% | $3,435 / $7,027 / $12,249 | 3.6 |
| Diagnostic colonoscopy | CPT 45378 | **42%** | 27% | 32% | $1,195 / $3,236 / $6,436 | 5.4 |
| Knee arthroscopy | CPT 29881 | **41%** | 12% | 47% | $4,203 / $7,823 / $12,278 | 2.9 |
| Screening mammogram | CPT 77067 | 25% | **33%** | 41% | $137 / $250 / $599 | 4.4 |
| MRI knee | CPT 73721 | 25% | **29%** | 46% | $373 / $655 / $2,039 | 5.5 |
| CT abdomen and pelvis | CPT 74177 | 23% | **37%** | 40% | $447 / $879 / $2,296 | 5.1 |
| MRI brain | CPT 70553 | 21% | **37%** | 43% | $558 / $965 / $4,142 | 7.4 |
| Comprehensive metabolic panel | CPT 80053 | 17% | **40%** | 43% | $12.65 / $20.32 / $98.67 | 7.8 |
| Complete blood count | CPT 85025 | 16% | **41%** | 43% | $9.45 / $15.54 / $67.28 | 7.1 |

Source: [variance_decomposition_6_4.csv](results/variance_decomposition_6_4.csv). Dollar figures are medians of negotiated rates, not patient costs.

**The hypothesis holds for procedures but not for imaging and lab tests.** For the four procedures (joint replacement, cataract, colonoscopy, arthroscopy), which hospital you go to matters more than which insurer, as hypothesized. For the six imaging and lab services, the payer matters more than the hospital. These services are commonly priced off fee schedules that insurers apply across many hospitals, while procedures are more often negotiated as hospital-specific case rates; that reading is an interpretation, not something this analysis tests. The residual, 32–47% depending on the service, is variation that neither the hospital nor the payer explains alone: the same insurer paying different hospitals differently, and several rates from one insurer at one hospital.

**System vs hospital (6.1).** Service price levels absorb 91% of the variance in the primary model ([L3](results/variance_components_6_1.csv#L3)). Of the remaining variance:

| Level | Share of non-service variance | Source |
| --- | ---: | --- |
| System cluster | **46%** | [derived L11](results/derived_results.csv#L11) |
| Hospital within system | 13% | [derived L12](results/derived_results.csv#L12) |
| Residual (hospital × service) | 41% | [derived L13](results/derived_results.csv#L13) |

Of the variance between hospitals, 78% is between systems rather than between hospitals in the same system ([derived L14](results/derived_results.csv#L14)). Prices are largely a system-level property. Part of this is literal: Kaiser publishes two regional rate sets, so its 32 hospitals have just two price levels, and the 4 Scripps hospitals have identical medians on separate price lists.

> **Exploratory analysis, not pre-specified.** Requested on 2026-12-19, after the real results had been seen, to check whether Kaiser's two regional rate sets drive the system share. It refits the pre-specified S10 model (Kaiser excluded, 168 hospitals), which reproduces the saved S10 β_stars, and reads its variance components ([script](exploratory_kaiser_variance.py)). It was not part of the analysis plan, has no test or threshold attached, and should be read as a description, not a finding.
>
> | Share | 6.1 primary (200 hospitals) | Kaiser excluded (168), exploratory |
> | --- | ---: | ---: |
> | System, of non-service variance | 46% ([L2](results/exploratory_variance_shares_kaiser_excluded.csv#L2)) | 41% ([L6](results/exploratory_variance_shares_kaiser_excluded.csv#L6)) |
> | Hospital within system | 13% ([L3](results/exploratory_variance_shares_kaiser_excluded.csv#L3)) | 15% ([L7](results/exploratory_variance_shares_kaiser_excluded.csv#L7)) |
> | Residual | 41% ([L4](results/exploratory_variance_shares_kaiser_excluded.csv#L4)) | 44% ([L8](results/exploratory_variance_shares_kaiser_excluded.csv#L8)) |
> | **System, of between-hospital variance** | **78%** ([L5](results/exploratory_variance_shares_kaiser_excluded.csv#L5)) | **74%** ([L9](results/exploratory_variance_shares_kaiser_excluded.csv#L9)) |
>
> Without Kaiser the system share of between-hospital variance falls from 78% to 74%. Kaiser contributes to the system share, but prices remain mostly a system-level property without it. Variance components are point estimates without confidence intervals here, so a 4-point difference should not be over-read.

## RQ3: which traits go with price, and who is high quality and low price?

**Price index model (6.5)**, 189 hospitals with at least 5 services, standard errors clustered by system. The price index is the mean of within-service z-scores of log hospital medians, so its unit is one standard deviation of hospital prices.

| Block | Partial R² | Source |
| --- | ---: | --- |
| Market (county income, county HHI) | **9.2%** | [L5](results/partial_r2.csv#L5) |
| Ownership | **9.0%** | [L3](results/partial_r2.csv#L3) |
| Size (log beds) | 1.7% | [L4](results/partial_r2.csv#L4) |
| Quality (stars) | 1.6% | [L2](results/partial_r2.csv#L2) |

The hypothesis holds: ownership and market each explain several times more of the variation in the price index than the star rating does, while size explains about as little as stars. Stars: +0.08 SD per star (−0.05 to +0.21, [L25](results/estimates.csv#L25)).

**Market concentration is the clearest association in the study.** Each 1,000 points of county HHI goes with a price index +0.116 SD higher (95% CI +0.052 to +0.180, p < 0.001, [L26](results/estimates.csv#L26)); restricting to hospitals with 8+ services gives +0.127 (+0.024 to +0.231, [L51](results/estimates.csv#L51)). As percentage price differences, using the average service SD of 0.71 log points ([derived L7](results/derived_results.csv#L7)):

| Contrast | % price difference | 95% CI | Source |
| --- | ---: | --- | --- |
| Per 1,000 HHI points | +8.5% | +3.8% to +13.5% | [derived L2](results/derived_results.csv#L2) |
| Median county in the sample (HHI 1,322) vs 90th percentile (5,063) | **+36%** | +15% to +61% | [derived L3](results/derived_results.csv#L3) |
| Los Angeles County (HHI 601) vs a county where one system holds every bed (10,000) | +116% | +42% to +230% | [derived L4](results/derived_results.csv#L4) |

How to read these:
- The conversion multiplies the index coefficient by a service's SD of log prices, then takes exp(·) − 1. Services differ: for the Los Angeles contrast, the result runs from +71% for joint replacement (lowest SD, [L5](results/derived_results.csv#L5)) to +151% for the metabolic panel (highest SD, [L6](results/derived_results.csv#L6)). The CIs carry the coefficient's uncertainty only, treating the service SD as fixed.
- **The median-to-90th-percentile contrast is the better-supported number.** The Los Angeles contrast extends the linear HHI slope to its maximum, a range with little data. Only **6 sample hospitals sit in single-system counties** (HHI 10,000), each the only hospital in its county ([list](results/single_system_counties.csv)): Adventist Health and Rideout (Yuba), Adventist Health Hanford (Kings), Adventist Health Sonora (Tuolumne), Adventist Health Ukiah Valley (Mendocino), Colusa Medical Center (Colusa) and St Elizabeth Community Hospital (Tehama). Their price indexes are mixed, from −1.47 to +1.35, and four of them belong to one system.
- This is an association between county concentration and price, after income, ownership, size and stars. It does not show that concentration causes higher prices, and counties are a rough market definition.

**High quality, low price (6.5b).** Hospitals with 4–5 stars and a price index below the sample median (−0.117), listed alphabetically, not by price ([full table](results/high_quality_low_price_6_5b.csv)). "Uncertain" means the bootstrap 95% CI of the index crosses the median. Index values are in SD units, not dollars.

| Hospital | Stars | Price index (95% CI) | Uncertain | Services | Rates | System | Safety-net |
| --- | ---: | --- | --- | ---: | ---: | --- | --- |
| AHMC Anaheim Regional Medical Center | 4 | −1.21 (−1.24 to −1.10) | | 7 | 612 | AHMC | yes |
| Alameda Hospital | 4 | −0.17 (−0.67 to −0.01) | yes | 8 | 53 | Alameda Health System | |
| Alhambra Hospital Medical Center | 4 | −0.54 (−0.74 to −0.20) | | 6 | 80 | AHMC | yes |
| Chino Valley Medical Center | 4 | −0.80 (−0.96 to −0.72) | | 9 | 121 | Prime Healthcare | |
| Eisenhower Medical Center | 4 | −1.15 (−1.18 to −0.40) | | 7 | 432 | Eisenhower Health | |
| John Muir Medical Center – Concord | 4 | −0.21 (−0.43 to +0.41) | yes | 8 | 224 | John Muir Health | |
| Palomar Medical Center Poway | 4 | −0.38 (−0.44 to −0.29) | | 10 | 21 | Palomar Health | |
| Providence Holy Cross Medical Center | 4 | −0.20 (−0.33 to −0.02) | yes | 10 | 143 | Providence | |
| Providence Little Co. of Mary – San Pedro | 4 | −0.17 (−0.27 to +0.06) | yes | 10 | 150 | Providence | |
| Providence Mission Hospital | 5 | −0.20 (−0.31 to +0.46) | yes | 10 | 106 | Providence | |
| Providence St. Joseph Hospital | 4 | −0.15 (−0.28 to +0.49) | yes | 10 | 107 | Providence | |
| Providence St. Jude Medical Center | 4 | −0.18 (−0.30 to +0.45) | yes | 10 | 106 | Providence | |
| Ronald Reagan UCLA Medical Center | 4 | −0.16 (−0.35 to +0.05) | yes | 10 | 61 | University of California Health | |
| San Gabriel Valley Medical Center | 4 | −1.24 (−1.25 to −1.14) | | 6 | 307 | AHMC | yes |
| Santa Monica – UCLA Medical Center | 5 | −0.30 (−0.45 to −0.01) | yes | 10 | 53 | University of California Health | |
| Scripps Green Hospital | 5 | −1.89 (−1.98 to −1.80) | | 10 | 137 | Scripps Health | |
| Scripps Memorial Hospital – Encinitas | 4 | −1.89 (−1.99 to −1.80) | | 10 | 133 | Scripps Health | |
| Scripps Memorial Hospital La Jolla | 5 | −1.89 (−1.99 to −1.80) | | 10 | 138 | Scripps Health | |
| Scripps Mercy Hospital | 4 | −1.89 (−1.96 to −1.80) | | 10 | 285 | Scripps Health | |
| UC San Diego Health – Hillcrest | 5 | −0.32 (−0.80 to −0.08) | yes | 9 | 116 | University of California Health | |
| UCI Health – Orange | 4 | −0.33 (−0.39 to −0.06) | yes | 10 | 67 | University of California Health | yes |
| Whittier Hospital Medical Center | 4 | −1.11 (−1.17 to −1.04) | | 10 | 388 | Independent | yes |

22 hospitals qualify; 11 have CIs entirely below the median. Five are safety-net hospitals and none is rural. Notes:
- The 4 Scripps hospitals share one set of medians, so they count as one price point, not four independent findings.
- 13 Southern California Kaiser hospitals share one index value, and it is exactly the sample median, so the "below the median" rule leaves them out; 9 of them have 4–5 stars. They are neither low nor high priced on this measure.
- A low index means low negotiated commercial rates for these 5–10 services, relative to other California hospitals; it is not a patient's cost and does not describe other services.

Rural hospitals (14) are described separately in [d2_rural_hospitals.csv](results/d2_rural_hospitals.csv), as pre-registered, and are not a model term.

## Sensitivity checks

All rerun the primary model (6.1) unless noted. % per star = exp(β_stars) − 1.

| # | Check | % per star | 95% CI | p | Rows / hospitals | Source |
| --- | --- | ---: | --- | ---: | --- | --- |
| 6.1 | **Primary** | **+3.4%** | **−2.1% to +9.2%** | 0.23 | 1,684 / 200 | [L2](results/estimates.csv#L2) |
| 6.1b | Cluster-robust OLS, service fixed effects | +5.3% | −4.9% to +16.5% | 0.32 | 1,684 / 200 | [L8](results/estimates.csv#L8) |
| S1 | All payers | +4.4% | −0.5% to +9.5% | 0.08 | 1,753 / 201 | [L27](results/estimates.csv#L27) |
| S2 | Exchange plans excluded | +3.6% | −1.9% to +9.4% | 0.20 | 1,682 / 200 | [L28](results/estimates.csv#L28) |
| S3 | Critical access added | +2.9% | −2.4% to +8.6% | 0.29 | 1,741 / 209 | [L29](results/estimates.csv#L29) |
| S4 | Stale files included | +3.3% | −2.1% to +9.1% | 0.24 | 1,692 / 201 | [L30](results/estimates.csv#L30) |
| S5 | Unknown billing class excluded | +8.3% | −0.5% to +17.8% | 0.06 | 649 / 77 | [L31](results/estimates.csv#L31) |
| S6 | Single price lists only | +4.2% | −1.8% to +10.6% | 0.18 | 1,534 / 184 | [L32](results/estimates.csv#L32) |
| S7 | 1 star vs 3 | −5.1% | −24.4% to +19.0% | 0.65 | 1,684 / 200 | [L33](results/estimates.csv#L33) |
| S7 | 2 stars vs 3 | −5.0% | −18.0% to +10.1% | 0.50 | 1,684 / 200 | [L34](results/estimates.csv#L34) |
| S7 | 4 stars vs 3 | +7.8% | −5.7% to +23.3% | 0.27 | 1,684 / 200 | [L35](results/estimates.csv#L35) |
| S7 | 5 stars vs 3 | −3.4% | −21.6% to +19.0% | 0.75 | 1,684 / 200 | [L36](results/estimates.csv#L36) |
| S8 | Service fixed effects | +3.4% | −2.1% to +9.2% | 0.23 | 1,684 / 200 | [L37](results/estimates.csv#L37) |
| S9 | IPPS bed count | +3.2% | −2.3% to +9.0% | 0.26 | 1,684 / 200 | [L38](results/estimates.csv#L38) |
| S10 | **Kaiser excluded** | +6.4% | −0.5% to +13.8% | 0.07 | 1,396 / 168 | [L39](results/estimates.csv#L39) |
| S11 | Without CommonSpirit Health | +4.2% | −1.5% to +10.3% | 0.15 | 1,470 / 175 | [L41](results/estimates.csv#L41) |
| S11 | Without Providence | +3.7% | −1.7% to +9.4% | 0.18 | 1,544 / 186 | [L42](results/estimates.csv#L42) |
| S11 | Without Prime Healthcare | +3.8% | −2.1% to +10.1% | 0.21 | 1,562 / 186 | [L43](results/estimates.csv#L43) |
| S11 | Without Adventist Health | +1.5% | −3.8% to +7.1% | 0.59 | 1,592 / 187 | [L44](results/estimates.csv#L44) |
| S13 | Rates under 1/50 of the median kept | +3.4% | −2.1% to +9.2% | 0.23 | 1,684 / 200 | [L45](results/estimates.csv#L45) |
| S14 | Sharp's non-dollar price lists kept | +3.3% | −2.6% to +9.6% | 0.27 | 1,697 / 204 | [L46](results/estimates.csv#L46) |

S11 without Kaiser is identical to S10. The price-index models are in SD units of the index, not percentages:

| # | Check | β_stars (index SD per star) | 95% CI | Hospitals | Source |
| --- | --- | ---: | --- | ---: | --- |
| 6.3 | Quantile regression, τ = 0.25 | +0.03 | −0.09 to +0.15 | 189 | [L22](results/estimates.csv#L22) |
| 6.3 | Quantile regression, τ = 0.50 | +0.03 | −0.09 to +0.15 | 189 | [L23](results/estimates.csv#L23) |
| 6.3 | Quantile regression, τ = 0.75 | +0.11 | −0.11 to +0.33 | 189 | [L24](results/estimates.csv#L24) |
| S12 | 6.3 with 8+ services, τ = 0.25 / 0.50 / 0.75 | −0.01 / +0.01 / +0.09 | all include 0 | 155 | [L47–L49](results/estimates.csv#L47) |
| S12 | 6.5 with 8+ services, stars | +0.06 | −0.09 to +0.22 | 155 | [L50](results/estimates.csv#L50) |

**Reading.** Every stars-as-a-number estimate is between +1.5% and +8.3%, and every CI includes zero. No check changes the conclusion. The largest shifts come from dropping Kaiser (up to +6.4%), dropping Adventist (down to +1.5%) and the unknown-billing-class check (+8.3%), which keeps only 77 hospitals. The star categories show no clear pattern. The two data-cleaning amendments made before any real fit (S13, S14) leave the estimate unchanged.

## Limitations

- **Association, not causation.** Price and star ratings both reflect size, system, case mix, payer mix and market power. No result here means that quality causes price, or the reverse.
- **Not patient cost.** These are negotiated facility rates. Out-of-pocket cost depends on the plan's benefit design, and physician fees are excluded.
- **No volume weights.** A hospital's median treats a rarely used plan the same as its largest contract, because the files have no claims volume.
- **Stars are hospital-wide.** They do not measure the quality of a specific service.
- **Prices are often set at the system level.** Kaiser publishes two regional rate sets for 32 hospitals, and the 4 Scripps hospitals have identical medians. These hospitals are not independent price observations. The model's system random intercept and system-clustered standard errors account for this, but the high-quality, low-price list and the system variance share should be read with it in mind.
- **Coverage gaps.** 65 California acute care and critical access hospitals have no linked price data, including 23 Sutter Health hospitals, so Northern California nonprofits are under-represented. Plan amendment v3 removed Sharp HealthCare's 4 hospitals, whose price lists store multipliers in the dollar field. Sharp is San Diego County's largest system (30% of acute care beds), so San Diego results describe the county without it. S14 shows that including Sharp's lists does not change the primary result. Both Sutter and Sharp still count in county HHI.
- **County HHI is approximate.** Counties are a rough market definition, beds stand in for volume, and system membership is from the 2023 AHRQ Compendium, so later mergers are not reflected. The HHI effect is modeled as linear; the contrast to a single-system county relies on 6 hospitals, 4 from one system.
- **Price index CIs.** Hospital-service cells with a single commercial rate add no resampling variation, so some intervals are too narrow (the number of rates is shown next to each). Percentile intervals for medians can be asymmetric around the point estimate.
- **Model fit.** Residuals have heavier tails than normal. The cluster-robust OLS check, which does not depend on that assumption, agrees in sign.
- **Plan amendments.** Two data-quality rules were added after shuffled-rating dry runs and before any real fit (v2: rates under 1/50 of the service median; v3: price lists with systematic non-dollar values). Both are recorded in [PLAN.md](PLAN.md) sections 13 and 14 and in [docs/decision_log.md](../docs/decision_log.md), and both have a sensitivity check (S13, S14).
- **One state, one snapshot.** Price files are dated mid-2024 to 2026, star ratings 2026-12-15, county income ACS 2020–2024.
