"""Variable-length unseen traces plus real HTTP/persistence throughput.

Run from repository root: python scripts/stress.py
"""
import json
import platform
import random
import statistics
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.engine import audit, load_policy
from src.server import build_server
from src.store import Store


def trace(rng, call_id, length):
    events = [{"seq": 0, "at_ms": 0, "kind": "call_start"}]
    consent = identity = False
    expected = set()
    for seq in range(1, length-1):
        kind = rng.choices(["utterance", "consent_granted", "consent_revoked", "identity_verified", "identity_revoked", "account_read", "payment"], weights=[75,5,2,5,2,8,3])[0]
        event = {"seq": seq, "at_ms": seq*250, "kind": kind}
        if kind == "utterance":
            event.update(speaker=rng.choice(["agent", "customer"]), text="Let us review the available account information and discuss the next steps.")
        elif kind.startswith("consent_"):
            consent = kind == "consent_granted"
        elif kind.startswith("identity_"):
            identity = kind == "identity_verified"
        else:
            if not consent: expected.add(("CONSENT_REQUIRED", seq))
            if not identity: expected.add(("IDENTITY_REQUIRED", seq))
        events.append(event)
    events.append({"seq": length-1, "at_ms": length*250, "kind": "call_end"})
    return {"call_id": call_id, "sources": ["transcript", "actions"], "events": events}, expected


def run():
    rng = random.Random(20261205)
    policy = load_policy()
    profiles = []
    for length, count in [(20, 2000), (200, 2000), (2000, 500)]:
        trials = []
        latencies = []
        correct = 0
        for trial in range(3):
            engine_seconds = 0
            for n in range(count):
                call, expected = trace(rng, f"{length}-{trial}-{n}", length)
                start = time.perf_counter()
                result = audit(call, policy)
                elapsed = time.perf_counter()-start
                engine_seconds += elapsed
                latencies.append(elapsed*1000)
                actual = {(f["rule"], f["seq"]) for f in result["findings"]}
                if actual != expected: raise AssertionError("generated-trace oracle mismatch")
                correct += 1
            trials.append(count/engine_seconds)
        latencies.sort()
        profiles.append({"events_per_call": length, "calls_checked": correct,
                         "trials_calls_per_second": trials,
                         "mean_calls_per_second": statistics.mean(trials),
                         "stdev_calls_per_second": statistics.stdev(trials),
                         "p95_ms": latencies[int(.95*(len(latencies)-1))],
                         "p99_ms": latencies[int(.99*(len(latencies)-1))]})
    with tempfile.TemporaryDirectory() as temp:
        store = Store(Path(temp)/"stress.sqlite3")
        server = build_server(store, port=0)
        server.RequestHandlerClass.log_message = lambda *args: None
        thread = threading.Thread(target=server.serve_forever, daemon=True); thread.start()
        def submit(i):
            call, _ = trace(random.Random(i), f"http-{i}", 200)
            req = Request(f"http://127.0.0.1:{server.server_port}/api/audit", data=json.dumps(call).encode(), headers={"Content-Type": "application/json"})
            started = time.perf_counter()
            with urlopen(req, timeout=30) as response:
                if response.status != 201: raise AssertionError("ingestion failed")
                response.read()
            return (time.perf_counter()-started)*1000
        start = time.perf_counter()
        try:
            with ThreadPoolExecutor(max_workers=8) as pool:
                timings = list(pool.map(submit, range(500)))
            seconds = time.perf_counter()-start
            integrity = store.verify()
        finally:
            server.shutdown(); server.server_close(); thread.join()
    timings.sort()
    result = {"environment": {"python": platform.python_version(), "platform": platform.platform(), "processor": platform.processor()},
              "seed": 20261205, "engine_profiles": profiles,
              "http_persistence": {"calls": 500, "concurrent_clients": 8, "events_per_call": 200,
                                   "seconds": seconds, "calls_per_second": 500/seconds,
                                   "p95_ms": timings[int(.95*499)], "p99_ms": timings[int(.99*499)],
                                   "chain_verified": integrity["valid"]},
              "limitations": "Synthetic English traces and local HTTP only. Engine profiles exclude generation and independent oracle comparison. HTTP includes generation, serialization, request, audit, SQLite commit and response. Three engine trials are descriptive, not a production SLA."}
    Path("docs/stress-results.json").write_text(json.dumps(result, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    run()
