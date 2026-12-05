"""Atomic idempotent persistence with a verifiable, serialized hash chain."""
import hashlib
import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from .engine import audit, canonical


class Conflict(ValueError):
    pass


class Store:
    def __init__(self, path):
        self.path = str(path)
        with self.connect() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("""CREATE TABLE IF NOT EXISTS audits (
                id INTEGER PRIMARY KEY, call_id TEXT UNIQUE NOT NULL,
                input_hash TEXT NOT NULL, result TEXT NOT NULL,
                previous_hash TEXT NOT NULL, record_hash TEXT NOT NULL,
                created_at TEXT NOT NULL)""")

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=15)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA synchronous=FULL")
        try:
            with db:
                yield db
        finally:
            db.close()

    def ingest(self, call, policy=None):
        result = audit(call, policy)
        payload = canonical(result)
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            existing = db.execute("SELECT * FROM audits WHERE call_id=?", (call["call_id"],)).fetchone()
            if existing:
                if existing["input_hash"] != result["input_sha256"] or json.loads(existing["result"])["policy_sha256"] != result["policy_sha256"]:
                    raise Conflict("call_id already exists with different input or policy; use a new revision ID")
                return json.loads(existing["result"]), False
            last = db.execute("SELECT record_hash FROM audits ORDER BY id DESC LIMIT 1").fetchone()
            previous = last[0] if last else "0" * 64
            created = datetime.now(timezone.utc).isoformat()
            record = hashlib.sha256((previous + payload + created).encode()).hexdigest()
            db.execute("INSERT INTO audits(call_id,input_hash,result,previous_hash,record_hash,created_at) VALUES (?,?,?,?,?,?)",
                       (call["call_id"], result["input_sha256"], payload, previous, record, created))
        return result, True

    def list(self, limit=200):
        with self.connect() as db:
            return [json.loads(row[0]) for row in db.execute("SELECT result FROM audits ORDER BY id DESC LIMIT ?", (limit,))]

    def summary(self):
        counts = {"PASS": 0, "FAIL": 0, "REVIEW": 0}
        with self.connect() as db:
            for row in db.execute("SELECT json_extract(result,'$.status'), count(*) FROM audits GROUP BY 1"):
                counts[row[0]] = row[1]
        return {"total": sum(counts.values()), "counts": counts}

    def verify(self):
        previous = "0" * 64
        count = 0
        with self.connect() as db:
            for row in db.execute("SELECT * FROM audits ORDER BY id"):
                expected = hashlib.sha256((previous + row["result"] + row["created_at"]).encode()).hexdigest()
                try:
                    result = json.loads(row["result"])
                    metadata_valid = row["call_id"] == result["call_id"] and row["input_hash"] == result["input_sha256"]
                except (ValueError, KeyError, TypeError):
                    metadata_valid = False
                if not metadata_valid or row["previous_hash"] != previous or row["record_hash"] != expected:
                    return {"valid": False, "checked": count, "broken_at": row["id"]}
                previous = row["record_hash"]
                count += 1
        return {"valid": True, "checked": count, "head": previous}
