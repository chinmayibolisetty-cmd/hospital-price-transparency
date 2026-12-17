-- Fails if staging lost or gained any rows beyond the professional ones.
with counts as (
    select
        (select count(*) from {{ source('trilliant', 'prices') }}
         where billing_class is distinct from 'professional') as expected,
        (select count(*) from {{ ref('stg_prices') }}) as actual
)
select * from counts where expected != actual
