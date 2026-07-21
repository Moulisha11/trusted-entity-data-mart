-- Staging: accounts
-- Intentionally NOT deduplicating here. Entity resolution (deciding which
-- account records refer to the same real-world business) is a business-logic
-- decision, not a formatting cleanup -- it belongs in int_entity_resolution.
-- This model only standardizes types and trims/normalizes text for matching.

with source as (
    select * from {{ ref('raw_accounts') }}
)

select
    account_id,
    trim(account_name) as account_name,
    lower(trim(account_name)) as account_name_normalized,  -- used downstream for fuzzy matching
    cast(created_date as date) as created_date,
    trim(region) as region
from source
