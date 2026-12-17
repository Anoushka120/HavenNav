# HavenNav application boundaries

The React portals poll every four seconds. They share a single graph with the Python algorithms and use the route revision to avoid overlaying a new walk on old measurements. Every venue-dependent read may materialize a new sample after five seconds. There is no background scheduler. Manual restrictions survive preset changes. Full reset cancels walks, clears manual restrictions and the latest trial, resolves open alerts and advances the alert generation.

```mermaid
flowchart TD
  UI[React portals] --> HTTP[FastAPI adapter]
  HTTP --> Identity[Verifier and Principal]
  HTTP --> Commands[Pydantic commands]
  Commands --> Services[Services]
  Identity --> Services
  Services --> Venue[Venue commands and revalidation]
  Venue --> Core[Simulation, risk, routing and capacity]
  Venue --> Facts[Immutable explanation facts]
  Facts --> Rules[Rule provider]
  Services --> U[Repository in atomic scope]
  Venue --> U
  U --> Local[SQLiteStore]
  CLI[Benchmark CLI] --> Runner[Seeded benchmark service]
  Runner --> Core
  CLI --> Files[CSV and JSON artifacts]
  Files --> Reader[Injected summary reader]
  Reader --> Services
```

Previously FastAPI performed profile merges, consent, ownership, release and queue transitions, scenario dispatch and local file reads. It relied on implicit SQLite ordering and unrestricted lists. The adapter now maps HTTP to validated commands, verifies callers and serializes the result. The organizer router guard and service boundary both check the role. Local login and revocation remain provider-specific.

- backend/contracts.py defines identities, atomic scope, revision conditions, capacity changes, transitions and pages.
- backend/services.py handles authenticated commands and idempotency. backend/application.py handles telemetry, restrictions, reservations, risk, alerts, route selection, quiet spaces and itinerary estimates. Only trusted adapters and service code may invoke internal domain functions with raw IDs.
- backend/repository.py stores local JSON records, stable insertion cursors and indexed status/owner/zone lookups. Snapshot mutation and hold updates commit together.
- backend/identity.py and backend/security.py provide local authentication. backend/models.py is independent of HTTP.
- backend/explanations.py narrows the provider input to decision facts. No provider can change a route or alert classification.
- backend/benchmark.py returns in-memory measurements. evaluation/benchmark.py handles local artifacts. backend/benchmark_file.py is a replaceable reader.

Read [operation contracts](contracts.md), [test evidence](validation.md), [historical audit](audit.md) and [future AWS plan](aws-migration.md). The existing graph and schedule are packaged inputs. Different venues still need a venue-specific graph, command ID validation and static scoring snapshot.

