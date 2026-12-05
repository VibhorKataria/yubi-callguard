import json
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from src.samples import make_call
from src.store import Store, Conflict


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.temp.name) / "test.sqlite3")

    def tearDown(self):
        self.temp.cleanup()

    def test_parallel_replay_exactly_one_record(self):
        with ThreadPoolExecutor(max_workers=12) as pool:
            results = list(pool.map(lambda _: self.store.ingest(make_call()), range(60)))
        self.assertEqual(sum(created for _, created in results), 1)
        self.assertEqual(self.store.summary()["total"], 1)
        self.assertTrue(self.store.verify()["valid"])

    def test_parallel_unique_calls(self):
        with ThreadPoolExecutor(max_workers=12) as pool:
            list(pool.map(lambda n: self.store.ingest(make_call(str(n))), range(60)))
        self.assertEqual(self.store.verify()["checked"], 60)
        self.assertTrue(self.store.verify()["valid"])

    def test_conflict_does_not_overwrite(self):
        self.store.ingest(make_call())
        with self.assertRaises(Conflict): self.store.ingest(make_call(scenario="no_consent"))
        self.assertEqual(self.store.list()[0]["status"], "PASS")

    def test_tampering_detected(self):
        self.store.ingest(make_call())
        with self.store.connect() as db:
            db.execute("UPDATE audits SET result='{}'")
        self.assertFalse(self.store.verify()["valid"])

    def test_policy_change_requires_revision(self):
        from src.engine import load_policy
        self.store.ingest(make_call())
        policy = load_policy(); policy["version"] = "next"
        with self.assertRaises(Conflict): self.store.ingest(make_call(), policy)

    def test_index_metadata_tampering_detected(self):
        self.store.ingest(make_call())
        with self.store.connect() as db:
            db.execute("UPDATE audits SET call_id='different-call'")
        self.assertFalse(self.store.verify()["valid"])
