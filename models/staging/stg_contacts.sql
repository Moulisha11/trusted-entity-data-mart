with source as (
    select * from {{ ref('raw_contacts') }}
)

select
    contact_id,
    account_id,
    trim(full_name) as full_name,
    lower(trim(email)) as email,
    phone
from source
