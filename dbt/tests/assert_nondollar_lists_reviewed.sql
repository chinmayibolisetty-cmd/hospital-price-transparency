-- The non-dollar price list rule (plan amendment preregistration-v3) was reviewed when it
-- caught exactly these 4 Sharp lists. A refresh that catches any other list, or no longer
-- catches one of these, fails here so the change is reviewed before it reaches a model.
with caught as (
    select distinct price_list_id from {{ ref('stg_prices') }} where is_nondollar_price_list
),

reviewed as (
    select * from (values
        ('0adc1d023e5e85dab2192168adf7ccd7'),  -- Sharp Memorial Hospital
        ('8c7564adc711d4785af6eb781cae2ec4'),  -- Sharp Chula Vista Medical Center
        ('9c77daffb444651536ec9eb0070b076e'),  -- Grossmont Hospital
        ('a7632246c93772dcfbec1af388cc5e0f')   -- Sharp Coronado Hospital
    ) t(price_list_id)
)

select coalesce(c.price_list_id, r.price_list_id) as price_list_id
from caught as c
full join reviewed as r using (price_list_id)
where c.price_list_id is null or r.price_list_id is null
