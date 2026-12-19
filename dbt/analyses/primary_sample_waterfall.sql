-- Primary-model sample after each join (PLAN.md sections 2, 5 and 9).
-- Beds and county income are complete-case (rows are dropped when missing).
-- DSH, RUCA and health system define subgroups or clusters and drop nothing;
-- their coverage is counted within the final sample.
-- Run from dbt/: dbt show --select primary_sample_waterfall --limit 50

with base as (
    select s.ccn, s.code, h.*
    from {{ ref('int_hospital_service_commercial') }} as s
    join {{ ref('int_hospital_covariates') }} as h using (ccn)
    where h.hospital_type = 'Acute Care Hospitals'
      and s.in_quality_model
),

steps as (
    select 1 as step, 'Acute care, 10 services, commercial rate (incl. Exchange)' as label, ccn, code from base
    union all
    select 2, '… and a star rating (primary sample before joins)', ccn, code from base where has_rating
    union all
    select 3, '… and POS certified beds', ccn, code from base where has_rating and beds is not null
    union all
    select 4, '… and county income', ccn, code from base
    where has_rating and beds is not null and county_income is not null
),

final as (
    select * from base where has_rating and beds is not null and county_income is not null
),

coverage as (
    select 5 as step, 'In final sample: has DSH (IPPS)' as label,
           count(*) filter (where dsh_pct is not null) as rows,
           count(distinct ccn) filter (where dsh_pct is not null) as hospitals from final
    union all
    select 6, 'In final sample: safety-net (top DSH quartile)',
           count(*) filter (where is_safety_net), count(distinct ccn) filter (where is_safety_net) from final
    union all
    select 7, 'In final sample: has RUCA code',
           count(*) filter (where primary_ruca is not null),
           count(distinct ccn) filter (where primary_ruca is not null) from final
    union all
    select 8, 'In final sample: rural (RUCA 4-10)',
           count(*) filter (where is_rural), count(distinct ccn) filter (where is_rural) from final
)

select step, label, count(*) as rows, count(distinct ccn) as hospitals
from steps
group by step, label
union all
select * from coverage
order by step
