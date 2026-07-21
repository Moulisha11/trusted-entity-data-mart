with source as (
    select * from {{ ref('raw_service_requests') }}
)

select
    request_id,
    account_id,
    contact_id,
    nullif(trim(location_id), '') as location_id,  -- blank strings become real nulls
    request_type,
    status,
    cast(created_at as timestamp) as created_at,
    nullif(trim(duplicate_of_request_id), '') as duplicate_of_request_id
from source
