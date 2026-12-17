"""Local transactional adapter. No FastAPI types or authorization policy."""

import json
import sqlite3
from contextlib import closing, contextmanager
from uuid import uuid4

from .contracts import Conflict, Page, Problem, VenueChange


class SQLite:
    def __init__(self, db):
        self.db = db

    def get(self, kind, key, default=None):
        row = self.db.execute(
            "SELECT body FROM records WHERE kind=? AND id=?", (kind, key)
        ).fetchone()
        return json.loads(row[0]) if row else default

    def save(self, kind, key, record):
        # Preserve the original insertion key on edits so cursors remain stable.
        self.db.execute(
            """INSERT INTO records(kind,id,owner,body) VALUES (?,?,?,?)
            ON CONFLICT(kind,id) DO UPDATE SET body=excluded.body,owner=excluded.owner""",
            (kind, key, record.get("user"), json.dumps(record, allow_nan=False)),
        )
        return record

    def create(self, kind, key, item):
        if self.get(kind, key) is not None:
            raise Conflict()
        return self.save(kind, key, item)

    def patch(self, kind, key, changes, expected):
        current = self.get(kind, key)
        if current is None or any(current.get(k) != v for k, v in expected.items()):
            raise Conflict()
        if any(
            k in changes and changes[k] != current.get(k)
            for k in ("id", "user", "created")
        ):
            raise Conflict()
        return self.save(kind, key, current | changes)

    def page(self, kind, *, owner=None, limit=50, before=None):
        if not 1 <= limit <= 100 or before is not None and not 0 < before < 2**63:
            raise Problem("Invalid page bounds", 422)
        sql = "SELECT seq,body FROM records WHERE kind=?"
        args = [kind]
        if owner is not None:
            sql += " AND owner=?"
            args.append(owner)
        if before is not None:
            sql += " AND seq<?"
            args.append(before)
        rows = self.db.execute(
            sql + " ORDER BY seq DESC LIMIT ?", (*args, limit + 1)
        ).fetchall()
        return Page(
            [json.loads(row[1]) for row in rows[:limit]],
            rows[limit - 1][0] if len(rows) > limit else None,
        )

    def snapshot(self):
        return self.get("state", "venue")

    def telemetry(self, count):
        return self.page("history", limit=count).items[::-1]

    def record_sample(self, at, zones):
        self.create("history", str(uuid4()), dict(time=at, zones=zones))

    def profile(self, user):
        profile = self.get("profile", user)
        if not profile or profile.get("user") != user:
            raise Problem("Profile not found", 404)
        return profile

    def update_profile(self, user, changes):
        return self.patch("profile", user, changes, {"user": user})

    def assistance(self, item):
        return self.create("checkin", item["id"], item)

    def set_plan(self, user, selected):
        return self.save("itinerary", user, dict(user=user, selected=selected))

    def evaluation(self, trial):
        self.save("state", "evaluation", trial)

    def latest_alert(self, zone):
        row = self.db.execute(
            """SELECT body FROM records WHERE kind='alert' AND json_extract(body,'$.zone')=?
          ORDER BY json_extract(body,'$.created') DESC,seq DESC LIMIT 1""",
            (zone,),
        ).fetchone()
        return json.loads(row[0]) if row else None

    def create_alert(self, item):
        old = self.get("alert", item["id"])
        if old:
            if old["zone"] != item["zone"]:
                raise Conflict()
            return old
        live = self.latest_alert(item["zone"])
        if live and live["status"] != "resolved":
            return live
        return self.create("alert", item["id"], item)

    def counts(self):
        return dict(
            active=self.db.execute(
                "SELECT count(*) FROM records WHERE kind='alert' AND json_extract(body,'$.status')!='resolved'"
            ).fetchone()[0],
            waiting=self.db.execute(
                "SELECT count(*) FROM records WHERE kind='checkin' AND json_extract(body,'$.status')='pending'"
            ).fetchone()[0],
        )

    def active_holds(self, user=None):
        sql = """SELECT body FROM records WHERE kind='reservation' AND json_extract(body,'$.status')='active'"""
        if user is not None:
            sql += " AND owner=?"
        cursor = self.db.execute(
            sql + " ORDER BY json_extract(body,'$.created'),id",
            () if user is None else (user,),
        )
        while batch := cursor.fetchmany(64):
            yield from (json.loads(row[0]) for row in batch)

    def reservation(self, key):
        return self.get("reservation", key)

    def apply_venue(self, change: VenueChange):
        """Compare-and-swap the graph and corresponding hold records as one write."""
        current = self.snapshot()
        if (current and current["version"]) != change.expected:
            raise Conflict()
        g = change.snapshot
        if g["version"] != (change.expected or 0) + 1:
            raise Conflict()
        self.db.execute("SAVEPOINT capacity")
        try:
            for t in change.releases:
                self.patch(
                    "reservation",
                    t.id,
                    {"status": t.status},
                    {"status": "active", "user": t.user},
                )
            r = change.booking
            if r:
                if next(self.active_holds(r["user"]), None):
                    raise Conflict()
                self.create("reservation", r["id"], r)
            # Validate final ledger against measurements independently of the planner.
            from collections import Counter

            edges = Counter()
            destinations = Counter()
            lookup = {e["id"]: e for e in g["edges"]}
            for hold in self.active_holds():
                path = hold["path"]
                if len(path) < 2 or len(path) != len(hold["edges"]) + 1:
                    raise Conflict()
                for k, u, v in zip(hold["edges"], path, path[1:]):
                    e = lookup.get(k)
                    if not e or not e["open"] or not g["zones"][v]["open"]:
                        raise Conflict()
                    if (u, v) != (e["from"], e["to"]) and (
                        e["oneway"] or (v, u) != (e["from"], e["to"])
                    ):
                        raise Conflict()
                    edges[k] += 1
                destinations[path[-1]] += 1
            for e in g["edges"]:
                if (
                    edges[e["id"]] != e["reserved"]
                    or not 0 <= e["occupancy"] <= e["capacity"] - e["reserved"]
                ):
                    raise Conflict()
            for k, z in g["zones"].items():
                if (
                    destinations[k] != z["reserved"]
                    or not 0 <= z["count"] <= z["capacity"] - z["reserved"]
                ):
                    raise Conflict()
            self.save("state", "venue", g)
        except Exception:
            self.db.execute("ROLLBACK TO capacity")
            raise
        finally:
            self.db.execute("RELEASE capacity")
        return g["version"]

    def prune(self, now):
        self.db.execute(
            "DELETE FROM records WHERE kind='history' AND seq < (SELECT seq FROM records WHERE kind='history' ORDER BY seq DESC LIMIT 1 OFFSET 359)"
        )
        self.db.execute(
            "DELETE FROM records WHERE kind IN ('session','attempt','receipt') AND json_extract(body,'$.expires')<=?",
            (now,),
        )
        self.db.execute(
            """DELETE FROM records WHERE (kind='audit' OR
          (kind='reservation' AND json_extract(body,'$.status')!='active') OR
          (kind IN ('alert','checkin') AND json_extract(body,'$.status')='resolved'))
          AND COALESCE(json_extract(body,'$.resolved_at'),json_extract(body,'$.created'))<?""",
            (now - 30 * 86400,),
        )
        self.db.execute(
            """DELETE FROM records WHERE kind IN ('profile','itinerary') AND owner IN
            (SELECT id FROM records WHERE kind='user' AND json_extract(body,'$.role')='attendee' AND json_extract(body,'$.created')<?)""",
            (now - 7 * 86400,),
        )
        self.db.execute(
            """DELETE FROM records WHERE kind='user' AND json_extract(body,'$.role')='attendee' AND json_extract(body,'$.created')<?""",
            (now - 7 * 86400,),
        )


@contextmanager
def transaction(path):
    with closing(sqlite3.connect(path, timeout=15, check_same_thread=False)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute(
            "CREATE TABLE IF NOT EXISTS records(seq INTEGER PRIMARY KEY, kind TEXT NOT NULL,id TEXT NOT NULL,owner TEXT, body TEXT NOT NULL CHECK(json_valid(body)), UNIQUE(kind,id))"
        )
        db.execute("CREATE INDEX IF NOT EXISTS by_owner ON records(kind,owner,seq)")
        db.execute("CREATE INDEX IF NOT EXISTS by_kind ON records(kind,seq)")
        db.execute(
            "CREATE INDEX IF NOT EXISTS by_status ON records(kind,json_extract(body,'$.status'),owner)"
        )
        db.execute(
            "CREATE INDEX IF NOT EXISTS by_zone ON records(kind,json_extract(body,'$.zone'),json_extract(body,'$.created'))"
        )
        yield SQLite(db)


class SQLiteStore:
    def __init__(self, path):
        self.path = path

    def atomic(self):
        return transaction(self.path)
