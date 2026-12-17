# HavenNav

**Celebrate Freely. Navigate Comfortably.**

Neuroinclusive Event Intelligence and Adaptive Crowd Safety · Winter Wonderland Carnival

A short walk past a concert can be a difficult route for someone sensitive to sound, lighting or crowding. HavenNav lets visitors describe preferences without sharing a diagnosis. Organizers can explore what happens when hundreds of people are offered the same quieter route. All measurements, paths, visitors and staff interactions are simulated. This prototype cannot assess real-world safety or direct an evacuation.

## Run locally on Windows

Open the repository root in VS Code. On a fresh machine install Python 3.12, Node 22.17 or compatible and Chrome for browser tests. Initial package installation needs internet access. No account, Docker or cloud credentials are required.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\setup.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\start.ps1
```

Setup creates a virtual environment, installs pinned Python and npm dependencies, initializes SQLite and generates a random organizer password in the ignored root `.env` file. Start seeds missing records without replacing an existing password. Use [HavenNav](http://127.0.0.1:5173) and [interactive API docs](http://127.0.0.1:8000/docs). Stop with Ctrl+C. Use two separate terminals for service diagnostics.

```powershell
# Terminal 1, repository root
.\.venv\Scripts\python.exe -m scripts.seed_database
.\.venv\Scripts\python.exe -m uvicorn backend.local_api:app --host 127.0.0.1 --port 8000 --no-access-log
# Terminal 2
Set-Location frontend
npm.cmd run dev
```

Choose **Explore the festival** for a new anonymous session. Open **Organizer portal** in a second tab and use ORGANIZER_PASSWORD from the local file. Existing hashes are retained, so changing that value alone does not change a seeded login. To create an independent demonstration, choose a new DATABASE_URL and seed it. Never commit .env, session tokens or database files.

### Configuration

If port 8000 is occupied, create `frontend/.env` with `VITE_API_URL=http://127.0.0.1:8020`. The Windows launcher reads this port, checks API health and starts Vite. Use [alternate API docs](http://127.0.0.1:8020/docs) and port 8020 for manual API commands in this configuration. Keep the frontend on 5173. The default 8000 examples below apply to fresh installs.

Defaults in `.env.example` work unchanged. Optional overrides belong in root `.env` and `frontend/.env`. Use APP_ENV=local, STORAGE_PROVIDER=sqlite, EXPLANATION_PROVIDER=rule_based, DATABASE_URL=sqlite:///./haven_nav.db and VITE_API_URL=http://127.0.0.1:8000. CORS_ORIGINS accepts comma-separated local origins. Organizer passwords supplied before seeding must contain at least 12 characters. Keep servers bound to loopback.

### Verify and reproduce

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m evaluation.benchmark
Set-Location frontend
npm.cmd run build
npm.cmd test
```

Browser tests use Chrome with a separate temporary database, API port 8021 and Vite port 5188. Set PW_CHANNEL=msedge for installed Edge. The browser suite covers both portals, surge rerouting, reservation completion, persistent preferences, assistance, allocation, mobile layout and a network failure. [Validation report](docs/validation.md) includes results and limitations.

## Hardened local architecture

See [service and repository contracts](docs/contracts.md), [local architecture](docs/architecture.md), [controlled validation](docs/validation.md) and the [future AWS blueprint](docs/aws-migration.md). The primary benchmark and live comparisons use equal reservation feedback. The historical audit below describes the earlier code, before the service and persistence changes.

## Audit status

See the [independent audit](docs/audit.md) before interpreting benchmark results. With the same capacity feedback, dynamic routing accepted 16 additional visitors across 100 trials compared with shortest routing. The larger 92.4% figure compares different allocation policies. Run the offline file check with `.\.venv\Scripts\python.exe -m scripts.audit_files`. Windows junctions are optional and are not tracked. Setup validates externally linked node_modules without replacing it.

## What to explore

- **Sensory Passport and Settings** record sensitivities, mobility, pace, communication, comfort and display choices.
- **SensoryMap and AdaptiveFlow** overlay solid personalized and dashed shortest walks on the same 12-zone SVG. Inspect a zone or choose endpoints with the keyboard. Accept a walk for 15 minutes, cancel or complete it.
- **Quiet spaces, My Festive Journey and CalmAssist** show available rest areas, upcoming sensory changes, planned visits and communication cards. Submission requires explicit consent.
- **CrowdGuard and Command Center** show simulated movement, occupancy, access restrictions and alerts. Staff can manage paths and acknowledge or resolve requests.
- **Scenario Lab and Allocation** switch among 14 presets and actions, compare three routing methods and display actual benchmark outputs. Mass rerouting runs a 150-person trial without enrolling attendees.

## How it works

```mermaid
flowchart LR
  A[React attendee] --> API[FastAPI]
  B[React organizer] --> API
  API --> S[Application services]
  S --> G[Simulation and CrowdGuard]
  S --> R[Weighted Dijkstra and allocation]
  S --> E[Rule-based explanations]
  S --> D[Repository]
  D --> DB[(SQLite)]
```

React Router, Tailwind, Lucide, Recharts and local fonts run under Vite. FastAPI and Pydantic validate requests. Python heapq computes nonnegative weighted routes. Every strategy in the primary comparison sees prior holds. The dynamic strategy additionally scores live exposure and congestion. SQLite serializes booking writes.

| Directory | Responsibility |
| --- | --- |
| frontend/src | Screens, responsive SVG, polling, API client and charts |
| backend/core | Graph search, risk, synthetic sampling and group allocation |
| backend/data | Initial graph and measurements, schedule and scenarios |
| backend | API, services, identity, explanations and repository |
| tests and frontend/tests | Pytest and Playwright |
| evaluation/results | Trial CSV, JSON and summary used by the organizer |
| scripts | Windows setup, seed and startup |

Read the [demo](docs/demo-script.md), [architecture](docs/architecture.md), [algorithms](docs/algorithms.md), [API](docs/api.md), [security notes](docs/security.md) and [future AWS plan](docs/aws-migration.md). The simulation advances on requests. The thresholds are demonstration heuristics, visitor position is manually selected and walk acceptance is first come, first served. No external notifications or cloud integrations are active.

