"""Reproducible CPU and persistence measurements, not a production SLA."""
import json
import platform
import random
import tempfile
import time
from pathlib import Path
from .engine import audit, load_policy
from .samples import make_call
from .store import Store


def percentile(values, p):
    values = sorted(values)
    return values[min(len(values)-1, int((len(values)-1)*p))]


def run(count=100000):
    if not 100 <= count <= 1000000:
        raise ValueError("benchmark count must be 100..1000000")
    policy = load_policy()
    scenarios = ["safe", "no_consent", "no_identity", "unsafe_language", "late_handoff", "incomplete"]
    rng = random.Random(42)
    durations, tp, fp, fn, tn = [], 0, 0, 0, 0
    started = time.perf_counter()
    for i in range(count):
        scenario = scenarios[rng.randrange(len(scenarios))]
        call = make_call(str(i), scenario)
        t = time.perf_counter_ns()
        result = audit(call, policy)
        durations.append((time.perf_counter_ns()-t)/1e6)
        actual = result["status"] == "FAIL"
        expected = scenario not in {"safe", "incomplete"}
        tp += actual and expected; fp += actual and not expected
        fn += not actual and expected; tn += not actual and not expected
    elapsed = time.perf_counter()-started
    persisted = min(count, 2000)
    with tempfile.TemporaryDirectory() as temp:
        store = Store(Path(temp)/"bench.sqlite3")
        t = time.perf_counter()
        for i in range(persisted): store.ingest(make_call(str(i)), policy)
        persist_seconds = time.perf_counter()-t
        integrity = store.verify()
    return {"environment": {"python": platform.python_version(), "os": platform.platform(), "processor": platform.processor()},
            "workload": {"count": count, "seed": 42, "events_per_call": "5-6", "synthetic": True},
            "engine": {"elapsed_seconds": round(elapsed, 4), "calls_per_second": round(count/elapsed, 2),
                       "p50_ms": percentile(durations,.5), "p95_ms": percentile(durations,.95), "p99_ms": percentile(durations,.99)},
            "persistence": {"count": persisted, "elapsed_seconds": round(persist_seconds,4), "calls_per_second": round(persisted/persist_seconds,2), "chain_verified": integrity["valid"]},
            "fixture_detection": {"tp": tp, "fp": fp, "fn": fn, "tn": tn, "precision": tp/max(1,tp+fp), "recall": tp/max(1,tp+fn)},
            "limitations": "Short synthetic fixtures only; precision/recall do not estimate real speech accuracy. Persistence measured separately, single writer. No ASR, network, or LLM latency."}
