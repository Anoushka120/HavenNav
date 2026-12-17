# Service and repository contracts

## Invocation

The trusted adapter verifies a credential, constructs an immutable Principal with a stable user ID, role and optional expiration, then invokes Services in one Store.atomic() context. Never take identity, role or time from the request body. LocalVerifier checks the digest of a random bearer and expiry. The HTTP layer validates commands from backend/models.py. Non-HTTP adapters must construct the same validated commands and validate Zone inputs. The local session digest is private to the revocation adapter. Application methods require the correct role even when called directly.

```python
with store.atomic() as repo:
    principal = verifier.verify(token)
    app = Services(repo, principal, provider=explanations, benchmark=read_summary)
    result = app.accept(Booking.model_validate(payload))
# Only return result after successful context exit.
```

Errors must propagate through the context manager. The adapter must roll back all effects on failure and map Problem.status after leaving the scope. Do not catch a conflict inside a unit and then commit its staged changes. A command must observe its own staged writes. No assumption about a shared database connection crosses this interface. SQLiteStore uses BEGIN IMMEDIATE, a per-operation savepoint for holds and function-scoped dependency cleanup before sending success. Local calls that only read can still take the write lock. The future adapter must implement optimistic validation including the versions of all reads that informed a decision.

## Operations

The Python Protocol in backend/contracts.py specifies method signatures. Records use JSON-compatible values. All reads are detached projections.

| Operation | Result and guarantees |
| --- | --- |
| snapshot, telemetry | Consistent versioned graph or None before initialization. Last 1–100 samples in chronological order. Read the current sample from snapshot. |
| apply_venue(VenueChange) | Return the new integer revision, exactly expected + 1 or 1 on creation. Compare the previous revision before any change. Commit the graph projection, new hold and all terminal transitions together. Reject duplicate active owners, invalid releases, overcommit, closed edges and inconsistent counters. Other staged alert, history, receipt and staff writes share the same atomic scope. |
| active_holds, reservation | Iterate only active holds in ascending creation time then ID. The adapter streams batches. Optional owner filter. A point lookup returns a record or None. Application code verifies ownership before disclosing any result. |
| latest_alert, create_alert | Latest by creation time for one zone. Same ID in the same zone returns the existing item. An open alert takes precedence over a new candidate. Concurrent writers must guard the zone head as well as the venue version. |
| patch, create | Conditional field merge with expected values, or insert only if absent. Identity, ownership and creation fields are immutable. Return the resulting record. Conflicting preconditions raise Conflict. |
| profile, update_profile, assistance, set_plan | Owner-scoped profile read and partial edit, insert-only consented request and replacement of an ordered plan. Ownership comes from Principal. Authorization and validation precede persistence. |
| page, counts | Immutable creation order newest first using an exclusive positive integer cursor. Return Page(items, next_cursor) with 1–100 requested items, default 50. Editing an item cannot move it to another page. Owner filter applies before limiting. Queue counts span all pages. |
| evaluation, record_sample, prune | Publish a disposable trial, append one measurement or apply retention. New adapters should express cleanup through expiry attributes and scheduled work. Never use physical deletion timing to decide whether a hold is active. |

The snapshot in VenueChange is a logical projection. The local adapter serializes it to a JSON document. Cloud adapters can diff it into conditional updates. The explicit releases and booking are the authoritative reservation mutations. Revalidation runs the same application logic on telemetry updates, restrictions, profile changes and holds. It tests every onward zone, direction, access, freshness, exposure exclusions and capacity. Counters are rebuilt from observed occupancy and eligible reservations, oldest first. Full intermediate zones invalidate transit but only destinations and edges receive holds.

## Transport behavior

GET /organizer/alerts, /organizer/checkins, /organizer/audit and /checkins/me accept limit and before. The next page cursor is returned in X-Next-Cursor when present. Lists retain the existing JSON shape. Page cursors do not grant authority. Use bounded retention and never log response bodies.

POST /reservations accepts the ordered path, start, end, optional positive version from /route and optional request_id. POST /checkin also accepts request_id. Use 8–80 ASCII letters, digits, underscores or hyphens. Key scope is the authenticated subject and operation. The receipt stores the command digest and result ID for 24 hours. Retrying the same command with its key retrieves the current record without allocating or notifying again. Changing the body with the same key conflicts. Legacy clients can omit the key but lose replay guarantees. A second unkeyed concurrent walk is still denied. Route acceptance recalculates at the current sample under the owner's stored profile. Stale supplied revisions return 409. Matching terminal retries succeed without decrementing again. Opposite or expired transitions conflict. Automatic expiry is lazy on venue reads and mutations.

Errors use 401 for absent or expired authentication, 403 for disallowed roles, 404 for unknown or foreign reservations, 409 for conditional conflicts, 422 for invalid input or missing consent and 429 for login throttling. Do not retry a stale path automatically. Refetch and ask the visitor to review it.

The local benchmark reader is injected separately. ExplanationProvider sees frozen WalkFacts or Reading values only. A provider returns prose, never path or severity fields. Timeouts, connection failures and invalid text fall back to deterministic Rules. A future model adapter must verify factual consistency before returning text.

