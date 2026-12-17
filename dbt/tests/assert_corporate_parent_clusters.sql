-- The corporate-parent rule (PLAN.md section 5) was approved for AHMC and KPC only.
-- Fails if it selects any other parent, or if either drops out, so a data refresh
-- cannot silently widen or narrow the deviation from the AHRQ definition.
with selected as (
    select distinct corp_parent_name
    from {{ ref('int_hospital_covariates') }}
    where system_cluster_source = 'corporate_parent'
),

expected as (
    select * from (values ('AHMC HEALTHCARE INC'), ('KPC HEALTHCARE INC')) t(corp_parent_name)
)

select coalesce(s.corp_parent_name, e.corp_parent_name) as corp_parent_name
from selected as s
full join expected as e using (corp_parent_name)
where s.corp_parent_name is null or e.corp_parent_name is null
