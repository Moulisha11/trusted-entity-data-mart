-- Mart: ticket routing quality
--
-- Aggregate, business-facing view: what share of requests are actually safe
-- for automated routing, broken out by request type and by reason for
-- requiring review. This is the table a manager or an ops lead would look at
-- to decide whether to expand or pull back automated routing.

with readiness as (
    select * from {{ ref('mart_ai_workflow_readiness') }}
)

select
    request_type,
    count(*) as total_requests,
    sum(case when is_ai_ready then 1 else 0 end) as ai_ready_requests,
    round(100.0 * sum(case when is_ai_ready then 1 else 0 end) / count(*), 1) as pct_ai_ready,

    sum(case when flag_location_issue then 1 else 0 end) as flagged_location_issue,
    sum(case when flag_account_ambiguity then 1 else 0 end) as flagged_account_ambiguity,
    sum(case when flag_ambiguous_request_text then 1 else 0 end) as flagged_ambiguous_text,
    sum(case when flag_possible_duplicate then 1 else 0 end) as flagged_possible_duplicate

from readiness
group by request_type
order by total_requests desc
