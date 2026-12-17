# Future AWS migration · design only

No AWS credentials, service calls, deployment manifests or resources are needed for this version. Begin cloud work only after explicit authorization. Confirm supported services, model access, regional pricing and quotas at implementation time.

```mermaid
flowchart LR
 Amplify[Amplify Hosting] --> Gateway[API Gateway]
 Cognito --> Gateway
 Gateway --> Routing[Routing Lambda]
 Gateway --> Application[Application Lambda]
 Gateway --> Telemetry[Telemetry Lambda]
 EventBridge --> Telemetry
 Routing --> DynamoDB
 Application --> DynamoDB
 Telemetry --> DynamoDB
 Routing -. verified facts .-> Bedrock
```

1. Use a separate development account or isolated environment. Choose a region, enable MFA, configure budgets and billing alerts, and use temporary credentials. Scope IAM deployment privileges separately from each function's table, log and model permissions. Estimate costs before provisioning.
2. Model the resources with AWS SAM. Replace the SQLite transaction context with a DynamoDB unit of work. Use logical partitions for venue, attendee and staff queues. Store zones and pathways under venue IDs, snapshots by timestamp, and profiles, itineraries and reservations under authenticated subjects. Index open alerts by venue and severity, assistance by venue and status, and reservations by expiry. Use versioned updates and restrict staff views by venue.
3. Seed the graph and schedule. For each accepted walk condition a transaction on current graph version, permitted edges, occupancy plus reserved counts, destination capacity and absence of another active hold. Atomically increment counters and insert an idempotent reservation record. Retry conflicts with fresh search. Release once on completion, cancellation or expiry. Use scheduled reconciliation for expired holds. Do not depend on TTL deletion timing to restore counters.
4. Package the shared Python core and services for three logical functions. Telemetry generates readings, risk and alerts on EventBridge or authorized scenario events. Routing handles search, quiet-space discovery, acceptance and capacity comparison. Application handles profile, schedule, itinerary, assistance and staff queues. Add CloudWatch metrics for conflicts, latency, failure and stale inputs. Redact visitor fields. Consider SNS only for explicitly approved notifications.
5. Configure Cognito authentication and API Gateway authorizers. Map verified subjects and groups into the existing ownership and role rules. Preserve the REST contract. Use least-privilege CORS, HTTPS and throttling. Configure Amplify Hosting with the frontend build, SPA fallback and VITE_API_URL. Replace local token acquisition with a Cognito client adapter.
6. Optionally implement ExplanationProvider with Bedrock using a supported Amazon Nova model chosen through BEDROCK_MODEL_ID and AWS_REGION. Grant only the required model invocation permission. Send validated route facts without private messages. Constrain output to verified facts, reject unsupported names or numbers and use Rules on any failure, timeout or inconsistency. Keep search, classification and allocation deterministic.
7. In an authorized staging environment rerun the API, isolation, concurrent allocation, expiration and walkthrough tests. Verify retry behavior, rollback, backup restoration, telemetry ordering, model fallback, IAM boundaries, budget alarms and resource teardown. No part of this cloud design has been validated against AWS.

