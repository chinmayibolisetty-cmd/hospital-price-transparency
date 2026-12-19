-- One row per service: how many comparable rates there are, and how they spread across
-- CMS hospitals (CCNs). Negotiated facility rates, not what a patient pays.
-- Built on hospital_service_prices, so a hospital with several price lists (for example
-- two Kaiser campuses) counts once, and only usable crosswalk matches (including the
-- "names differ" ones) are included. Price lists without a usable CCN are left out.

select
    s.code,
    s.code_type,
    s.service,
    s.code_billing_note,
    s.in_quality_model,
    coalesce(sum(h.n_comparable_rates), 0)::bigint as comparable_rows,
    -- One median per hospital first, so a hospital with hundreds of payer rows counts
    -- the same as one with a few.
    count(h.ccn) as hospitals,
    -- Fewer than 30 hospitals is too few to describe the spread reliably.
    count(h.ccn) < 30 as is_thin,
    -- 10th and 90th percentiles rather than min and max, which single errors can set.
    round(quantile_cont(h.median_rate, 0.10), 2) as p10_hospital_median,
    round(median(h.median_rate), 2) as median_hospital_median,
    round(quantile_cont(h.median_rate, 0.90), 2) as p90_hospital_median
from {{ ref('services') }} as s
left join {{ ref('hospital_service_prices') }} as h using (code)
group by all
