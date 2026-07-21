-- Intermediate: entity resolution
--
-- The problem this solves: the same real-world business can exist as more than
-- one account_id ("Acme Inc", "ACME INC.", "Acme Incorporated"). Deduplicating
-- rows with SELECT DISTINCT does nothing here, because these are NOT duplicate
-- rows -- they are different account_ids that should resolve to one entity.
--
-- Approach: normalize each account name (lowercase, strip common legal suffixes
-- and punctuation) and group accounts that share a normalized name. The FIRST
-- account_id created (earliest created_date) within a group becomes the
-- canonical_account_id that all others map to.
--
-- This is intentionally a simple, explainable heuristic, not a fuzzy-matching
-- library -- in a real system you'd graduate to trigram similarity or an
-- external entity-resolution service, and that tradeoff is called out in the
-- README under "What I'd do differently."

with accounts as (
    select * from {{ ref('stg_accounts') }}
),

-- Strip common legal suffixes and punctuation so "Acme Inc." and "Acme" match
normalized as (
    select
        account_id,
        account_name,
        created_date,
        region,
        trim(
            regexp_replace(
                regexp_replace(account_name_normalized, '[.,]', '', 'g'),
                '\s+(inc|llc|corp|ltd|incorporated)\.?$', '', 'g'
            )
        ) as match_key
    from accounts
),

grouped as (
    select
        *,
        -- earliest-created account in each match-key group is treated as canonical
        first_value(account_id) over (
            partition by match_key
            order by created_date asc, account_id asc
            rows between unbounded preceding and unbounded following
        ) as canonical_account_id,
        count(*) over (partition by match_key) as accounts_in_group
    from normalized
)

select
    account_id,
    canonical_account_id,
    account_name,
    match_key,
    region,
    created_date,
    accounts_in_group,
    (accounts_in_group > 1) as is_part_of_duplicate_group,
    (account_id != canonical_account_id) as is_duplicate_record
from grouped
