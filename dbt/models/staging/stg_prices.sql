-- One row per published rate. Professional (physician) rows are dropped because
-- physician fees are out of scope; everything else is kept and flagged.
-- These are negotiated facility rates, not what a patient pays.

with hashed as (
    select *, md5(to_json(src)::varchar) as row_hash
    from {{ source('trilliant', 'prices') }} as src
    where billing_class is distinct from 'professional'
),

measured as (
    select
        *,
        -- Identical rows get copy numbers 1, 2, 3..., which also makes the row ID unique.
        row_number() over (partition by row_hash) as copy_number,
        -- Median, not mean: a few placeholder prices such as $9,999,999 would pull a mean up.
        -- Grouped by setting because inpatient rates run higher. 'both' is its own group.
        -- $0 rates are left out because they are not prices.
        median(standard_charge_dollar) filter (standard_charge_dollar > 0)
            over (partition by code, setting) as service_setting_median
    from hashed
),

flagged as (
    select
        *,
        case methodology
            when 'fee schedule' then 'fee_schedule'
            when 'case rate' then 'case_rate'
            when 'per diem' then 'per_diem'
            when 'percent of total billed charges' then 'percent_of_charges'
            when 'other' then 'other'
            else coalesce('unmapped: ' || methodology, 'missing')
        end as rate_basis,
        billing_class is null as billing_class_unknown,
        mrf_effective_date < crawl_date - interval 12 month as is_stale_file,
        standard_charge_dollar is null as is_missing_dollar,
        -- Under $1 is too low for any of these services; many are $0.01 placeholders.
        coalesce(standard_charge_dollar < 1, false) as is_under_1_dollar,
        -- 50x is deliberately loose, to catch likely errors and not ordinary price variation.
        coalesce(standard_charge_dollar > 50 * service_setting_median, false)
            as is_over_50x_median,
        -- Mirror of the 50x rule, added by plan amendment preregistration-v2 (2026-12-17):
        -- under 1/50 of the median is too low to be a price for the service. Sharp files
        -- put multiplier-like values (1.00, 1.15, 1.30) in the dollar field.
        coalesce(standard_charge_dollar < service_setting_median / 50, false)
            as is_under_50th_median,
        copy_number > 1 as is_duplicate,
        -- Revenue codes 0960-0989 are professional fee lines. Most of these rows do not say
        -- billing_class = 'professional', so they survive the drop above.
        coalesce(regexp_matches(all_codes, 'RC:09[6-8][0-9]'), false)
            as is_professional_revenue_code
    from measured
),

-- Price lists whose dollar field shows systematic non-dollar values (plan amendment
-- preregistration-v3, 2026-12-17): one dollar value under $2 recurs as a fee-schedule or
-- case-rate amount on 3 or more distinct services that each have a gross charge over
-- $100. No facility price for such a service is under $2, and the same tiny value on
-- several unrelated services reads as a multiplier or percentage, not a price. The whole
-- list is excluded because the problem is how the file uses the field, so values that
-- pass the per-rate rules cannot be trusted either. Catches the same 4 lists (all Sharp)
-- at 2, 3 or 4 services.
nondollar_lists as (
    select distinct price_list_id
    from (
        select price_list_id, standard_charge_dollar, count(distinct code) as n_services
        from flagged
        where rate_basis in ('fee_schedule', 'case_rate')
          and standard_charge_dollar < 2
          and gross_charge > 100
        group by 1, 2
    )
    where n_services >= 3
)

select
    row_hash || '-' || copy_number as price_row_id,
    price_list_id,
    internal_id as facility_id,
    service,
    code,
    code_type,
    s.code_billing_note,
    s.in_quality_model,
    payer_name,
    payer_name_raw,
    payer_parent,
    payer_kind,
    line_of_business,
    plan_name,
    methodology,
    rate_basis,
    standard_charge_dollar as negotiated_dollar,
    standard_charge_percentage as negotiated_percentage,
    standard_charge_algorithm as negotiated_algorithm,
    estimated_amount,
    gross_charge,
    discounted_cash,
    min_negotiated,
    max_negotiated,
    service_setting_median,
    setting,
    billing_class,
    description,
    all_codes,
    additional_generic_notes,
    additional_payer_notes,
    normalization_notes,
    mrf_effective_date,
    crawl_date,
    billing_class_unknown,
    is_stale_file,
    is_missing_dollar,
    is_under_1_dollar,
    is_over_50x_median,
    is_under_50th_median,
    is_duplicate,
    is_professional_revenue_code,
    nd.price_list_id is not null as is_nondollar_price_list,
    -- Fixed prices for a whole service. Per diem is per day and percent of charges depends
    -- on the bill, so neither compares directly. Unknown billing class is still allowed:
    -- excluding it would remove most of the data.
    rate_basis in ('fee_schedule', 'case_rate')
        and not is_missing_dollar
        and not is_under_1_dollar
        and not is_over_50x_median
        and not is_under_50th_median
        and not is_duplicate
        and not is_professional_revenue_code
        and not is_stale_file
        and nd.price_list_id is null as is_comparable_dollar
from flagged
left join nondollar_lists as nd using (price_list_id)
-- Codes are unique in the services seed, so joining on code alone is safe.
left join (
    select code, code_billing_note, in_quality_model from {{ ref('services') }}
) as s using (code)
