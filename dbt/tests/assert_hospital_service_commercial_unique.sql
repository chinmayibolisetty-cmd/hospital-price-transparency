select ccn, code, count(*) as n
from {{ ref('int_hospital_service_commercial') }}
group by 1, 2
having count(*) > 1
