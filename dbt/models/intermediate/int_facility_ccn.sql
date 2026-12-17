-- One row per Trilliant facility with its CMS Certification Number (CCN), if any.
-- Hand-checked overrides replace automatic matches.

with matches as (
    select *, facility_id::uuid as facility_uuid
    from {{ source('matching', 'facility_ccn_matches') }}
),

joined as (
    select
        f.facility_id,
        f.price_list_id,
        f.hospital_name,
        coalesce(o.ccn, m.ccn) as ccn,
        case when o.ccn is not null then 'manual_override' else coalesce(m.method, 'none') end
            as match_method,
        case when o.ccn is not null then 'matched' else coalesce(m.outcome, 'unmatched') end
            as match_outcome,
        o.reason as override_reason,
        case when o.ccn is null then m.score end as name_score
    from {{ ref('stg_facilities') }} as f
    left join matches as m on m.facility_uuid = f.facility_id
    left join {{ ref('ccn_overrides') }} as o on o.facility_id::uuid = f.facility_id
)

select
    joined.*,
    c.ccn is not null as ccn_in_cms,
    c.hospital_type as cms_hospital_type,
    -- Usable for analysis: a CCN that CMS rates, from an ID match or a hand check.
    -- "names differ" matches are kept: their license or NPI matched, and the names are
    -- renames or owners' names (El Centro -> Imperial Valley Health). The three that
    -- were wrong are fixed in ccn_overrides.
    c.ccn is not null
        and match_outcome in ('matched', 'review: names differ') as is_usable
from joined
left join {{ ref('stg_cms_hospitals') }} as c using (ccn)
