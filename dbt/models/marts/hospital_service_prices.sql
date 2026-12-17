-- One row per CMS hospital (CCN) and service: the analysis grain.
-- Comparable rates from every price list linked to the CCN are pooled. A hospital with
-- several lists (for example two Kaiser campuses) therefore counts once.
-- Negotiated facility rates, not what a patient pays.

with ccn_price_lists as (
    select distinct ccn, price_list_id
    from {{ ref('int_facility_ccn') }}
    where is_usable
),

linked as (
    select ccn, count(*) as n_price_lists_linked
    from ccn_price_lists
    group by 1
)

select
    l.ccn,
    p.code,
    p.code_type,
    any_value(p.service) as service,
    any_value(p.code_billing_note) as code_billing_note,
    any_value(p.in_quality_model) as in_quality_model,
    count(distinct p.price_list_id) as n_price_lists,
    any_value(linked.n_price_lists_linked) as n_price_lists_linked,
    count(*) as n_comparable_rates,
    count(distinct p.payer_name) as n_payers,
    -- Median and quartiles: payer rates are skewed, and a few high ones would move a mean.
    round(quantile_cont(p.negotiated_dollar, 0.25), 2) as p25_rate,
    round(median(p.negotiated_dollar), 2) as median_rate,
    round(quantile_cont(p.negotiated_dollar, 0.75), 2) as p75_rate
from ccn_price_lists as l
join {{ ref('stg_prices') }} as p
    on p.price_list_id = l.price_list_id and p.is_comparable_dollar
join linked using (ccn)
group by l.ccn, p.code, p.code_type
