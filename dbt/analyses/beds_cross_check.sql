-- Hospitals whose IPPS bed count differs from POS certified beds by more than 20%.
-- Run from dbt/: dbt show --select beds_cross_check --limit 200
select
    ccn,
    hospital_name,
    pos_certified_beds,
    ipps_beds,
    round(100 * beds_pct_diff) as pct_diff
from {{ ref('int_hospital_beds') }}
where beds_differ_over_20pct
order by beds_pct_diff desc, ccn
