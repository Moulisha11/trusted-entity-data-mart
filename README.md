# Trusted Entity Data Mart for AI-Assisted Workflows

A dbt project that turns messy service-request, account, contact, and location
data into trusted entity tables for AI-assisted ticket routing and workflow
automation.

The goal is not to build an AI model. It's to show the layer underneath one:
how raw, imperfect operational data gets cleaned, tested, and modeled into a
mart that tells you whether a given request is actually safe to hand to an
automated system, or whether it still needs a person.

Status: in progress. Built as a portfolio project with synthetic data,
not a production system.

**Live demo:** [trusted-entity-data-mart-ueqdzi9ygez6vumcsrzyyl.streamlit.app](https://trusted-entity-data-mart-ueqdzi9ygez6vumcsrzyyl.streamlit.app/) —
a 30-second front door on top of the dbt marts below: overall AI-readiness
rate, top reasons requests need review, routing quality by request type, and
a sample of flagged requests with explanations. Every number it shows comes
directly from the dbt marts, not a separate calculation.

To run it yourself locally instead:

```bash
dbt build            # builds dev.duckdb from the models below
streamlit run app.py
```

## 1. Problem

Automation and AI-assisted workflows are usually judged by whether the model
produces a plausible-looking output. They're rarely judged by whether the
*data underneath* the output can actually be trusted — whether the account
referenced is really one account, whether the location on file is really the
right one, whether the request is a duplicate of one already in progress.

This project asks a narrower, more answerable question: **given a set of
service requests, which ones are safe to route automatically, and which ones
need a human — and why?**

## 2. Data sources

All data is synthetic, generated with a fixed random seed
(`scripts/generate_data.py`) so results are reproducible. The messiness is
intentional and documented in the script:

- `raw_accounts` — 60 accounts, 10 of which are deliberate duplicates of an
  existing account under a different name format (`"Acme Inc"` vs
  `"ACME INC."` vs `"Acme Incorporated"`)
- `raw_locations` — 1-3 locations per account
- `raw_contacts` — 140 contacts, ~5% deliberately linked to the wrong account
  (simulating a contact record that was never updated after an account
  change)
- `raw_service_requests` — 500 requests, with ~15% missing a location
  reference, ~15% carrying a location that belongs to a *different* account
  than the request itself, and ~4% flagged as duplicates of an earlier
  request
- `raw_messages` — free-text customer messages, ~18% drawn from a pool of
  ambiguous phrasing ("same issue as last time," "our usual site")
- `raw_workflow_events` — a timeline of routing/escalation/resolution events
  per request

## 3. Architecture

```
seeds (raw CSVs)
   └── staging (type casting, trimming, null normalization — no business logic)
         └── intermediate (the actual decisions: entity resolution,
             location matching, AI-readiness flags)
               └── marts (business-facing tables)
```

Run locally with DuckDB — no warehouse or cloud account required:

```bash
python scripts/generate_data.py   # generates the seed CSVs
dbt seed                          # loads them into DuckDB
dbt build                         # runs models + tests
```

## 4. dbt model layers

**Staging** — `stg_accounts`, `stg_contacts`, `stg_locations`,
`stg_service_requests`, `stg_messages`, `stg_workflow_events`. Type casting,
whitespace trimming, blank-to-null conversion. No joins, no judgment calls.

**Intermediate** — this is where the actual thinking happens:

- `int_entity_resolution` — groups account records that likely refer to the
  same real-world business, using normalized-name matching (lowercased,
  legal suffixes and punctuation stripped). Assigns a `canonical_account_id`
  and flags which records are duplicates of it.
- `int_request_location_matching` — checks whether a request's location_id
  actually belongs to the request's account_id, not just whether the field
  is populated. Categorizes each request as `valid`, `missing`,
  `location_not_found`, or `mismatched_account`.
- `int_ai_review_flags` — consolidates every reason a request might not be
  safe for automated processing (bad location match, ambiguous account
  identity, ambiguous free-text message, flagged duplicate) into one row per
  request, plus a single `is_ai_ready` boolean.

**Marts:**

- `mart_ai_workflow_readiness` — one row per request: is it AI-ready, and if
  not, why (human-readable reason list, not just booleans).
- `mart_ticket_routing_quality` — aggregated by request type: what share of
  each request type is actually safe for automated routing, and which
  specific issue is driving the rest into human review.

## 5. Data quality tests

Eighteen tests total, run via `dbt build`:

- Standard: `unique` and `not_null` on all primary keys, `relationships`
  tests linking requests → accounts, `accepted_values` on request status.
- **Custom test** — `assert_no_ai_ready_requests_with_active_flags.sql`:
  asserts that no request marked `is_ai_ready = true` has any of the four
  underlying review flags still set. This exists because `is_ai_ready` is a
  *derived* boolean built from four separate flags — if that derivation
  logic ever had a bug (an `OR` that should have been an `AND`), a request
  could silently get marked "safe for AI" while still carrying an active
  reason to require a human. That's the specific failure mode this whole
  project is about, so it gets its own test rather than relying on the
  standard library to catch it.

## 6. Business metrics

From `mart_ticket_routing_quality`, on this synthetic dataset:

- Overall AI-readiness rate: 48.4% of requests have no data-quality reason to
  block automated routing.
- The leading blocker is location mismatch (30.6% of requests), followed by
  ambiguous message text (18.2%), ambiguous account identity (14.4%), and
  flagged duplicates (2.8%).
- Readiness rate varies by request type. `equipment_request` is the most
  AI-ready (56.2%), likely because it carries a lower rate of ambiguous
  free-text phrasing than other types. `complaint` is the least AI-ready
  (45.9%), driven mainly by the highest location-mismatch rate of any
  request type (37%) — consistent with the idea that people filing
  complaints are more likely to reference a location informally rather than
  through a clean account/site lookup. The gap between request types is
  modest in this synthetic dataset (46-56%), which is itself worth noting:
  it suggests location-matching quality, not request type, is the dominant
  driver of AI-readiness here.

## 7. Example questions this mart answers

- "Which requests can go to an automated router today without a human
  reviewing them first?"
- "For requests that got blocked from automation, what's the single most
  common reason, and is it something we can actually fix upstream (bad data
  entry) versus something that inherently needs judgment (ambiguous
  phrasing)?"
- "Are we more likely to trust automation for one request type than
  another, and does that match how risky those request types actually are?"

## 8. What I'd do differently in production

- **Entity resolution is a simple heuristic, not a real solution.** Matching
  on normalized name strings catches obvious cases (punctuation, legal
  suffixes, casing) but misses harder ones — in this dataset, one of the ten
  injected duplicate pairs didn't get caught, because the two account names
  didn't share enough of the same tokens. A production version would use
  fuzzy/trigram similarity or an actual entity-resolution service, and would
  need a human-review step for medium-confidence matches rather than a
  binary yes/no.
- **The ambiguous-message flag is a keyword match, not language
  understanding.** It's a placeholder for what an actual NLP classifier
  would do. I kept it simple on purpose so the mart's logic stays fully
  explainable in this version — a real system would need a model here, plus
  a way to validate that model's precision over time.
- **No incremental logic.** Every mart is a full rebuild (`materialized:
  table`) rather than incremental, which is fine at this data volume but
  wouldn't hold up at real operational scale.
- **No test for AI-readiness *drift* over time.** Right now this is a
  point-in-time snapshot. A production version would track whether the
  AI-ready rate is improving or degrading week over week, which is closer
  to what an actual data-observability layer would need to do.
- **The custom test only catches logic bugs, not data bugs.** It verifies
  the `is_ai_ready` derivation is internally consistent, but it can't catch
  the case where the underlying flags themselves are wrong (e.g., an entity
  resolution match that's actually incorrect). That would need a
  human-labeled validation set to check against, which is out of scope for
  a synthetic-data portfolio project but would be a hard requirement before
  trusting this in production.
