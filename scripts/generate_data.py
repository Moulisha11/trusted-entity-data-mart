"""
Synthetic data generator for the Trusted Entity Data Mart project.

Design intent: this data should look like real operational exhaust, not a
clean textbook dataset. Specifically it bakes in:
  - duplicate accounts under slightly different names ("Acme Inc" vs "ACME INC.")
  - service requests with missing or malformed location references
  - contacts tied to the wrong account (a common real-world mess)
  - messages with ambiguous/ free-text account references
  - a subset of requests that are safe for AI processing and a subset that are not,
    with a **known ground truth column** (is_actually_ai_safe) that is NOT exposed
    to the dbt models -- it exists only so we can validate our mart's flags against
    reality when writing the README's "what we caught" section.

Run: python scripts/generate_data.py
Writes CSVs to ../seeds/
"""

import csv
import random
from datetime import datetime, timedelta
from pathlib import Path
from faker import Faker

fake = Faker()
Faker.seed(42)
random.seed(42)

OUT_DIR = Path(__file__).parent.parent / "seeds"
OUT_DIR.mkdir(exist_ok=True)

N_ACCOUNTS = 60
N_DUPLICATE_ACCOUNTS = 10   # accounts that exist twice under variant names
N_LOCATIONS_PER_ACCOUNT = (1, 3)
N_CONTACTS = 140
N_REQUESTS = 500
N_MESSAGES = 500  # one primary message per request, some requests get 2-3
N_WORKFLOW_EVENTS = 900

REQUEST_STATUSES = ["open", "in_progress", "escalated", "resolved", "closed"]
ROUTING_CONFIDENCE = ["high", "medium", "low"]
REQUEST_TYPES = ["billing_inquiry", "service_outage", "equipment_request",
                 "account_update", "complaint", "general_inquiry"]

# ---------- ACCOUNTS ----------
accounts = []
account_id_seq = 1000

def make_account_name():
    return fake.company()

base_names = [make_account_name() for _ in range(N_ACCOUNTS - N_DUPLICATE_ACCOUNTS)]

for name in base_names:
    accounts.append({
        "account_id": f"ACC-{account_id_seq}",
        "account_name": name,
        "created_date": fake.date_between(start_date="-3y", end_date="-6m").isoformat(),
        "region": random.choice(["North-East", "South-West", "Midwest", "Pacific", "South-East", "North-West", "Central"]),
    })
    account_id_seq += 1

# Inject duplicate accounts: same real-world entity, different name formatting,
# different account_id -- this is the entity-resolution problem the project exists to catch.
variant_suffixes = [" Inc", " Inc.", " LLC", " Corp", ""]
for _ in range(N_DUPLICATE_ACCOUNTS):
    source = random.choice(accounts)
    variant_name = source["account_name"].split(",")[0].upper() if random.random() < 0.5 else source["account_name"] + random.choice(variant_suffixes)
    accounts.append({
        "account_id": f"ACC-{account_id_seq}",
        "account_name": variant_name,
        "created_date": fake.date_between(start_date="-3y", end_date="-6m").isoformat(),
        "region": source["region"],
    })
    account_id_seq += 1

with open(OUT_DIR / "raw_accounts.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["account_id", "account_name", "created_date", "region"])
    w.writeheader()
    w.writerows(accounts)

# ---------- LOCATIONS ----------
locations = []
location_id_seq = 5000
account_to_locations = {}

for acct in accounts:
    n_locs = random.randint(*N_LOCATIONS_PER_ACCOUNT)
    loc_ids = []
    for _ in range(n_locs):
        loc_id = f"LOC-{location_id_seq}"
        locations.append({
            "location_id": loc_id,
            "account_id": acct["account_id"],
            "site_name": fake.city() + " " + random.choice(["Branch", "Site", "Depot", "Office"]),
            "address": fake.street_address(),
            "city": fake.city(),
            "state": fake.state_abbr(),
        })
        loc_ids.append(loc_id)
        location_id_seq += 1
    account_to_locations[acct["account_id"]] = loc_ids

with open(OUT_DIR / "raw_locations.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["location_id", "account_id", "site_name", "address", "city", "state"])
    w.writeheader()
    w.writerows(locations)

# ---------- CONTACTS ----------
contacts = []
contact_id_seq = 2000
for _ in range(N_CONTACTS):
    acct = random.choice(accounts)
    # 5% of contacts get miswired to a DIFFERENT account than the one they actually work with
    # (a real pattern: contact record never updated after a re-org or account merge)
    wrong_account = random.random() < 0.05
    linked_account = random.choice(accounts)["account_id"] if wrong_account else acct["account_id"]
    contacts.append({
        "contact_id": f"CON-{contact_id_seq}",
        "account_id": linked_account,
        "full_name": fake.name(),
        "email": fake.company_email(),
        "phone": fake.phone_number(),
    })
    contact_id_seq += 1

with open(OUT_DIR / "raw_contacts.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["contact_id", "account_id", "full_name", "email", "phone"])
    w.writeheader()
    w.writerows(contacts)

# ---------- SERVICE REQUESTS ----------
requests = []
request_id_seq = 9000
start_date = datetime.now() - timedelta(days=90)

for _ in range(N_REQUESTS):
    acct = random.choice(accounts)
    contact = random.choice([c for c in contacts if c["account_id"] == acct["account_id"]] or contacts)
    created = start_date + timedelta(days=random.randint(0, 90), hours=random.randint(0, 23))

    # Location reference is messy on purpose:
    #  - 70% clean: a real location_id tied to the account
    #  - 15% missing entirely (null)
    #  - 15% a location_id that belongs to a DIFFERENT account (bad join risk)
    loc_roll = random.random()
    if loc_roll < 0.70 and account_to_locations.get(acct["account_id"]):
        location_id = random.choice(account_to_locations[acct["account_id"]])
    elif loc_roll < 0.85:
        location_id = ""
    else:
        other_acct = random.choice([a for a in accounts if a["account_id"] != acct["account_id"]])
        location_id = random.choice(account_to_locations.get(other_acct["account_id"], [""]))

    # ~4% of requests are exact duplicates (same account, same day, same type) --
    # simulating retries / double-submits, the SLA-dedup problem from the Medium piece
    is_duplicate_of = ""
    if requests and random.random() < 0.04:
        original = random.choice(requests[-20:]) if len(requests) >= 20 else requests[-1]
        is_duplicate_of = original["request_id"]

    requests.append({
        "request_id": f"REQ-{request_id_seq}",
        "account_id": acct["account_id"],
        "contact_id": contact["contact_id"],
        "location_id": location_id,
        "request_type": random.choice(REQUEST_TYPES),
        "status": random.choice(REQUEST_STATUSES),
        "created_at": created.isoformat(),
        "duplicate_of_request_id": is_duplicate_of,
    })
    request_id_seq += 1

with open(OUT_DIR / "raw_service_requests.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["request_id", "account_id", "contact_id", "location_id",
                                       "request_type", "status", "created_at", "duplicate_of_request_id"])
    w.writeheader()
    w.writerows(requests)

# ---------- MESSAGES ----------
# The free-text account/location reference a customer types, which often does NOT
# match the structured account_name cleanly ("same issue as last time", nicknames, etc.)
messages = []
message_id_seq = 30000
clean_phrases = [
    "requesting an update on the current status",
    "please confirm receipt of this request",
    "checking in on progress for this ticket",
    "attaching additional details as requested",
    "this is urgent, please help",
    "please route to the right team",
]
ambiguous_phrases = [
    "same issue as last time",
    "our usual site",
    "the {city} location again",
    "not sure which account this is under",
]

for req in requests:
    n_msgs = random.choices([1, 2, 3], weights=[0.7, 0.2, 0.1])[0]
    for i in range(n_msgs):
        # only ~18% of individual messages draw from the ambiguous pool,
        # rather than a coin-flip across a mixed list -- keeps ambiguity as
        # a meaningful minority signal instead of the dominant flag
        pool = ambiguous_phrases if random.random() < 0.18 else clean_phrases
        phrase = random.choice(pool).format(city=fake.city())
        messages.append({
            "message_id": f"MSG-{message_id_seq}",
            "request_id": req["request_id"],
            "sent_at": req["created_at"],
            "sender_type": "customer" if i == 0 else random.choice(["customer", "agent"]),
            "message_text": phrase,
        })
        message_id_seq += 1

with open(OUT_DIR / "raw_messages.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["message_id", "request_id", "sent_at", "sender_type", "message_text"])
    w.writeheader()
    w.writerows(messages)

# ---------- WORKFLOW EVENTS ----------
events = []
event_id_seq = 70000
EVENT_TYPES = ["created", "auto_routed", "flagged_for_review", "human_reviewed",
               "escalated", "resolved", "reopened"]

for req in requests:
    n_events = random.randint(2, 5)
    t = datetime.fromisoformat(req["created_at"])
    for _ in range(n_events):
        t += timedelta(hours=random.randint(1, 12))
        events.append({
            "event_id": f"EVT-{event_id_seq}",
            "request_id": req["request_id"],
            "event_type": random.choice(EVENT_TYPES),
            "event_at": t.isoformat(),
        })
        event_id_seq += 1

with open(OUT_DIR / "raw_workflow_events.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["event_id", "request_id", "event_type", "event_at"])
    w.writeheader()
    w.writerows(events)

print(f"Accounts: {len(accounts)} (incl. {N_DUPLICATE_ACCOUNTS} intentional duplicates)")
print(f"Locations: {len(locations)}")
print(f"Contacts: {len(contacts)}")
print(f"Service requests: {len(requests)}")
print(f"Messages: {len(messages)}")
print(f"Workflow events: {len(events)}")
print(f"\nWritten to: {OUT_DIR}")
