-- Intermediate: AI review flags
--
-- This model answers one question per request: "if an AI agent were about to
-- act on this request automatically, is there anything about the underlying
-- data that means a human should look at it first?"
--
-- It does NOT judge the request's content (that's a model's job downstream).
-- It only judges whether the DATA underneath the request is trustworthy enough
-- to hand to an automated system -- which is the actual thesis of this project:
-- the output of a routing decision is only as good as the entity data feeding it.

with requests as (
    select * from {{ ref('stg_service_requests') }}
),

location_match as (
    select * from {{ ref('int_request_location_matching') }}
),

entity_res as (
    select * from {{ ref('int_entity_resolution') }}
),

messages_agg as (
    select
        request_id,
        bool_or(contains_ambiguous_reference) as has_ambiguous_message,
        count(*) as message_count
    from {{ ref('stg_messages') }}
    group by request_id
),

flagged as (
    select
        r.request_id,
        r.account_id,
        r.status,
        r.duplicate_of_request_id is not null as is_flagged_duplicate,
        lm.location_match_status,
        er.is_part_of_duplicate_group as account_is_ambiguous_entity,
        coalesce(m.has_ambiguous_message, false) as has_ambiguous_message,
        coalesce(m.message_count, 0) as message_count
    from requests r
    left join location_match lm on r.request_id = lm.request_id
    left join entity_res er on r.account_id = er.account_id
    left join messages_agg m on r.request_id = m.request_id
)

select
    request_id,
    account_id,
    status,
    location_match_status,
    account_is_ambiguous_entity,
    has_ambiguous_message,
    is_flagged_duplicate,
    message_count,

    -- The individual reasons a request needs a human, kept separate so the
    -- mart can report WHY, not just a pass/fail flag.
    (location_match_status in ('missing', 'location_not_found', 'mismatched_account')) as flag_location_issue,
    account_is_ambiguous_entity as flag_account_ambiguity,
    has_ambiguous_message as flag_ambiguous_request_text,
    is_flagged_duplicate as flag_possible_duplicate,

    -- A request is AI-ready only if none of the above flags are true.
    not (
        (location_match_status in ('missing', 'location_not_found', 'mismatched_account'))
        or account_is_ambiguous_entity
        or has_ambiguous_message
        or is_flagged_duplicate
    ) as is_ai_ready

from flagged
