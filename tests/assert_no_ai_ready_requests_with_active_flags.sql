-- Custom test: a request marked is_ai_ready = true must have ZERO of the
-- individual review flags set to true.
--
-- Why this test exists: is_ai_ready is a derived boolean built from four
-- underlying flags in int_ai_review_flags. If that derivation logic ever
-- has a bug (an OR that should have been an AND, a flag added upstream but
-- not wired into the final NOT(...) expression), a request could be marked
-- "safe for AI" while it still has an active reason to require a human.
-- That is the exact silent-failure this whole project is built to prevent --
-- a summary column that looks trustworthy while being wrong underneath.
--
-- dbt convention: a singular test returns rows that represent FAILURES.
-- If this query returns any rows, the test fails.

select *
from {{ ref('mart_ai_workflow_readiness') }}
where is_ai_ready = true
  and (
    flag_location_issue
    or flag_account_ambiguity
    or flag_ambiguous_request_text
    or flag_possible_duplicate
  )
