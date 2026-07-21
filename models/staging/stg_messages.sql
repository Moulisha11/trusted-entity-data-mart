with source as (
    select * from {{ ref('raw_messages') }}
)

select
    message_id,
    request_id,
    cast(sent_at as timestamp) as sent_at,
    sender_type,
    trim(message_text) as message_text,
    -- surface-level signal used later by int_ai_review_flags:
    -- does the message contain ambiguous phrasing that a human, not a model,
    -- would need context to resolve?
    case
        when lower(message_text) like '%same issue as last time%' then true
        when lower(message_text) like '%not sure which account%' then true
        when lower(message_text) like '%our usual site%' then true
        else false
    end as contains_ambiguous_reference
from source
