-- One row per CMS hospital (CCN) and service with at least one comparable commercial rate.
-- "Commercial" = group Commercial plus Exchange/individual plans (PLAN.md section 3,
-- decided 2026-12-16): both are commercial insurers' products with negotiated rates.
-- The group-only median is kept for the sensitivity check that excludes Exchange plans.
-- Rates from every price list linked to the CCN are pooled, as in hospital_service_prices.
-- Negotiated facility rates, not what a patient pays.

with ccn_price_lists as (
    select distinct ccn, price_list_id
    from {{ ref('int_facility_ccn') }}
    where is_usable
),

rates as (
    select
        l.ccn,
        p.code,
        p.code_type,
        p.service,
        p.in_quality_model,
        p.payer_name,
        p.negotiated_dollar,
        p.line_of_business = 'Exchange/individual' as is_exchange
    from ccn_price_lists as l
    join {{ ref('stg_prices') }} as p
        on p.price_list_id = l.price_list_id
    where p.is_comparable_dollar
      and p.line_of_business in ('Commercial', 'Exchange/individual')
)

select
    ccn,
    code,
    any_value(code_type) as code_type,
    any_value(service) as service,
    any_value(in_quality_model) as in_quality_model,
    count(*) as n_commercial_rates,
    count(*) filter (where is_exchange) as n_exchange_rates,
    count(*) filter (where is_exchange) / count(*)::double as exchange_share,
    count(distinct payer_name) as n_payers,
    -- Median: payer rates within a hospital are skewed, and a few high contracts would move a mean.
    median(negotiated_dollar) as median_commercial_rate,
    -- Sensitivity check: group Commercial only. Null when a hospital lists only Exchange rates.
    median(negotiated_dollar) filter (where not is_exchange) as median_group_commercial_rate
from rates
group by ccn, code
