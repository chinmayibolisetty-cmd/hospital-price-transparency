-- One row per California CMS hospital (CCN) with the covariates and subgroup flags
-- from PLAN.md section 5. Health system (AHRQ) is joined separately once the file is in.

with cms as (
    select *
    from {{ ref('stg_cms_hospitals') }}
    where state = 'CA'
),

pos as (
    select ccn, county_fips, zip5
    from {{ ref('stg_pos_hospitals') }}
),

ipps as (
    select ccn, county_fips, dsh_pct
    from {{ ref('stg_ipps_impact') }}
),

-- Safety-net = top quartile of the DSH patient percentage among California acute care
-- hospitals in the IPPS file. A quartile, not a fixed cutoff, because DSH levels depend
-- on each state's Medicaid program; the top quartile is a common definition in the
-- safety-net literature. DSH exists only for IPPS hospitals (PLAN.md section 5).
dsh_cutoff as (
    select quantile_cont(ipps.dsh_pct, 0.75) as p75
    from cms
    join ipps using (ccn)
    where cms.hospital_type = 'Acute Care Hospitals'
      and ipps.dsh_pct is not null
),

located as (
    select
        cms.*,
        -- County and ZIP come from POS so both describe the same record. POS county FIPS is
        -- used instead of the CMS county name because the CMS file lists at least one
        -- hospital (Hazel Hawkins, Hollister) in the wrong county; IPPS and CMS are fallbacks.
        coalesce(pos.county_fips, ipps.county_fips) as county_fips,
        case
            when pos.county_fips is not null then 'pos'
            when ipps.county_fips is not null then 'ipps'
        end as county_fips_source,
        coalesce(pos.zip5, left(cms.zip_code, 5)) as zip5,
        case when pos.zip5 is not null then 'pos' else 'cms' end as zip5_source,
        ipps.dsh_pct,
        ipps.ccn is not null as in_ipps
    from cms
    left join pos using (ccn)
    left join ipps using (ccn)
)

select
    l.ccn,
    l.hospital_name,
    l.hospital_type,
    l.hospital_ownership,
    -- Three groups because several CMS categories have only 1-2 California hospitals.
    case
        when l.hospital_ownership like 'Voluntary non-profit%' then 'nonprofit'
        when l.hospital_ownership in ('Proprietary', 'Physician') then 'for-profit'
        when l.hospital_ownership like 'Government%'
          or l.hospital_ownership in ('Veterans Health Administration', 'Department of Defense')
            then 'government'
    end as ownership_group,
    l.overall_rating,
    l.has_rating,
    b.beds,
    b.ipps_beds,
    b.beds_differ_over_20pct,
    b.pos_is_active,
    l.county_fips,
    l.county_fips_source,
    inc.median_household_income as county_income,
    inc.acs_year,
    l.in_ipps,
    l.dsh_pct,
    case when l.dsh_pct is not null then l.dsh_pct >= c.p75 end as is_safety_net,
    l.zip5,
    l.zip5_source,
    r.primary_ruca,
    -- Rural = primary RUCA 4-10 (micropolitan, small town or rural), the usual
    -- metropolitan / non-metropolitan split. Codes 1-3 are metropolitan.
    case when r.primary_ruca is not null then r.primary_ruca >= 4 end as is_rural
from located as l
cross join dsh_cutoff as c
left join {{ ref('int_hospital_beds') }} as b using (ccn)
left join {{ ref('stg_census_county_income') }} as inc using (county_fips)
left join {{ ref('stg_ruca_zip') }} as r using (zip5)
