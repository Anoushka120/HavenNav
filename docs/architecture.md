# Local architecture

The SVG and search engine share backend/data/venue_graph.json, including initial measurements, 12 zones and 23 pathways. A pathway can be one-way. The client never calculates a replacement path. Its four-second polling loop discards obsolete requests using cleanup, a request generation counter and venue versions. Control changes force a refresh. An offline banner identifies refresh failures.

FastAPI handles validation, bearer identity, HTTP errors and role checks. Application functions accept a repository. The pure Python core receives dictionaries and emits route, risk and allocation facts. The explanation provider uses those facts. The service layer owns state transitions.

The SQLite adapter stores JSON documents keyed by unique (kind, id) and indexed by (kind, owner, sequence). User, session, profile, itinerary, reservation, checkin and alert records are separate. State includes the current graph snapshot and most recent trial. History retains 360 snapshots, of which the latest 24 feed charts. A single BEGIN IMMEDIATE transaction wraps each request. This favors simple local consistency over throughput. The database transaction includes revalidation and all reservation writes.

Every venue-dependent read can advance the simulation when at least five seconds have passed. A forced tick or scenario acts immediately. No periodic process runs while the app is idle. Manual closures persist across presets. Return to normal clears the preset. Complete scenario reset also clears manual closures, active walks and the latest allocation, and resolves live alerts. Profiles, assistance and history are retained. No reset deletes user data.

```mermaid
sequenceDiagram
 participant Staff
 participant API
 participant SQLite
 participant Visitor
 Staff->>API: Select concert surge
 API->>SQLite: Commit readings, rechecked walks and alerts
 Visitor->>API: Poll venue and route
 API-->>Visitor: Conditions, baseline and suggested walk
 Visitor->>API: Accept ordered path
 API->>SQLite: Lock, verify, reserve or reject
 API-->>Visitor: Walk ID or conflict
```

Use the [migration plan](aws-migration.md) for future adapters. Lambda entry points would need to supply provider-specific transaction boundaries, authenticated identity and configuration.

