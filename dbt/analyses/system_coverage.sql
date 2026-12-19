-- System-cluster coverage (AHRQ system, override or corporate parent) of the primary-model sample (PLAN.md sections 5 and 9).
-- Run from dbt/: dbt show --select system_coverage --limit 100

with sample as (
    select distinct h.*
    from {{ ref('int_hospital_service_commercial') }} as s
    join {{ ref('int_hospital_covariates') }} as h using (ccn)
    where h.hospital_type = 'Acute Care Hospitals'
      and s.in_quality_model
      and h.has_rating
      and h.beds is not null
      and h.county_income is not null
)

select
    case system_cluster_source
        when 'ahrq_system' then health_sys_name
        when 'corporate_parent' then corp_parent_name || ' (corporate parent)'
        else '(independent: own cluster)'
    end as system_cluster,
    count(*) as hospitals,
    count(distinct system_cluster_id) as clusters,
    count(*) filter (where is_safety_net) as safety_net,
    count(*) filter (where is_rural) as rural
from sample
group by 1
order by hospitals desc, system_cluster
