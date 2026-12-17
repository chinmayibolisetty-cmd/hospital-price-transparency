# Data quality

Counts from the dbt staging models, built 2026-12-16. Rates are negotiated facility rates, not what a patient pays.

To refresh the main counts, run this from `dbt/`: `dbt show --select data_quality_counts --limit 50`

## Prices (`stg_prices`)

Source: Trilliant Health, 13 services at California hospitals, current file versions, one copy of each shared price list.

| Step | Rows | Price lists |
| --- | ---: | ---: |
| Source file | 273,250 | 305 |
| Dropped: professional (physician) rates | 11,652 | |
| **Kept in `stg_prices`** | **261,598** | **305** |

Another 37 California price lists have none of the 13 services.

### Flags

Flagged rows are kept. One row can have several flags.

| Flag | Rule | Rows | Price lists |
| --- | --- | ---: | ---: |
| `billing_class_unknown` | The hospital did not say facility or professional | 180,225 | 180 |
| `is_missing_dollar` | No dollar amount | 19,872 | 185 |
| `is_professional_revenue_code` | Revenue code 0960–0989, used for professional fees | 41,734 | 25 |
| `is_duplicate` | Extra copy of an identical row | 10,159 | 25 |
| `is_over_50x_median` | Over 50 times the median for the same service and setting | 1,106 | 69 |
| `is_stale_file` | File dated more than 12 months before the crawl | 410 | 3 |
| `is_under_1_dollar` | Under $1 (70 of these are exactly $0.01) | 127 | 23 |

`is_comparable_dollar` marks **93,672 rows in 279 price lists**: fee schedule or case rates with a dollar amount and none of the flags above except `billing_class_unknown`.

`code_billing_note` marks 59400, 59510 and 99204 as "may include professional fees", because they are global packages or visits. They stay in descriptive tables but are left out of the quality analysis (`in_quality_model`). That leaves 85,408 comparable rows for the quality analysis.

### Professional fee lines

Most professional fee lines do not say `billing_class = 'professional'`, so the drop above misses them. Revenue codes 0960–0989 identify them. Before this flag, they were 29% of comparable rows, and half of all screening mammogram rows. Their medians are far lower: $51 vs $171 for mammograms and $89 vs $500 for knee MRIs. They come from 25 price lists, mostly the Adventist Health system.

**Screening mammograms:** the flag removed about half of the comparable mammogram rows (14,095 of 28,310, or 50%) as likely physician fees, from 15 price lists. The flag is kept: with those rows included, the mammogram hospital median would understate the facility price.

### Methodology (`rate_basis`)

| Rate basis | Rows |
| --- | ---: |
| Fee schedule | 124,097 |
| Percent of charges | 77,105 |
| Other | 43,792 |
| Case rate | 12,040 |
| Per diem | 2,897 |
| Missing | 1,667 |

### Older files

Nine price lists with prices are dated before 2026. All are kept, but only three are stale under the 12-month rule. **Cedars-Sinai is not stale**: its files were about 10 months old when crawled.

| Hospital | File date | Crawl date | Rows | Stale |
| --- | --- | --- | ---: | --- |
| West Covina Medical Center | 2024-07-01 | 2026-10-02 | 28 | Yes |
| Northern Inyo Hospital | 2024-10-01 | 2026-10-15 | 50 | Yes |
| American Hospital Management Corporation | 2025-07-22 | 2026-10-02 | 332 | Yes |
| American Advanced - Glenn Medical Center | 2025-10-04 | 2026-10-02 | 552 | No |
| Kedren Community Health Center | 2025-10-15 | 2026-10-02 | 24 | No |
| Oroville Hospital | 2025-10-29 | 2026-10-02 | 999 | No |
| Pacifica Hospital of the Valley | 2025-11-19 | 2026-10-02 | 159 | No |
| Cedars-Sinai Medical Center | 2025-11-26 | 2026-10-02 | 906 | No |
| Cedars-Sinai Marina Hospital | 2025-11-26 | 2026-10-02 | 550 | No |

### Knee arthroscopy (29881)

Before the professional fee flag, the median across all rows ($1,281) was a third of the median across hospitals ($4,123). There were 3,270 comparable rows under $1,000, from 28 price lists.

- **Component charges, not full procedures:** 3,128 of them carry professional fee revenue codes (0989, 0975, 0960), mostly from Adventist Health hospitals (White Memorial, Glendale, Lodi, San Joaquin and others). Their list prices are only $306–$418, compared with thousands of dollars for the full procedure elsewhere. Most rows say the service had no claims in the past year.
- **Real low rates:** most of the remaining low rows are Medi-Cal rates of $551 and $790, repeated across many hospitals and plans. These stay.

After the flag, the hospital median is $4,188 from 194 hospitals.

### High rates and Watsonville

Most high flags are outpatient blood tests: 835 for the metabolic panel (80053) and 110 for the blood count (85025). Three office visit rates are placeholders ($999,999 twice and $9,999,999 once).

**Watsonville Community Hospital has no flagged high rates under the final rule, but its lab prices are still unusual.** An earlier version of the rule, using one median per service, flagged 1,264 of its rows.

- **What the values look like:** lab rates based on a percentage of charges run from $270.60 to $2,131.60. The hospital's fee schedule rates for the same two tests run from $7.77 to $70.58.
- **Not a unit or format problem:** in all 1,312 percentage-based lab rows, the dollar amount equals the list price times the stated percentage. The list prices are high: $2,131.60 for the metabolic panel (median across price lists: $456) and $1,503.35 for the blood count (median: $205).
- **Why the flag misses them:** Watsonville labels its lab rates `both` instead of inpatient or outpatient. It supplies about a third of the priced `both` rows for these tests, which raises the median they are compared with. Against the outpatient median, the same 1,264 rows would be flagged.
- **Effect on analysis:** small. Percentage-based rates are not in `is_comparable_dollar`. Watsonville also has 6,961 duplicate rows, which are excluded too.

## Facilities (`stg_facilities`)

| Check | Count |
| --- | ---: |
| Current California facilities | 419 |
| Distinct price lists | 342 |
| With a ZIP code | 397 |
| With an NPI published by the hospital | 112 |
| With an NPI from Trilliant's directory | 370 |
| With a license number | 418 |

There is no CMS Facility ID (CCN), so hospitals still need to be matched to CMS.

## CMS hospitals (`stg_cms_hospitals`)

| | Hospitals | With a star rating |
| --- | ---: | ---: |
| All states | 5,435 | 3,166 |
| California | 378 | 279 |

## California facility files (for matching to CMS)

- **Personal fields removed at ingest.** The CDPH locations file lists facility administrators' names, contact emails, phone and fax numbers, and licensee business names. The download script keeps only the 24 columns needed for matching. It records the original CSV's checksum in `data/MANIFEST.md` and then deletes it, so those fields are never stored.
- **The crosswalk has no personal fields**, so its original file is kept.
- **Ages differ.** The crosswalk is from October 2024; the locations file was extracted on 2026-11-30. CCNs come from the locations file first.

## Crosswalk to CMS (`int_facility_ccn`)

Each Trilliant facility gets at most one CMS Certification Number (CCN). Facilities are matched by state license number (or a CCN published in its place), then NPI, then name within the ZIP code. The script is `analysis/match_facilities.py`.

**CCN rule:** the CDPH locations file (Nov 2026) is used first. The crosswalk (Oct 2024) is used instead when the locations CCN is not in the CMS hospital file, is outside the hospital CCN ranges, or is a parent's CCN while the crosswalk has the facility's own. This rule picked the crosswalk for Scripps Green Hospital (050424, not 059815) and Loma Linda University Behavioral Medicine Center (054093, not its parent's 050327).

| Outcome | Facilities | Used in analysis |
| --- | ---: | :---: |
| Matched | 370 | Yes |
| Matched; names differ (renamed hospitals or owners' names) | 9 | Yes |
| CCN not in the CMS ratings file (long-term care and rehab hospitals) | 30 | No |
| Unmatched (psychiatric health facilities, licensed outside CDPH) | 8 | No |
| State record has no CCN | 2 | No |

**Hand-checked fixes (`dbt/seeds/ccn_overrides.csv`):** seven facility records had a published license number belonging to another hospital. Each was matched by name and address in the CMS file instead: Ronald Reagan UCLA (050262), Santa Monica UCLA (050112), Adventist Health Delano (050608, two records), UCLA West Valley (050481), and Mercy Hospital Downtown, Bakersfield (050295, two records). The last two were found by checking every match's address against the CMS address.

**Analysis grain is the CCN.** 379 usable facilities link to 283 CCNs. 17 CCNs have more than one price list (for example Kaiser campus pairs), and their comparable rates are pooled in `hospital_service_prices`, with `n_price_lists` recorded.

## Coverage gaps

California CMS hospitals linked to a price list:

| CMS type | Hospitals | Linked | Share |
| --- | ---: | ---: | ---: |
| Acute care | 275 | 216 | 78.5% |
| Critical access | 38 | 32 | 84.2% |

The 65 unlinked hospitals are **not in Trilliant's California data**, rather than failed matches. Several whole systems are missing:

| System | Hospitals missing |
| --- | ---: |
| Sutter Health (including CPMC, Alta Bates Summit, Eden, Mills-Peninsula, Memorial Modesto, Memorial Los Banos, Novato) | 23 |
| UCI Health (Fountain Valley, Los Alamitos, Lakewood) | 3 |
| PIH Health (Whittier, Downey, Good Samaritan) | 3 |
| Cottage Health (Santa Barbara, Goleta Valley, Santa Ynez Valley) | 3 |
| County hospitals (Santa Clara Valley, Ventura County, San Joaquin General, Contra Costa Regional) | 4 |
| Other independent or smaller-system hospitals | 29 |

UCLA Health is fully linked after the hand-checked fixes. Sutter is the largest gap: a major Northern California system, so results for Northern California, and for nonprofit systems generally, should be read with that in mind.

## Tests

`dbt build` runs 66 data tests on keys, links between tables, accepted values, row counts and crosswalk rules, and builds 2 seeds and 6 models. All pass.
