-- The IPPS impact file has 3,103 hospitals (data/MANIFEST.md), 278 in California.
-- ignore_errors skips the 2 Texas rows with invalid UTF-8 in their names (CCN 670128,
-- 670131), so 3,101 rows must remain and no California row may be lost.
-- California CCNs start with 05 or 55.
with counts as (
    select
        count(*) as n_rows,
        count(*) filter (where left(ccn, 2) in ('05', '55')) as n_california,
        count(*) filter (where ccn in ('670128', '670131')) as n_skipped_present
    from {{ ref('stg_ipps_impact') }}
)
select *
from counts
where n_rows != 3101 or n_california != 278 or n_skipped_present != 0
