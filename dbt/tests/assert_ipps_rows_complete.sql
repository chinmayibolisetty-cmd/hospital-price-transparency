-- The IPPS impact file has 3,103 hospitals (data/MANIFEST.md), 278 in California.
-- Read as latin1, so no row is dropped: all 3,103 must load, including the 2 Texas rows
-- whose names are not valid UTF-8 (CCN 670128, 670131). California CCNs start with 05 or 55.
with counts as (
    select
        count(*) as n_rows,
        count(*) filter (where left(ccn, 2) in ('05', '55')) as n_california,
        count(*) filter (where ccn in ('670128', '670131')) as n_latin1_rows
    from {{ ref('stg_ipps_impact') }}
)
select *
from counts
where n_rows != 3103 or n_california != 278 or n_latin1_rows != 2
