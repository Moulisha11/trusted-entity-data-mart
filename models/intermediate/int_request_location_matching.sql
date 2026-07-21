-- Intermediate: request-location matching
--
-- A request can carry a location_id that looks valid (it exists in raw_locations)
-- but actually belongs to a DIFFERENT account than the one on the request. This
-- is the "technically valid, operationally wrong" problem: the join succeeds,
-- the field isn't null, and a naive report would call this row complete.

with requests as (
    select * from {{ ref('stg_service_requests') }}
),

locations as (
    select * from {{ ref('stg_locations') }}
),

joined as (
    select
        r.request_id,
        r.account_id as request_account_id,
        r.location_id,
        l.account_id as location_actual_account_id
    from requests r
    left join locations l on r.location_id = l.location_id
)

select
    request_id,
    request_account_id,
    location_id,
    location_actual_account_id,
    case
        when location_id is null then 'missing'
        when location_actual_account_id is null then 'location_not_found'
        when location_actual_account_id != request_account_id then 'mismatched_account'
        else 'valid'
    end as location_match_status
from joined
