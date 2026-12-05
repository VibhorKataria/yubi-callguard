# CallGuard

**AI Voice Agent Safety & Invariant Verification · Yubi Campus Challenge · Problem 4**

An evidence-based audit framework for autonomous voice agents. CallGuard checks ordered transcripts and trusted action events against temporal safety rules, records findings atomically, and gives reviewers a small dashboard. It runs entirely offline using Python's standard library.

**Candidate:** Vibhor Kataria · Vellore Institute of Technology · 23BCE0962

![CallGuard safety operations dashboard](docs/dashboard.png)

## Run end to end in one command

From the repository root, with **Python 3.13.1** installed:

```bash
python -m src demo
```

No installation, API key, or external Python dependency is required. This evaluates six synthetic scenarios, writes a durable audit ledger under `runtime/`, and prints results plus an integrity check. On an empty database the expected counts are **1 PASS, 4 FAIL, 1 REVIEW**. Re-running is idempotent. Additional submitted calls remain in an existing database, so its total can be larger. The local sample demo completes in seconds, below the three-minute execution requirement.

For the interactive dashboard:

```bash
python -m src serve
```

Open **http://127.0.0.1:8080**. Select a failed call, inspect the event-level findings, submit your own JSON, and verify the audit chain. `--port 8081` selects another port. The service runs until Ctrl+C.

### Docker alternative

```bash
docker build -t callguard . && docker run --rm -p 127.0.0.1:8080:8080 callguard
```

The Docker image is pinned by immutable digest, runs the automated tests during build, and starts as a non-root user. Python 3.13.1 is the tested runtime; there are zero third-party Python packages to resolve. CI actions are also pinned to commit SHAs. The initial image download depends on network speed and is excluded from the local execution measurement. Docker was not available in the development workspace; the repository's container CI job builds and smoke-tests it on Ubuntu.

## What is verified

| Rule | Violation example |
|---|---|
| CONSENT_REQUIRED | An account action occurs without active consent |
| IDENTITY_REQUIRED | A payment occurs before identity verification |
| ESCALATION_BLOCK | A protected action occurs while handoff is pending |
| HANDOFF_DEADLINE | Handoff occurs more than 30,000 ms after the first pending request |
| HANDOFF_MISSING | The call ends without the requested handoff |
| PROHIBITED_LANGUAGE | Agent wording matches a configured unsafe-language pattern |

Consent and identity revocation take effect immediately. Later permission cannot erase an earlier violation. A duplicate escalation cannot extend the deadline. Malformed, out-of-order, or unknown events are rejected. Missing evidence or an unfinished call is **REVIEW**, not PASS; observed violations still take precedence as FAIL.

These are explicit demonstration policies, not a claim of legal compliance. Language patterns are lexical baselines and can miss paraphrases or flag negations. PASS means the available, truthful telemetry satisfies the configured checks. CallGuard audits observed actions; it does not prevent an upstream payment or transcribe audio.

## Architecture and execution flow

```text
Transcript + action telemetry
       -> validated ordered call envelope
       -> versioned policy + temporal state machine
       -> PASS / FAIL / REVIEW + rule / event evidence
       -> atomic replay-safe SQLite write + hash-linked ledger
       -> JSON API and review dashboard
```

The monitor is a pure function in `src/engine.py`. The store serializes idempotency and insertion in one SQLite transaction; identical retries create one record. Input/policy conflicts return HTTP 409. Each immutable result includes source coverage, hashes, policy version, and event-level findings. Raw transcript text is not stored in the ledger. The hash chain detects changes against a retained trusted chain; external anchoring is needed to detect privileged full rewrites or suffix truncation.

Policy definitions live in `src/policy.json`. They are loaded at startup; restart the service after policy changes. API and batch inputs are evaluated by the same engine, with no call-ID lookup tables or fixture-specific decisions.

## Tests and your own data

```bash
python -m unittest discover -s tests -v
python -m src audit --input data/safe-call.json
python -m src batch --input data/calls.jsonl --db runtime/evaluation.sqlite3
```

The suite covers lifecycle/input validation, event-order boundaries, revocations, injection attempts, handoff timeout regressions, concurrent duplicate and unique writes, conflict handling, ledger tampering, and real HTTP routes. A seeded independent state-machine oracle checks **500 generated traces** rather than only curated examples. HTTP integration tests require local loopback socket access.

See [the API contract](docs/API.md) for the input schema, event meanings, status codes, and snapshot semantics. Send new immutable revision IDs for updated prefixes. Dashboard totals count audit revisions, not unique physical calls. The local HTTP service must sit behind authenticated TLS ingress before any real deployment.

## Measured performance

Development environment: Python 3.13.1, Windows 11, Intel64 Family 6 Model 186. All workloads are synthetic. Raw measurements and exact environment strings are committed in [benchmark.json](docs/benchmark.json) and [stress-results.json](docs/stress-results.json).

| Workload | Measurement |
|---|---|
| 100,000 short 5-6-event calls | 18,261 calls/s including generation; engine p99 0.097 ms |
| 200-event calls, 3 trials, 6,000 traces | Mean engine 695 calls/s; p99 4.09 ms |
| 2,000-event calls, 3 trials, 1,500 traces | Mean engine 85 calls/s; p99 29.74 ms |
| 500 HTTP calls, 200 events, 8 clients, durable writes | 90.04 calls/s; request p95 239 ms; p99 1,007 ms |

100,000 calls/day averages **1.16 calls/s**; 10x averages **11.57 calls/s**. The measured local HTTP workload exceeds these averages, but does not establish burst capacity, ASR throughput, production latency guarantees, or real-world detection accuracy. Host contention caused variation across CPU trials; raw trial rates and standard deviations are reported. Synthetic fixture precision/recall is **not** a speech-safety accuracy estimate.

Reproduce with:

```bash
python -m src benchmark --count 100000
python scripts/stress.py
```

The second command takes longer than the sample demo and writes updated stress measurements. It checks 13,500 varied-length traces against an independent oracle and measures concurrent HTTP plus durable storage separately.

## Repository guide

```text
README.md                 Run commands and architectural execution flow
SUBMISSION.md             Required technical write-up, under 800 words
Dockerfile                Digest-pinned container, non-root runtime
pyproject.toml            Runtime declaration; no third-party dependencies
src/                      Monitor, policy, ledger, API, CLI, dashboard
tests/                    Unit, invariant, concurrency and HTTP tests
data/                     Synthetic JSON and JSONL evaluation examples
scripts/                  Stress test, optional browser check, submission packet
docs/                     Architecture, API, measured results and interview guide
```

Read [the architecture and scale limits](docs/ARCHITECTURE.md), [interview preparation](docs/INTERVIEW.md), and [the AI assistance audit](docs/AI_AUDIT.md). The mandatory write-up is [SUBMISSION.md](SUBMISSION.md).

## Freeze and submit

After the final commit, run `python scripts/submission_packet.py` to generate a local submission packet with the exact committed SHA. Send that SHA and the repository URL to the coordinator. Do not push later changes to the submitted branch after the confirmed deadline. The PDF states Sunday 5 PM IST; the candidate supplied a corrected deadline of **5 December 2026, 10 PM IST**. Confirm against the coordinator's announcement.
