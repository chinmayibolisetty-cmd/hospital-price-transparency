-- One row per service: how many comparable rates there are, and how they spread across
-- hospitals. Negotiated facility rates, not what a patient pays.
-- "Hospital" means price list until the CMS crosswalk exists.

with hospital_medians as (
    -- One value per hospital first, so a hospital with hundreds of payer rows counts
    -- the same as one with a few.
    select code, price_list_id, count(*) as rows, median(negotiated_dollar) as hospital_median
    from {{ ref('stg_prices') }}
    where is_comparable_dollar
    group by all
)

select
    s.code,
    s.code_type,
    s.service,
    s.code_billing_note,
    s.in_quality_model,
    coalesce(sum(h.rows), 0)::bigint as comparable_rows,
    count(h.price_list_id) as hospitals,
    -- Fewer than 30 hospitals is too few to describe the spread reliably.
    count(h.price_list_id) < 30 as is_thin,
    -- 10th and 90th percentiles rather than min and max, which single errors can set.
    round(quantile_cont(h.hospital_median, 0.10), 2) as p10_hospital_median,
    round(median(h.hospital_median), 2) as median_hospital_median,
    round(quantile_cont(h.hospital_median, 0.90), 2) as p90_hospital_median
from {{ ref('services') }} as s
left join hospital_medians as h using (code)
group by all
