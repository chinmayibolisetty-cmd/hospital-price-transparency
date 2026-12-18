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
| `is_under_50th_median` | Under 1/50 of the median for the same service and setting (plan amendment v2, 2026-12-17) | 443 | 38 |
| `is_nondollar_price_list` | Every row of a price list where the same value under $2 is the fee-schedule or case-rate amount on 3 or more services with a gross charge over $100 (plan amendment v3, 2026-12-17) | 1,616 | 4 |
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

## Implausibly low rates (plan amendment v2)

Found in the shuffled-ratings dry run on 2026-12-17, before any model was fit on real star ratings. Three Sharp hospitals had the three lowest price indexes (−3.4 to −4.6 SD) because their commercial "rates" were not prices.

**What the Sharp values look like.** The four Sharp hospitals (Grossmont, Coronado, Chula Vista, Memorial) publish from what appears to be one system chargemaster, with identical gross charges. Their low values look like **neither per-unit prices nor component charges, but multipliers or percentages entered in the dollar field**:
- **Same numbers across services.** $1.00, $1.15 and $1.30 recur for MRI brain, MRI knee, colonoscopy, CT, CBC and CMP, whose gross charges range from $197 to $6,083. A per-unit price or a component (such as a supply line) would scale with the service; these do not. 1.00 / 1.15 / 1.30 read as 100% / 115% / 130% of some base fee schedule.
- **Only at Sharp.** No other hospital publishes these three values as commercial rates (37 rows, all at the four Sharp hospitals).
- **Other values are just as implausible.** Two Sharp rows are annotated "100.00% of Medi-cal" yet hold $6.36 (CT) and $8.60 (colonoscopy), so the dollar field is not the Medi-Cal price either. Others ($3.64, $3.80, $5.29, $6.48, $9.30) fit no pattern.
- **Wide ranges in the same files.** min_negotiated is $0.01 or $1.00, while max_negotiated is $2,700–$6,000 for the same services.

**Rule added:** rates under 1/50 of the median for the same service and setting are flagged `is_under_50th_median` and are no longer comparable, mirroring the over-50× rule. 443 rates in 38 price lists are flagged, and 123 had been comparable. Commercial, acute care: 59 rates at 7 hospitals, 37 of them at Sharp. Outside Sharp, the flagged commercial rates are at two Prospect hospitals (Southern California Hospital at Hollywood, Foothill Regional) and French Hospital, for example colonoscopy at $17–$21 and cataract surgery at $42–$53. These look like component or professional-scale amounts rather than facility prices.

**Not fixed by the rule.** On the two lab tests the median is only $10–$14, so 1/50 of it is $0.20–$0.28 and Sharp's $1.00–$1.15 values pass. After the amendment these Sharp hospital-service medians are still implausible:

| Hospital | Service | Median after amendment | Rates |
| --- | --- | ---: | ---: |
| Sharp Coronado | CBC (85025) | $1.07 | 2 |
| Sharp Coronado | CMP (80053) | $5.79 | 2 |
| Sharp Coronado | MRI knee (73721) | $9.18 | 2 |
| Sharp Chula Vista | CBC (85025) | $1.15 | 3 |
| Sharp Chula Vista | CMP (80053) | $1.07 | 2 |
| Sharp Chula Vista | MRI knee, inpatient (73721) | $31,170.74 | 1 |
| Sharp Memorial | CBC (85025) | $1.07 | 2 |
| Grossmont | CBC (85025) | $304.79 | 1 |
| Grossmont | CMP (80053) | $313.52 | 2 |

Before amendment v3, Sharp contributed 13 hospital-service rows to the primary sample (Grossmont 5, Chula Vista 4, Coronado 3, Memorial 1).

### Amendment v3: price lists with systematic non-dollar values (2026-12-17)

Decided before any model was fit on real star ratings. Instead of another bound keyed to the median, the rule targets the pattern itself, for any hospital: **a price list is flagged `is_nondollar_price_list` when the same value under $2 is the fee-schedule or case-rate amount on at least 3 different services whose gross charge is over $100.** Every row on a flagged list is excluded from comparable rates, because a file that stores multipliers in its dollar field cannot be trusted for its other dollar values either.

**Lists caught (exactly 4, all Sharp):**

| Price list | Hospital | Recurring values (services) | Rows |
| --- | --- | --- | ---: |
| `0adc1d023e5e85dab2192168adf7ccd7` | Sharp Memorial | $1.00 (5), $1.15 (4) | 183 |
| `8c7564adc711d4785af6eb781cae2ec4` | Sharp Chula Vista | $1.00 (7), $1.15 (7) | 472 |
| `9c77daffb444651536ec9eb0070b076e` | Sharp Grossmont | $1.15 (6), $1.00 (5), $1.30 (3) | 467 |
| `a7632246c93772dcfbec1af388cc5e0f` | Sharp Coronado | $1.00 (7), $1.15 (5), $1.10 (3) | 494 |

**How sharp the boundary is:** 6 other price lists have a value under $2 on a service with a gross charge over $100, and in each case the value appears on only 1 service. The rule therefore catches the same 4 lists at any threshold from 2 to 5 services. A dbt test (`assert_nondollar_lists_reviewed`) fails if the flagged set ever changes.

**Effect:** 40 of the 1,616 flagged rows had been comparable (25 commercial). Each Sharp hospital has only this one price list, so all 4 leave the price analysis: the primary sample goes from 1,697 rows and 204 hospitals to 1,684 rows and 200 hospitals. They still count in San Diego County's HHI, which uses beds. Sensitivity check S14 keeps these lists.

## Bed counts (`int_hospital_beds`)

Built 2026-12-17. The main bed count is POS certified beds (CMS Provider of Services, Q3 2026). The IPPS FY 2026 impact file beds are a cross-check. A hospital is flagged when the two differ by more than 20% of the POS count.

| | Hospitals |
| --- | ---: |
| California CMS hospitals | 378 |
| With POS certified beds | 377 (Loma Linda VA is not in the POS hospital file) |
| Acute care with both counts | 273 |
| … differ by more than 20% | 106 (IPPS lower: 76, higher: 30) |
| … differ by more than 50% | 26 |

Median IPPS/POS ratio: 0.94. Correlation of the log counts: 0.91.

**Why the counts differ.** The two files count different things:
- **POS: certified beds.** These are the beds the state survey agency certified for Medicare at the hospital's last survey. They are close to the licensed maximum.
- **IPPS: average available beds from the cost report.** This is bed days available ÷ days in the cost report period. Beds that are not staffed or not in service for part of the year count less. Units paid outside IPPS, such as psychiatric and rehabilitation units, skilled nursing beds and nursery, are left out.

So IPPS running lower is expected: it is lower for 76 of the 106 flagged hospitals, and the median ratio is 0.94. The cases where IPPS is higher are more likely a CCN that covers several campuses, or a change in beds since the last survey. POS stays the main count because it covers critical access hospitals and the county HHI needs one source for every hospital. A sensitivity check refits the main model with log(IPPS beds) for acute care hospitals (PLAN.md section 8).

**No longer active in POS** (they keep their POS beds and are flagged with `pos_is_active = false`). On 2026-12-17 the POS Q3 2026 file had no active record at any of the three UCI Health addresses, searched by exact address and by street number plus ZIP. So they have no new CCN yet. CMS General Information (2026-12-15) still lists all three under these CCNs, with star ratings. They are not in Trilliant's price data, so `ccn_overrides.csv` (keyed by Trilliant facility) is unchanged. Recheck with the next POS quarter.

| CCN | Hospital | POS certified beds |
| --- | --- | ---: |
| 050551 | Uci Health - Los Alamitos | 146 |
| 050570 | Uci Health - Fountain Valley | 389 |
| 050581 | Uci Health-Lakewood | 170 |
| 050726 | Stanislaus Surgical Hospital | 23 |

**Hospitals whose counts differ by more than 20%.** Refresh from `dbt/` with `dbt show --select beds_cross_check --limit 200`.

| CCN | Hospital | POS certified beds | IPPS beds | Difference (% of POS) |
| --- | --- | ---: | ---: | ---: |
| 050382 | EMANATE HEALTH INTER-COMMUNITY HOSPITAL | 193 | 481 | 149% |
| 050609 | KAISER FOUNDATION HOSPITAL - ORANGE COUNTY - ANAHEIM | 261 | 526 | 102% |
| 050767 | KAISER FOUNDATION HOSPITAL - VACAVILLE | 72 | 144 | 100% |
| 050777 | KAISER FOUNDATION HOSPITAL - SAN LEANDRO | 108 | 216 | 100% |
| 050107 | MARIAN REGIONAL MEDICAL CENTER | 132 | 238 | 80% |
| 050717 | LAC/RANCHO LOS AMIGOS NATIONAL REHABILITATION  CTR | 289 | 58 | 80% |
| 050067 | OAK VALLEY HOSPITAL DISTRICT | 144 | 35 | 76% |
| 050222 | SHARP CHULA VISTA MEDICAL CENTER | 206 | 349 | 69% |
| 050782 | CASA COLINA HOSPITAL | 99 | 31 | 69% |
| 050763 | L A DOWNTOWN MEDICAL CENTER | 187 | 315 | 68% |
| 050367 | NORTHBAY MEDICAL CENTER | 123 | 204 | 66% |
| 050110 | LOMPOC VALLEY MEDICAL CENTER | 170 | 60 | 65% |
| 050357 | GOLETA VALLEY COTTAGE HOSPITAL | 67 | 24 | 64% |
| 050234 | SHARP CORONADO HOSPITAL AND HLTHCR CTR | 158 | 59 | 63% |
| 050078 | PROVIDENCE LITTLE CO OF MARY MED CTR SAN PEDRO | 259 | 97 | 63% |
| 050320 | HIGHLAND HOSPITAL | 613 | 232 | 62% |
| 050546 | PORTERVILLE DEVELOPMENTAL CENTER | 44 | 17 | 61% |
| 050457 | UCSF HEALTH STANYAN HOSPITAL | 275 | 110 | 60% |
| 050090 | SONOMA VALLEY HOSPITAL | 56 | 24 | 57% |
| 050301 | ADVENTIST HEALTH UKIAH VALLEY | 111 | 50 | 55% |
| 050425 | KAISER FOUNDATION HOSPITAL - SACRAMENTO | 628 | 283 | 55% |
| 050211 | ALAMEDA HOSPITAL | 145 | 66 | 54% |
| 050191 | ST MARY MEDICAL CENTER | 539 | 253 | 53% |
| 050704 | MISSION COMMUNITY HOSPITAL | 96 | 145 | 51% |
| 050283 | STANFORD HEALTH CARE TRI-VALLEY | 110 | 166 | 51% |
| 050140 | KAISER FOUNDATION HOSPITAL FONTANA/ONTARIO | 438 | 659 | 50% |
| 050115 | PALOMAR HEALTH DOWNTOWN CAMPUS | 583 | 292 | 50% |
| 050289 | AHMC SETON MEDICAL CENTER | 126 | 188 | 49% |
| 050512 | KAISER FOUNDATION HOSPITAL - FREMONT | 193 | 100 | 48% |
| 050390 | HEMET GLOBAL MEDICAL CENTER | 433 | 230 | 47% |
| 050089 | COMMUNITY HOSPITAL OF SAN BERNARDINO | 347 | 185 | 47% |
| 050557 | MEMORIAL MEDICAL CENTER | 275 | 403 | 47% |
| 050298 | BARSTOW COMMUNITY HOSPITAL | 56 | 30 | 46% |
| 050567 | PROVIDENCE MISSION HOSPITAL | 565 | 303 | 46% |
| 050528 | MEMORIAL HOSPITAL LOS BANOS | 48 | 26 | 46% |
| 050668 | LAGUNA HONDA HOSPITAL & REHABILITATION CENTER | 11 | 6 | 45% |
| 050158 | ENCINO HOSPITAL MEDICAL CENTER | 150 | 82 | 45% |
| 050195 | WASHINGTON HOSPITAL | 265 | 384 | 45% |
| 050744 | ANAHEIM GLOBAL MEDICAL CENTER | 184 | 103 | 44% |
| 050305 | ALTA BATES SUMMIT MEDICAL CENTER - ALTA BATES CAMP | 555 | 315 | 43% |
| 050047 | CALIFORNIA PACIFIC MEDICAL CENTER- VAN NESS CAMPUS | 480 | 274 | 43% |
| 050468 | MEMORIAL HOSPITAL OF GARDENA | 180 | 103 | 43% |
| 050179 | EMANUEL MEDICAL CENTER | 354 | 209 | 41% |
| 050776 | COLLEGE MEDICAL CENTER | 157 | 221 | 41% |
| 050353 | PROVIDENCE LITTLE COMPANY OF MARY MED CTR TORRANCE | 242 | 338 | 40% |
| 050127 | WOODLAND MEMORIAL HOSPITAL | 122 | 74 | 39% |
| 050136 | PETALUMA VALLEY HOSPITAL | 97 | 59 | 39% |
| 050747 | COASTAL COMMUNITIES HOSPITAL | 178 | 109 | 39% |
| 050028 | MAD RIVER COMMUNITY HOSPITAL | 80 | 49 | 39% |
| 050526 | HUNTINGTON BEACH HOSPITAL | 131 | 82 | 37% |
| 050131 | NOVATO COMMUNITY HOSPITAL | 75 | 47 | 37% |
| 050239 | GLENDALE ADVENTIST MEDICAL CENTER | 515 | 323 | 37% |
| 050042 | ST ELIZABETH COMMUNITY HOSPITAL | 76 | 49 | 36% |
| 050038 | SANTA CLARA VALLEY MEDICAL CENTER | 1337 | 863 | 35% |
| 050498 | SUTTER AUBURN FAITH HOSPITAL | 97 | 64 | 34% |
| 050549 | LOS ROBLES HOSPITAL & MEDICAL CENTER | 231 | 309 | 34% |
| 050128 | TRI-CITY MEDICAL CENTER | 397 | 263 | 34% |
| 050043 | ALTA BATES SUMMIT MEDICAL CENTER | 569 | 378 | 34% |
| 050329 | CORONA REGIONAL MEDICAL CENTER | 240 | 160 | 33% |
| 050113 | SAN MATEO MEDICAL CENTER | 103 | 69 | 33% |
| 050137 | KAISER FOUNDATION HOSPITAL - PANORAMA CITY | 325 | 218 | 33% |
| 050257 | GOOD SAMARITAN HOSPITAL, LP | 64 | 43 | 33% |
| 050608 | ADVENTIST HEALTH DELANO | 156 | 105 | 33% |
| 050017 | MERCY GENERAL HOSPITAL | 419 | 283 | 32% |
| 050624 | HENRY MAYO NEWHALL  HOSPITAL | 238 | 315 | 32% |
| 050764 | SHASTA REGIONAL MEDICAL CENTER | 191 | 130 | 32% |
| 050360 | MARINHEALTH MEDICAL CENTER | 235 | 310 | 32% |
| 050380 | GOOD SAMARITAN HOSPITAL | 474 | 324 | 32% |
| 050132 | SAN GABRIEL VALLEY MEDICAL CENTER | 273 | 187 | 32% |
| 050072 | KAISER FOUNDATION HOSPITAL - WALNUT CREEK | 362 | 249 | 31% |
| 050376 | LAC/HARBOR-UCLA MED CENTER | 538 | 374 | 30% |
| 050077 | SCRIPPS MERCY HOSPITAL | 700 | 487 | 30% |
| 050351 | TORRANCE MEMORIAL MEDICAL CENTER | 380 | 493 | 30% |
| 050573 | EISENHOWER MEDICAL CENTER | 289 | 374 | 29% |
| 050180 | JOHN MUIR MEDICAL CENTER - WALNUT CREEK CAMPUS | 296 | 382 | 29% |
| 050740 | CEDAR-SINAI MARINA DEL REY HOSPITAL | 145 | 103 | 29% |
| 050438 | HUNTINGTON HOSPITAL | 625 | 444 | 29% |
| 050290 | SAINT JOHN'S HEALTH CENTER | 317 | 229 | 28% |
| 050291 | SUTTER SANTA ROSA REGIONAL HOSPITAL | 170 | 124 | 27% |
| 050116 | NORTHRIDGE HOSPITAL MEDICAL CENTER | 435 | 318 | 27% |
| 050755 | SHERMAN OAKS HOSPITAL | 153 | 112 | 27% |
| 050082 | ST JOHNS REGIONAL MEDICAL CENTER | 243 | 308 | 27% |
| 050739 | CENTINELA HOSPITAL MEDICAL CENTER | 346 | 256 | 26% |
| 050169 | PIH HEALTH HOSPITAL-WHITTIER | 547 | 405 | 26% |
| 050073 | KAISER FOUNDATION HOSPITAL AND REHAB CENTER | 248 | 184 | 26% |
| 050677 | KAISER FOUNDATION HOSPITAL - WOODLAND HILLS | 218 | 274 | 26% |
| 050040 | LAC/OLIVE VIEW-UCLA MEDICAL CENTER | 324 | 241 | 26% |
| 050636 | PALOMAR MEDICAL CENTER POWAY | 95 | 119 | 25% |
| 050394 | COMMUNITY MEMORIAL HOSPITAL - VENTURA | 242 | 181 | 25% |
| 050224 | HOAG MEMORIAL HOSPITAL PRESBYTERIAN | 409 | 512 | 25% |
| 050276 | CONTRA COSTA REGIONAL MEDICAL CENTER | 164 | 124 | 24% |
| 050426 | WEST ANAHEIM MEDICAL CENTER | 219 | 167 | 24% |
| 050784 | ADVENTIST HEALTH TULARE | 59 | 73 | 24% |
| 050603 | MEMORIALCARE SADDLEBACK MEDICAL CENTER | 325 | 248 | 24% |
| 050228 | ZUCKERBERG SAN FRANCISCO GENERAL HOSP & TRAUMA CTR | 367 | 284 | 23% |
| 050069 | PROVIDENCE ST. JOSEPH HOSPITAL | 426 | 330 | 23% |
| 050485 | MEMORIALCARE LONG BEACH MEDICAL CENTER | 528 | 411 | 22% |
| 050104 | SAINT FRANCIS MEDICAL CENTER | 448 | 354 | 21% |
| 050133 | ADVENTIST HEALTH AND RIDEOUT | 173 | 209 | 21% |
| 050058 | GLENDALE MEM HOSPITAL & HLTH CENTER | 304 | 241 | 21% |
| 050145 | COMMUNITY HOSPITAL OF THE MONTEREY PENINSULA | 286 | 227 | 21% |
| 050231 | POMONA VALLEY HOSPITAL MEDICAL CENTER | 435 | 346 | 20% |
| 050139 | KAISER FOUNDATION HOSPITAL - DOWNEY | 352 | 424 | 20% |
| 050417 | SUTTER COAST HOSPITAL | 49 | 39 | 20% |
| 050393 | PIH HEALTH DOWNEY HOSPITAL | 167 | 133 | 20% |
| 050696 | KECK HOSPITAL OF USC | 261 | 314 | 20% |

## Tests

`dbt build` runs 83 data tests on keys, links between tables, accepted values, row counts and crosswalk rules, and builds 2 seeds and 11 models. All pass (2026-12-17).
