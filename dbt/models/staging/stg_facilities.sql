-- One row per current California facility. Several facilities can share one price list.

with cleaned as (
    select
        *,
        -- The first run of digits; files add text such as 'license_', '|CA' or '_CA'.
        nullif(regexp_extract(license_number, '(\d+)', 1), '') as license_digits,
        coalesce(
            nullif(enriched_hospital_address, 'Not provided'), hospital_address[1]
        ) as published_address
    from {{ source('trilliant', 'facilities') }}
)

select
    internal_id as facility_id,
    price_list_id,
    is_representative,
    facilities_sharing_list,
    trim(hospital_name) as hospital_name,
    array_to_string(location_name, '; ') as location_name,
    published_address,
    nullif(enriched_hospital_city, 'Not provided') as published_city,
    directory_street_line_1 as directory_address,
    directory_city,
    hospital_state as state,
    -- Fall back to the ZIP code at the end of the published address.
    coalesce(
        directory_zip_code,
        nullif(regexp_extract(published_address, '(\d{5})(-\d{4})?\s*$', 1), '')
    ) as zip_code,
    license_number as license_number_raw,
    -- California licenses have nine digits; some files drop the leading zero.
    case
        when length(license_digits) = 9 then license_digits
        when length(license_digits) = 8 then '0' || license_digits
    end as license_number,
    -- Some files put a CMS Certification Number (05xxxx in California) in this field.
    case when regexp_full_match(license_digits, '05\d{4}') then license_digits end
        as ccn_in_license_field,
    case when len(type_2_npi) > 0 then type_2_npi end as npi_published,
    case when len(directory_organization_npis) > 0 then directory_organization_npis end
        as npi_directory,
    directory_organization_name,
    directory_match_tier,
    mrf_url,
    mrf_effective_date,
    run_date as crawl_date,
    mrf_effective_date < run_date - interval 12 month as is_stale_file
from cleaned
