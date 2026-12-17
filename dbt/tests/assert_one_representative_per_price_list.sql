-- Fails if a shared price list has no representative facility, or more than one.
select price_list_id
from {{ ref('stg_facilities') }}
group by 1
having count(*) filter (is_representative) != 1
