# API quick reference

See [operation contracts](contracts.md) for reservation versions, retry IDs, bounded queues, cursor headers, GET /organizer/audit and throttling. Live comparisons and the default benchmark rows use shared capacity feedback.

Open [Swagger](http://127.0.0.1:8000/docs) for interactive request models or [OpenAPI](http://127.0.0.1:8000/openapi.json). Send application/json. Include Authorization with Bearer followed by the issued token on private endpoints.

| Scope | Operations |
| --- | --- |
| Public | GET /health, /venue, /zones, /schedule |
| Identity | POST /auth/login, /auth/logout and GET /auth/me |
| Attendee profile | POST /profiles, GET or PATCH /profiles/me |
| Walks | POST /route, /reservations, /reservations/{id}/complete, DELETE /reservations/{id}, GET /reservations/me |
| Discovery | GET /quiet-spaces?start=gate, GET /journey?start=gate, PATCH /journey |
| Assistance | POST /checkin, GET /checkins/me |
| Staff queues | GET /organizer/alerts or /organizer/checkins, PATCH either path with /{id} appended |
| Staff simulation | POST /organizer/scenarios, /organizer/simulation/tick, /organizer/simulation/reset, PATCH /organizer/pathways/{id} |
| Staff evaluation | POST /organizer/evaluate, GET /organizer/analytics |

Try a private trip in PowerShell. Keep the token out of logs.

```powershell
$base = 'http://127.0.0.1:8000'
$session = Invoke-RestMethod "$base/auth/login" -Method Post -ContentType application/json -Body '{"role":"attendee"}'
$headers = @{Authorization = "Bearer $($session.token)"}
Invoke-RestMethod "$base/route" -Method Post -Headers $headers -ContentType application/json -Body '{"start":"gate","end":"market"}'
```

Use the ordered path from /route with the same start and end to reserve. A valid query with no permitted walk returns available=false. A failed booking returns 409. Invalid input returns 422, missing identity 401, denied role 403 and unknown or hidden reservations 404. Read detail in errors. A successful checkin or booking returns 201. Staff status values are acknowledged and resolved. The latest evaluation is a simulation and never writes live reservations.

