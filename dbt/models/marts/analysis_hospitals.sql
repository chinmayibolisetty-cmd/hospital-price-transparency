-- One row per California CMS hospital: every hospital-level variable the models use
-- (PLAN.md sections 4-5), with county HHI. Read by analysis/run_models.py.

select
    h.*,
    hhi.county_hhi,
    hhi.n_units as county_hhi_units,
    hhi.n_hospitals as county_hhi_hospitals,
    -- coalesce: a hospital with no AHRQ system is not Kaiser (null would drop it in S10).
    coalesce(h.health_sys_name = 'Kaiser Permanente', false) as is_kaiser,
    coalesce(pl.n_price_lists, 0) as n_price_lists_linked
from {{ ref('int_hospital_covariates') }} as h
left join {{ ref('int_county_hhi') }} as hhi using (county_fips)
left join (
    select ccn, count(distinct price_list_id) as n_price_lists
    from {{ ref('int_facility_ccn') }}
    where is_usable
    group by 1
) as pl using (ccn)
