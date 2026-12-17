-- One row per ZIP code: USDA 2020 rural-urban commuting area (RUCA) code.
-- Primary codes 1-3 are metropolitan, 4-6 micropolitan, 7-9 small town, 10 rural.

select
    lpad(trim("ZIPCode"), 5, '0') as zip5,
    "State" as state,
    "ZIPCodeType" as zip_code_type,
    try_cast("PrimaryRUCA" as integer) as primary_ruca,
    "SecondaryRUCA" as secondary_ruca
from {{ source('usda', 'ruca_zip') }}
