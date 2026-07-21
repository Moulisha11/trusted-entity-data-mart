with source as (
    select * from {{ ref('raw_workflow_events') }}
)

select
    event_id,
    request_id,
    event_type,
    cast(event_at as timestamp) as event_at
from source
