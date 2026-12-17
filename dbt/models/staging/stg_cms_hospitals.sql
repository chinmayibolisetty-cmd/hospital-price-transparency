-- One row per CMS hospital, all states. facility_id is the CCN.

select
    facility_id as ccn,
    trim(facility_name) as hospital_name,
    address,
    city,
    state,
    zip_code,
    county,
    hospital_type,
    hospital_ownership,
    emergency_services = 'Yes' as has_emergency_services,
    -- CMS writes Y or leaves this empty, so false means "not designated".
    coalesce(birthing_friendly = 'Y', false) as is_birthing_friendly,
    case when overall_rating != 'Not Available' then overall_rating::integer end
        as overall_rating,
    overall_rating != 'Not Available' as has_rating,
    overall_rating_footnote
from {{ source('cms', 'hospitals') }}
