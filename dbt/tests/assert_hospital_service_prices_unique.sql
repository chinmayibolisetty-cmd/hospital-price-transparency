select ccn, code, count(*) as n
from {{ ref('hospital_service_prices') }}
group by 1, 2
having count(*) > 1
