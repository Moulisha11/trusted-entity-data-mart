with source as (
    select * from {{ ref('raw_locations') }}
)

select
    location_id,
    account_id,
    trim(site_name) as site_name,
    trim(address) as address,
    trim(city) as city,
    trim(state) as state
from source
