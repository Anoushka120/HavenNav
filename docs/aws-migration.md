# AWS implementation blueprint

Design only. No account authentication, AWS SDK calls, provisioning, cloud test or deployment has been performed. Start the following phases only after explicit authorization. Reconfirm service quotas, region availability, model IDs, request pricing and identity requirements then.

## 1. Establish safeguards and infrastructure

Add infra/template.yaml, infra/samconfig.example.toml and infra/parameters.example.json. Use AWS SAM to declare separate development and production stacks, an HTTP API, three functions, a DynamoDB table, indexes, explicit log groups and alarms, Cognito pool and browser client. Parameterize stage, region, allowed origins, venue ID, optional model ID, retention and budgets. Require short-lived deployment access, MFA, a restricted deployment role with explicit iam:PassRole scope, budget notifications and a reviewed change set. Configure point-in-time recovery, encryption and a retention policy for stateful resources. No secrets in SAM configuration or frontend variables.

## 2. Implement persistence and test concurrency first

Add backend/aws/dynamo.py, backend/aws/keys.py, scripts/seed_dynamo.py and tests/aws/test_store.py. Implement backend/contracts.py Store and Repository with a read set, projected write set and optimistic commit. Reuse backend/services.py, backend/application.py, backend/core and the contract fixtures in tests/test_contracts.py. Package the fixed graph and schedule from backend/data. Send the graph version and venue context to the adapter. Define a single AWS region as authoritative for each venue.

| Partition key | Sort key | Access pattern and conditions |
| --- | --- | --- |
| VENUE#v | META | Revision, sample, epoch, closure state and counters. Condition revision = expected, increment once per logical commit. |
| VENUE#v#EPOCH#g | ZONE#z or EDGE#e | Query one generation, validate version before and after paginated reads. Keys contain measured, reserved, free, eligibility, open state and sensor time. Update only touched keys. |
| VENUE#v | ACTIVE#created#id | Strongly consistent ordered active-hold queries. Project expiry and owner. Transactionally insert/delete with reservation. |
| USER#subject | PROFILE, PLAN, CURRENT or HOLD#id | Read own profile, itinerary, active pointer and individual reservation. Conditional profile revisions. Only one CURRENT pointer. |
| USER#subject | RECEIPT#operation#request | Create if absent, digest and resulting ID, 24-hour logical lifetime. Check digest on replay. |
| VENUE#v | ALERT_HEAD#zone | One current incident per zone. Compare generation, transition and last resolution to deduplicate. |
| VENUE#v#QUEUE#kind | SEQ#creationOrdinal | Alerts, assistance, staff audit. Stable descending cursor. Store point lookup by ID and index owner history by subject plus ordinal. Redact public views. |
| VENUE#v#DAY#day | TIME#timestamp#id | Bounded telemetry range reads with expiry. Keep metrics history separate from current state. |
| VENUE#v | TRIAL#latest or BENCH#version | Latest controlled trial and versioned benchmark summary. Keep detailed benchmark artifacts outside hot records. |

Keep active queries on the base table with consistent reads. A secondary index on status and expiry buckets can discover work, but its eventually consistent results cannot authorize writes. Use conditional completion checks. Map the local positive integer cursor to a per-queue monotonic ordinal and an exclusive start key. Do not reveal raw primary keys to the browser. Use a deterministic tie breaker if generating multiple records in a single revision.

### Reservation transaction

1. Capture the principal and validate the request. Strongly read the receipt. If it matches, return the current owned result before inspecting the submitted version. Reject key reuse for a changed request.
2. Read META, profile revision, active pointer, graph generation and eligible route. Recheck META after reads. Recompute using the existing nonnegative solver. Check fresh telemetry, strict flashing, mobility, intermediate availability and organizer restrictions. Fail closed on inconsistent data.
3. Build one TransactWriteItems operation. Condition the META update on revision and generation. Include the profile check, conditional CURRENT insert, new hold, ordered active entry and receipt. For each edge and destination use a conditional Update requiring open state and free >= 1. Decrement free and increment reserved once. For intermediate zones use a ConditionCheck for access and available transit. Store measured occupancy separately. Apply alert head and count changes under the same decision or use an idempotent transactional outbox for deferred notifications.
4. Map a conditional conflict to 409. For a lost response look up the receipt. Use the same client token only for identical retries. On throttling apply bounded jitter, then return a retryable error. Never silently substitute a new path for an accepted one.
5. Cancellation, completion and expiry condition the hold on active, owner and revision. In one operation reverse edge and destination counters once, remove CURRENT and ACTIVE, and change terminal state. A matching replay returns the stored state. An opposite terminal request conflicts. Use EventBridge for reconciliation. TTL is cleanup only.

### Transaction limits and large batches

[The DynamoDB transaction API](https://docs.aws.amazon.com/amazondynamodb/latest/APIReference/API_TransactWriteItems.html) specifies up to 100 distinct item actions and 4 MB aggregate size, one action per item, a single account and region, and a 400 KB item ceiling. Combine each condition with its update. For E edges a simple reservation with six fixed actions, E pathway updates, one destination and E−1 intermediate checks costs 6 + 2E actions before alert, sample or audit writes. The 12-zone simple path costs at most 28 by this count. Count the actual consolidated set and serialized request before committing. Never split a visitor's booking into independently visible writes.

A reset, large revalidation or telemetry change can exceed the same budget. For small writes use the same atomic scope. For large changes fence the old generation with a conditional maintenance lease, stop new admissions, compute all affected projections under a new generation key, verify checksums and publish by swapping META conditionally. Gate hold, queue and owner reads on the published generation and version all affected rows including current pointers. Use dated staging records, recovery and rollback on lease timeout. Never expose a partially switched projection. Until this path is implemented and tested, reject oversized updates before writing. Exercise last-place races, retry collisions, stale readers, expiry, full transit, partial failures and generation cutover in isolated integration tests.

## 3. Package three handlers

Add backend/aws/bootstrap.py, backend/aws/telemetry.py, backend/aws/routing.py, backend/aws/application.py and infra/requirements.txt. Build Linux-compatible Python 3.12 packages with pinned runtime dependencies. Include Pydantic, data assets, the command services and a pinned SDK. Omit local HTTP hosting, SQLite adapter, development tools, databases and environment files.

- Telemetry handles scheduled ticks, organizer scenarios, pathway changes, risk and alert publication. Protect scheduled invocations with a scoped EventBridge invocation permission, event ID and expected generation.
- Routing serves route previews, holds, release, quiet search and bounded equal-feedback evaluations. Execute the full seeded suite offline or as an asynchronous job, then import its summary.
- Application handles profiles, itinerary, staff queues, acknowledgement, assistance and analytics. Share backend/models.py commands, inject the verifier, summary reader, provider and store. Map domain errors using docs/contracts.md. Never trust role or owner fields in JSON.

Use distinct execution roles. Grant only necessary dynamodb:GetItem, Query, PutItem, UpdateItem, DeleteItem and ConditionCheckItem permissions on scoped table and index ARNs for the constituent operations. Require conditions on key prefixes where feasible. Do not grant Scan, table administration or wildcard service permissions. Limit logging to the corresponding log group. Only the designated explanation execution role should have bedrock:InvokeModel for approved model or inference profile resources.

## 4. Identity and HTTP API

Add backend/aws/cognito.py, backend/aws/http.py, frontend/src/auth.js and tests/aws/test_identity.py. Modify frontend/src/api.js, frontend/src/main.jsx and frontend/.env.example. Use Cognito authorization code with PKCE and a public client without a secret. Decide explicitly how anonymous attendees obtain short-lived subject-bound identities. Preserve access to communication cards without demanding diagnoses. Configure the HTTP API JWT authorizer for the issuer, audience and access scopes. Validate issuer, expiry, signing keys, token use and client binding. A trusted verifier maps subject and approved venue groups to Principal. Check role again in Services. Reject untrusted direct invocation and enforce venue membership. Replace local login/logout transport with an identity adapter. Restrict CORS and throttles, preserve cursor headers and HTTP error formats, and compare routes and response fixtures with docs/api.md. Test negative authorization and cross-venue isolation.

## 5. Explanation adapter

Add backend/aws/bedrock.py and tests/aws/test_explanations.py. Choose a supported Amazon Nova model via BEDROCK_MODEL_ID and AWS_REGION. Pass only immutable Reading and WalkFacts values. Require constrained output, validate all numbers, names and statements, reject unsafe promises, enforce a short timeout and use Rules on failure. Keep external model latency outside capacity locks. Use deterministic staff summaries during writes and optionally enrich committed results asynchronously. Do not send private text. Record the actual provider used.

## 6. Hosting, monitoring and release

Add amplify.yml, infra/observability.yaml, tests/aws/test_end_to_end.py and docs/cloud-runbook.md. Amplify builds frontend with npm ci and npm run build, publishes dist, handles SPA rewrites and sets restricted origins, CSP and cache policy. Keep backend secrets out of VITE variables. CloudWatch should track cold starts, errors, throttles, conflicts, stale samples, queue delays, breaches and model fallback counts. Log redacted correlation IDs only. Set finite retention, alarms and budget thresholds. Exercise backup restoration, rollback and teardown. Run controlled benchmarks, contract and browser suites through staging. Require explicit review before any production traffic.

