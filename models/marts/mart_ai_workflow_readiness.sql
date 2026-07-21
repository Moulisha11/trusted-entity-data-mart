-- Mart: AI workflow readiness
--
-- One row per service request. Answers the question a workflow-automation
-- system actually needs answered before acting: "can this be processed
-- automatically, or does the underlying data require a human first?"

with flags as (
    select * from {{ ref('int_ai_review_flags') }}
),

requests as (
    select * from {{ ref('stg_service_requests') }}
)

select
    f.request_id,
    r.request_type,
    f.account_id,
    f.status,
    r.created_at,

    f.is_ai_ready,

    -- human-readable reason list, built from the individual flags -- this is
    -- what a reviewer or a downstream dashboard would actually show a person,
    -- rather than making them interpret four boolean columns themselves.
    array_to_string(
        list_filter(
            [
                case when f.flag_location_issue then 'location_issue' end,
                case when f.flag_account_ambiguity then 'account_ambiguity' end,
                case when f.flag_ambiguous_request_text then 'ambiguous_request_text' end,
                case when f.flag_possible_duplicate then 'possible_duplicate' end
            ],
            x -> x is not null
        ),
        ', '
    ) as review_reasons,

    f.flag_location_issue,
    f.flag_account_ambiguity,
    f.flag_ambiguous_request_text,
    f.flag_possible_duplicate

from flags f
left join requests r on f.request_id = r.request_id
