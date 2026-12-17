# Local security and privacy

Keep both processes on loopback. A generated organizer secret is stored in the ignored .env file for local setup. The database stores a random salt and a PBKDF2-HMAC-SHA256 digest with 600,000 iterations. The seed process leaves an existing hash unchanged. Do not share .env, database copies, browser storage or test artifacts.

Login returns an opaque random bearer token. The client keeps it in sessionStorage. SQLite keeps its SHA-256 digest and an expiry 24 hours after issuance. Logout revokes that token. An anonymous visitor has no recovery credential. Opening a fresh session will not restore the former profile. Presentation settings may persist in browser local storage.

FastAPI dependencies separate attendee and organizer endpoints. Personal records derive the owner from the bearer session. Reservation mutations verify ownership and return 404 for another visitor's record. The API rejects extra request properties, requires explicit true consent for assistance and validates categories, IDs and bounded fields. SQL values use bound parameters. CORS lists local development origins. React renders submitted text as text. The startup command disables API access logs.

SQLite is unencrypted. Local processes with filesystem access can read records. The system collects no required name or diagnosis. Avoid identifying or medical details in free text. Showing a communication card is local UI behavior. Sending the form stores a simulated request accessible to organizers. There is no external dispatch. Assistance and profile records persist beyond sign-out. Telemetry is bounded to 360 samples.

Login allows eight organizer attempts and 60 anonymous sign-ins per role and hashed direct peer per 60-second window. All attempts count. No forwarded header is trusted. Logout revokes the bearer and releases the session owner's active walk. API responses request no-store caching. Staff mutations write actor, action, target and time in the same transaction. Audit entries never include assistance text, profile fields or tokens.

Sampling prunes expired sessions, attempts and receipts. Anonymous users, profiles and plans age out after seven days. Terminal walks and resolved queues plus staff audit entries are retained for about 30 days. Open assistance remains until resolved. Local records and backups are plaintext. Pseudonymous records may still be sensitive. Clock-based cleanup requires reads or ticks. Before sharing the app, add identity recovery, distributed throttling, protected session storage, HTTPS, verified deletion, durable audit export and privacy and accessibility reviews. Automated negative tests cover common authorization mistakes. They do not establish production security.

