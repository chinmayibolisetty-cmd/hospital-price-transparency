-- One row per California CMS hospital (CCN): main bed count and a cross-check.
--
-- Main count: POS certified beds. POS covers every Medicare hospital, including
-- critical access hospitals, so the same source serves both log(beds) and county HHI.
-- Cross-check: IPPS impact file beds, which exist only for IPPS (acute care) hospitals.
--
-- The two sources measure beds differently (POS: certified beds at the last survey;
-- IPPS: beds from cost reports used for payment), so some gap is expected. A gap over
-- 20% of the POS count is flagged for review, not corrected: 20% is large enough to
-- ignore routine differences in counting, but small enough to catch a hospital whose
-- size category would change, or a CCN that points to the wrong facility.

with cms as (
    select ccn, hospital_name, hospital_type, county
    from {{ ref('stg_cms_hospitals') }}
    where state = 'CA'
),

pos as (
    select ccn, certified_beds, is_active
    from {{ ref('stg_pos_hospitals') }}
),

ipps as (
    select ccn, ipps_beds
    from {{ ref('stg_ipps_impact') }}
)

select
    cms.ccn,
    cms.hospital_name,
    cms.hospital_type,
    cms.county,
    pos.ccn is not null as in_pos,
    pos.is_active as pos_is_active,
    ipps.ccn is not null as in_ipps,
    pos.certified_beds as pos_certified_beds,
    ipps.ipps_beds,
    -- Zero certified beds is not a usable size, so it becomes null rather than log(0).
    nullif(pos.certified_beds, 0) as beds,
    case
        when nullif(pos.certified_beds, 0) is not null and ipps.ipps_beds is not null
            then abs(ipps.ipps_beds - pos.certified_beds) / pos.certified_beds::double
    end as beds_pct_diff,
    coalesce(
        abs(ipps.ipps_beds - pos.certified_beds) / nullif(pos.certified_beds, 0)::double > 0.20,
        false
    ) as beds_differ_over_20pct
from cms
left join pos on cms.ccn = pos.ccn
left join ipps on cms.ccn = ipps.ccn
