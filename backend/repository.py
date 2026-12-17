import json
import sqlite3
from contextlib import closing, contextmanager
from typing import Protocol


class Repository(Protocol):
    def prune(self): ...
    def get(self, kind, key, default=None): ...
    def save(self, kind, key, record): ...
    def records(self, kind, owner=None, limit=200): ...


class SQLite:
    def __init__(self, db):
        self.db = db

    def get(self, kind, key, default=None):
        row = self.db.execute(
            "SELECT body FROM records WHERE kind=? AND id=?", (kind, key)
        ).fetchone()
        return json.loads(row[0]) if row else default

    def save(self, kind, key, record):
        self.db.execute(
            "INSERT OR REPLACE INTO records(kind,id,owner,body) VALUES (?,?,?,?)",
            (kind, key, record.get("user"), json.dumps(record)),
        )
        return record

    def records(self, kind, owner=None, limit=200):
        query = "SELECT body FROM records WHERE kind=?"
        params = [kind]
        if owner is not None:
            query += " AND owner=?"
            params.append(owner)
        return [
            json.loads(row[0])
            for row in self.db.execute(
                query + " ORDER BY seq DESC LIMIT ?", (*params, limit)
            )
        ]

    def prune(self):
        self.db.execute(
            "DELETE FROM records WHERE kind='history' AND seq < (SELECT seq FROM records WHERE kind='history' ORDER BY seq DESC LIMIT 1 OFFSET 359)"
        )
        self.db.execute(
            "DELETE FROM records WHERE kind='session' AND json_extract(body,'$.expires')<=unixepoch()"
        )


@contextmanager
def transaction(path):
    with closing(sqlite3.connect(path, timeout=15, check_same_thread=False)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute(
            "CREATE TABLE IF NOT EXISTS records(seq INTEGER PRIMARY KEY, kind TEXT NOT NULL,id TEXT NOT NULL,owner TEXT,body TEXT NOT NULL CHECK(json_valid(body)), UNIQUE(kind,id))"
        )
        db.execute("CREATE INDEX IF NOT EXISTS by_owner ON records(kind,owner,seq)")
        yield SQLite(db)
