-- One row per California hospital CCN in the CMS Provider of Services (POS) file.
-- Hospitals whose Medicare participation has ended are kept and flagged (is_active).

select
    ccn,
    trim(facility_name) as pos_name,
    zip_code,
    left(trim(zip_code), 5) as zip5,
    -- FIPS county = 2-digit state + 3-digit county, as in the Census and IPPS files.
    lpad(trim(fips_state), 2, '0') || lpad(trim(fips_county), 3, '0') as county_fips,
    provider_subtype,
    control_type,
    termination_code,
    termination_code = '00' as is_active,  -- 00 = active provider in the POS data dictionary
    -- Certified beds are the main bed count (PLAN.md section 5): POS has them for every
    -- hospital, including critical access hospitals that are not in the IPPS file.
    try_cast(certified_beds as integer) as certified_beds,
    try_cast(total_beds as integer) as total_beds
from {{ source('cms', 'pos_hospitals') }}
