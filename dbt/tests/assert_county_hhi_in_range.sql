-- HHI must lie in (0, 10000], and every acute care hospital in a county with beds
-- must get a value.
select county_fips, county_hhi
from {{ ref('int_county_hhi') }}
where county_hhi <= 0 or county_hhi > 10000.000001
union all
select county_fips, null
from {{ ref('analysis_hospitals') }}
where hospital_type = 'Acute Care Hospitals' and beds is not null and county_hhi is null
