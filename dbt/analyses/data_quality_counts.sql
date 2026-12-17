-- Counts used in docs/data_quality.md.
-- From dbt/: dbt show --select data_quality_counts --limit 50
select 'kept' as rule, count(*) as n, count(distinct price_list_id) as price_lists from {{ ref('stg_prices') }}
{% for flag in ['billing_class_unknown', 'is_stale_file', 'is_missing_dollar', 'is_under_1_dollar',
                'is_over_50x_median', 'is_duplicate', 'is_comparable_dollar'] %}
union all
select '{{ flag }}', count(*), count(distinct price_list_id) from {{ ref('stg_prices') }} where {{ flag }}
{% endfor %}
union all
select 'rate_basis: ' || rate_basis, count(*), count(distinct price_list_id)
from {{ ref('stg_prices') }} group by rate_basis
