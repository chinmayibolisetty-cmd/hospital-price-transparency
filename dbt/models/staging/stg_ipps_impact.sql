-- One row per hospital paid under the Medicare inpatient prospective payment system
-- (IPPS), FY 2026 final rule. Critical access, children's, psychiatric and other
-- excluded hospitals are not in this file, so they have no DSH value here.

select
    "Provider Number" as ccn,
    trim("Name") as ipps_name,
    "FIPS County Code" as county_fips,
    try_cast("Beds" as integer) as ipps_beds,
    -- DSHPCT is the Medicare disproportionate share patient percentage, a fraction (0.25 = 25%).
    try_cast("DSHPCT" as double) as dsh_pct,
    "URGEO" as urban_rural_geo
from {{ source('cms', 'ipps_impact') }}
where "Provider Number" is not null
