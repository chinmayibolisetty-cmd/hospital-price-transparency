-- One row per California CMS hospital (CCN) with the covariates and subgroup flags
-- from PLAN.md section 5, including the AHRQ health system (as of 2023).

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

-- Corporate parents that own 2+ California acute care or critical access hospitals with
-- no AHRQ system ID. 'N/A' is AHRQ's placeholder for "no parent", not a parent. Counting
-- only the hospitals analyzed keeps out VA, military, psychiatric and rehab chains.
-- assert_corporate_parent_clusters pins the parents this selects.
multi_hospital_parents as (
    select a.corp_parent_id
    from cms
    join {{ ref('stg_ahrq_hospital_linkage') }} as a using (ccn)
    left join {{ ref('system_overrides') }} as o using (ccn)
    where cms.hospital_type in ('Acute Care Hospitals', 'Critical Access Hospitals')
      and coalesce(o.health_sys_id, a.health_sys_id) is null
      and a.corp_parent_id is not null
      and a.corp_parent_id != 'N/A'
    group by a.corp_parent_id
    having count(*) >= 2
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
    case when r.primary_ruca is not null then r.primary_ruca >= 4 end as is_rural,
    a.ccn is not null as in_ahrq,
    coalesce(o.health_sys_id, a.health_sys_id) as health_sys_id,
    coalesce(o.health_sys_name, a.health_sys_name) as health_sys_name,
    o.ccn is not null as is_system_override,
    a.corp_parent_id,
    a.corp_parent_name,
    -- Cluster for the system random intercept, clustered SEs and system-level HHI
    -- (PLAN.md section 5), in this order:
    --   1. AHRQ health system, or a hand-checked override (seed system_overrides);
    --   2. a multi-hospital corporate parent, when the hospital has no system ID
    --      (deviation from the AHRQ definition, decided 2026-12-17: AHMC and KPC own
    --      several hospitals that negotiate as a group but are not AHRQ systems);
    --   3. otherwise the hospital is its own cluster.
    case
        when coalesce(o.health_sys_id, a.health_sys_id) is not null
            then coalesce(o.health_sys_id, a.health_sys_id)
        when mp.corp_parent_id is not null then 'corp_parent:' || mp.corp_parent_id
        else 'independent:' || l.ccn
    end as system_cluster_id,
    case
        when coalesce(o.health_sys_id, a.health_sys_id) is not null then 'ahrq_system'
        when mp.corp_parent_id is not null then 'corporate_parent'
        else 'independent'
    end as system_cluster_source
from located as l
cross join dsh_cutoff as c
left join {{ ref('int_hospital_beds') }} as b using (ccn)
left join {{ ref('stg_census_county_income') }} as inc using (county_fips)
left join {{ ref('stg_ruca_zip') }} as r using (zip5)
left join {{ ref('stg_ahrq_hospital_linkage') }} as a using (ccn)
left join {{ ref('system_overrides') }} as o using (ccn)
left join multi_hospital_parents as mp
    on mp.corp_parent_id = a.corp_parent_id
   and coalesce(o.health_sys_id, a.health_sys_id) is null
