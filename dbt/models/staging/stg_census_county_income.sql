-- One row per California county: ACS 5-year median household income.

select
    county_fips,
    county_name,
    median_household_income,
    acs_year
from {{ source('census', 'county_income') }}
