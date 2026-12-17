-- One row per California county: hospital market concentration (PLAN.md section 5).
-- HHI = sum over system clusters of (cluster share of county beds)^2 x 10,000.
--  * Units are system clusters (AHRQ system, override or multi-hospital corporate parent),
--    so hospitals in one cluster are combined before squaring: systems negotiate together.
--  * Every California acute care and critical access hospital counts, with or without
--    price data, because market power depends on every competitor in the county.
--  * Beds are POS certified beds, the only size measure available for every hospital.
--    Hospitals whose POS record is inactive but that CMS still lists (3 UCI Health
--    hospitals, Stanislaus Surgical) are kept: CMS lists them as operating.

with hospitals as (
    select ccn, county_fips, system_cluster_id, beds
    from {{ ref('int_hospital_covariates') }}
    where hospital_type in ('Acute Care Hospitals', 'Critical Access Hospitals')
      and beds is not null
      and county_fips is not null
),

units as (
    select county_fips, system_cluster_id, sum(beds) as unit_beds, count(*) as unit_hospitals
    from hospitals
    group by 1, 2
),

counties as (
    select county_fips, sum(unit_beds) as county_beds
    from units
    group by 1
)

select
    u.county_fips,
    count(*) as n_units,
    sum(u.unit_hospitals) as n_hospitals,
    any_value(c.county_beds) as county_beds,
    sum(power(u.unit_beds / c.county_beds::double, 2)) * 10000 as county_hhi
from units as u
join counties as c using (county_fips)
group by u.county_fips
