# Independent audit of e1fa137

Historical findings before architecture hardening. See [current contracts](contracts.md), [security policy](security.md) and [current validation](validation.md) for subsequent changes.

## Decision

Suitable for a supervised local demonstration with synthetic data and the fixes in this working tree. Do not use for operational safety decisions or represent the old headline as an isolated benefit of route weighting. Cloud readiness is partial. The core can travel, while state management and authentication need substantive work.

## Evidence and severity

No critical issue was demonstrated in this local scope. Severity reflects potential disruption to the demo and misleading decisions.

| Priority | Evidence | Disposition |
| --- | --- | --- |
| High | A forced Cocoa Alley → Quiet A → Ice walk stayed active after the intermediate zone filled, while new searches rejected it. | Check every entered zone when reconstructing holds. Regression in test_full_transit_cancels_existing_hold. |
| High | Resolving a surge, resetting and triggering it again inside 30 seconds produced no live alert. | Separate cooldown periods by scenario reset generation. Check acknowledgement and resolution in two cycles. |
| High | An entrance with every outgoing slot held received MODERATE despite no usable outgoing link. | Exclude saturated links and full next zones. Reassess on acceptance. This remains a local proxy, with no proof of global egress. |
| High | Only dynamic search saw earlier allocations. The published comparison conflated reservation feedback with route cost. | Publish both equal-information controls and original policy. Distinguish rejected proposals from committed overages in UI and files. |
| Medium | Editing a communication field advanced the shared sample from 0 to 1. Completion, cancellation and expiry also generated measurements. | Rebuild reservations separately from sampling. A due sample still advances on read. |
| Medium | A user taking the final path slot could see their own route disappear. Sign-out could leave anonymous walks consuming capacity. | Preview the same trip with the owner's hold credited once. Cancel holds on explicit attendee logout. Closing a tab still relies on expiry. |
| Medium | FastAPI request-scoped cleanup could commit after response delivery. Map and route were fetched separately. | Commit using function-scoped dependency cleanup. Return route version and refresh a mismatched map. Other independently polled widgets can still briefly differ. |
| Medium | Axe found visible-name mismatches on all 12 SVG controls. Narrow tables wrapped into fragments. | Use rendered text as button names, supply a light description, allow table scrolling and prevent path buttons shrinking. |
| Medium | npm replaced the local node_modules junction on an attempted development install. | Restored the local link. Setup validates linked modules in place and uses npm ci for regular installs. Do dependency updates in the backing installation if using junctions. |
| Low | Card changes could retain previous free text. Passwords longer than the login limit could be seeded. | Clear draft on card change and align seed length. |
| Low | Starlette emits an httpx TestClient deprecation warning. Settings and Passport share the same form. | Recheck test-client compatibility when updating pins. Clarify the duplicate navigation or split display choices in a future design pass. |

## Benchmark integrity

Before changing evaluation code, Python reproduced 300/300 strategy records from the original Git version, comparing every field except the two timing columns. Seed 2026 produced 11,922 visitor demands. All three strategies used the same origins, destinations, profile order and per-trial closures. The original strategy flag also selected the graph used during proposal generation. Both baselines repeatedly used the original graph and could have a proposal refused without trying another walk. The dynamic search received the remaining capacity before each proposal. All passed through the same admission guard.

| Feedback policy | Shortest | Static | Dynamic |
| --- | ---: | ---: | ---: |
| Original, dynamic only | 43.07 | 43.23 | 82.85 |
| Enabled for all | 82.69 | 82.69 | 82.85 |
| Disabled for all | 43.07 | 43.23 | 41.10 |

These are arithmetic means of accepted people per trial. Original relative lift vs shortest is (82.85/43.07 − 1) × 100 ≈ 92.36%. Equal feedback gives 16 additional allocations across 100 trials, about 0.19%. Dynamic won 7 trials, tied 88 and lost 5. There is no evidence here of a general 92% advantage from the weighting formula. With shared feedback, mean shortest and dynamic distances were 213.58 and 223.78 m, sensory 17.39 and 16.19, crowd 41.18 and 38.57. Trial cohorts can differ. Report tradeoffs, including the loss when nobody sees prior reservations.

The original average 72.25 and 72.09 over-limit baseline proposals were refused. Rejected proposals never entered the admitted state. The new fields report rejected, no_route, invalid and violations separately. Violations counts resources beyond capacity after admission. Counters only increase within each trial. No scenario ended with an admitted breach. Peak proposed demand may exceed 100%. The mean of per-trial admitted pathway peaks is a separate statistic. All 600 controlled rows are in evaluation/results/controls.csv.

Search latency measures perf_counter around route including adjacency construction and reconstruction, divided by all requests. A replan times one extra call using the first profile after allocation. It can fail quickly on a full destination. Neither measures the browser's reroute delay. The dashboard uses four-second polling and simulation sampling is demand-driven. Distances and scores use accepted walks only, rounded within each trial then averaged equally across nonempty trials. The method does not match the same individual across accepted cohorts.

## Algorithms and persistence

Heap entries are (cost, node). Stale entries are skipped and strict improvements update predecessors. The configured inputs give nonnegative costs. The independent Bellman-Ford test computes weights separately and compares availability and optimum costs for 4,752 ordered cases (12 × 11 × 6 presets × 2 profiles × 3 strategies). The dynamic cost uses projected occupancy. Display scores use observed, distance-weighted exposure. Score bounds assume the configured simulator ranges. Average speed is a risk signal, not a walking-time predictor. Additional tests isolate full and stale graphs, a one-place bottleneck, destination saturation, one-way travel, inaccessible zones, strict flash avoidance, a 30-second freshness boundary and a two-client HTTP booking race.

SQLite uses a single records table with JSON bodies. BEGIN IMMEDIATE serializes writes, including read requests. Rebuilding from measured counts prevents cumulative double counting across samples. Reservations hold pathways and destinations only. Intermediate zone traversal time and group movement are not modeled. First come first served is not globally optimal. Scaling risks include whole-history reads of alerts and reservations, a database write lock held during CPU work and the lack of an independent expiry scheduler. Active holds expire lazily when venue state is read. Further testing should cover sustained parallel load and recovery from process crashes.

## Security and UI

Local tests exercised missing, expired and revoked sessions, incorrect organizer credentials, every organizer method with anonymous and attendee callers, owner-only profiles, check-ins, itineraries and reservations, malformed preferences, consent, untrusted CORS preflight, SQL-like text stored as data and role separation. SQLite values are bound parameters; the only dynamically assembled query fragments are fixed. File scanning covered all 47 originally tracked files. The initial password match was code generating a random value. No database, real secret, token or dependency junction was identified in Git. Pattern checking cannot prove the absence of all secrets.

Current risks include unencrypted local data, bearer tokens accessible to scripts, unrestricted anonymous session creation, no login rate limiter, long-lived assistance content, no deletion workflow, no staff audit trail and unlimited staff queue responses. Do not expose the demo server to a network. Avoid collecting identifying or medical information. No independent penetration test was performed.

Browser coverage includes home, navigation, passport, settings, quiet spaces, journey, CalmAssist, staff login, overview, lab, alerts, assistance, allocation and charts. Screens were viewed at 1280 and 375 pixels. Maps and comparison tables scroll internally. Text-based alternatives and keyboard controls remain necessary. Axe checks selected WCAG 2.0 and 2.1 A/AA rules at both widths. Manual checks include card selection, keyboard map activation and reduced motion. Illustration contrast at every crop, screen-reader narration, Safari, physical devices, zoom and formal WCAG compliance remain unverified. The alerts history is long; filtering resolved rows would reduce clutter.

## Migration boundaries

The search, graph generator, risk rules and allocation functions use Python data structures and can run in another process. Static scoring assumes the module-level BASE graph. Provider substitution is incomplete. Rules is imported directly for alerts; only route plans accept an explanation provider. The REST layer still owns consent, identity, profile updates, staff transitions and reservation completion. Benchmark loading uses a filesystem path. The repository Protocol exposes generic records and assumes SQLite ordering, negative limits, pruning and an enclosing transaction. A DynamoDB adapter alone cannot preserve these semantics. Extract typed commands, explicit version preconditions and atomic operations first. See aws-migration.md for acceptance gates.

The duplicated profile defaults in Python and Pydantic, repeated scenario strings and card categories across layers, and repeated graph checks are drift risks. Generate validation fixtures from one contract. Development tools pytest, httpx and Ruff are pinned with runtime packages; separate them before packaging. React-is is a chart peer dependency. Keep Playwright, axe and Prettier development-only.


## Local verification record

The patched run passed 48 Python tests, four Playwright Chrome tests and a Vite production build. The accessibility test examined 14 views at 375 and 1280 px. The Windows clone used Git's local no-local transport and an independent virtual environment. The first wrapper treated pip's notice stream as an error. Running setup directly completed. A second clean directory containing the revised manifests installed from the locked files with no dependency junctions. The host provided Python, npm, Chrome and package caches. A blank Windows VM and a remote clone were outside the test. No cloud service was contacted.
