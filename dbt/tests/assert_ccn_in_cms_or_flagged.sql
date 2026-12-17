-- Fails for a CCN that CMS does not have unless the facility is flagged and unusable.
select facility_id, ccn, match_outcome
from {{ ref('int_facility_ccn') }}
where ccn is not null
  and ccn not in (select ccn from {{ ref('stg_cms_hospitals') }})
  and (ccn_in_cms or is_usable or match_outcome = 'matched')
