-- Pooling at the CCN assumes each price list belongs to one CCN.
select price_list_id, count(distinct ccn) as ccns
from {{ ref('int_facility_ccn') }}
where is_usable
group by 1
having count(distinct ccn) > 1
