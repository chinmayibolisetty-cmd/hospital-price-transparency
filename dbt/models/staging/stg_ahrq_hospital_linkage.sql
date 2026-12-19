-- One row per hospital CCN in the AHRQ Compendium 2023 hospital linkage file.
-- 124 rows have no CCN (mostly VA, military, prison and state hospitals) and are dropped:
-- without a CCN they cannot join to CMS. System assignments are as of 2023.

select
    lpad(trim(ccn), 6, '0') as ccn,
    compendium_hospital_id,
    trim(hospital_name) as ahrq_name,
    hospital_state,
    acutehosp_flag = '1' as is_acute_ahrq,
    nullif(trim(health_sys_id), '') as health_sys_id,
    nullif(trim(health_sys_name), '') as health_sys_name,
    nullif(trim(corp_parent_id), '') as corp_parent_id,
    nullif(trim(corp_parent_name), '') as corp_parent_name,
    nullif(trim(corp_parent_type), '') as corp_parent_type
from {{ source('ahrq', 'hospital_linkage') }}
where nullif(trim(ccn), '') is not null
