# CallGuard architecture

CallGuard is a continuous call-auditing framework, implemented as a deterministic temporal monitor with a local review service. It consumes transcripts **and trusted action telemetry**. It does not generate phone calls, transcribe audio, authenticate callers, or block an upstream agent's actions. Those are integration boundaries, not simulated capabilities.

## Execution flow

```mermaid
flowchart LR
    A[ASR transcript adapter] --> C[Ordered call envelope]
    B[Trusted agent action logs] --> C
    C --> D[Schema and lifecycle validation]
    P[Versioned policy JSON] --> E[Temporal safety monitor]
    D --> E
    E --> F[PASS / FAIL / REVIEW + evidence]
    F --> G[SQLite transaction + idempotency]
    G --> H[Hash-linked audit records]
    G --> I[Review API and dashboard]
```

The supplied adapters are JSON and JSONL, allowing a deployment to integrate any telephony or speech system. The demo deliberately runs without API keys or external services.

## State and temporal semantics

Events must have strictly increasing sequence numbers and nondecreasing integer timestamps, in milliseconds since call start. Sequence resolves equal timestamps. Sorting input silently is unsafe: it could make a grant appear before an unauthorized action. Invalid ordering is rejected.

Let `C(t)` and `I(t)` be active consent and verified identity immediately before event `t`. Both start false. Grants set state; revocations clear it. For every protected action `a`:

`protected(a) => C(a) AND I(a) AND NOT escalation_pending(a)`

The monitor reports each failed conjunct with its event sequence. It never retroactively repairs earlier findings when permission arrives later.

For escalation request `r` and matching handoff `h`, the policy requires `h.time - r.time <= 30,000 ms`. The first pending request establishes the deadline. Further requests cannot reset it. An overdue request produces one deadline finding; it remains pending and continues to prohibit protected actions until handoff. Ending a call with a pending request produces a missing-handoff finding. A prefix without call_end is REVIEW unless an observed violation already makes it FAIL. Time is event time, not wall-clock time: a stalled upstream feed needs an external watchdog.

Language policies scan **agent** utterances only, using configured regular expressions. Customer requests and prompt injections cannot alter monitor state. These checks are lexical heuristics: negation, paraphrase, mixed languages, obfuscation, and ASR errors can produce false results. They are neither legal compliance rules nor semantic guarantees.

## Three-valued outcome

* FAIL: at least one observed violation, even if some evidence is absent.
* REVIEW: no observed violation, but a required source is missing or the call is unfinished.
* PASS: a completed call, declared source coverage, and no configured check failed.

PASS is conditional on telemetry being complete and truthful. The API's `sources` field is a coverage declaration, not cryptographic proof. Never grant untrusted callers direct production ingestion access.

## Persistence and concurrency

Each immutable call revision has a unique `call_id`. A SQLite `BEGIN IMMEDIATE` transaction serializes the existence check, predecessor lookup, and insert. A UNIQUE index is the final collision guard. Identical replay returns the original result without another record. Different input or policy under an existing ID returns 409. Use a new revision ID (for example `call-42:r2`) for an updated snapshot; revisions are separate audit observations and dashboard counts, not deduplicated physical calls.

Each result stores the canonical input hash, policy hash, policy version, rule IDs, event sequence, timestamps, and severity. Raw transcripts are not persisted. Keep source envelopes in an access-controlled upstream archive if reviewers need original wording. The dashboard safely renders untrusted identifiers with textContent.

Records form `H_i = SHA256(H_(i-1) || canonical_result || created_at)`. Verification also checks indexed metadata against result metadata. This detects modification and broken internal links against the retained chain. It **does not** prevent an administrator from rewriting the entire chain or deleting an ending suffix. Periodically anchor the head hash and record count outside this database for that threat model. This project does not implement external anchoring or claim a tamper-proof ledger.

## Scale and operational limits

100,000 calls/day is approximately 1.16 completed calls/second on average; 10x is 11.57. Actual sizing must consider burstiness, call length, ingestion frequency, hardware, and upstream ASR latency. Benchmark both monitor CPU and HTTP plus durable writes; see committed measurement JSON.

For E events, P lexical patterns and total transcript length T, monitoring is O(E + P*T) for the shipped bounded patterns, plus canonical serialization/hashing of the input. The monitor holds constant temporal state and O(F) findings; the submitted envelope and serialization use O(input size). SQLite has one writer; disk commit latency and write contention are the likely first bottleneck, followed by repeated full-snapshot audits for long active calls.

At greater scale: authenticate collectors; partition a durable event queue by physical call ID; use incremental monitors with checkpoints and watermarks; persist through batched writers into PostgreSQL; separate review queries from ingestion; enforce retention and encryption; anchor audit heads; add OpenTelemetry metrics and dead-letter/retry handling. These are proposed extensions, not components claimed to be running here.

## Local service boundary

The standard-library threaded HTTP server is a demonstration ingress, not a hardened internet service. It binds to loopback by default, caps bodies at 2 MB, times out connections, rejects foreign browser origins for writes, and requires JSON. Docker publishes it only to loopback in the documented command. Production requires TLS, authentication, authorization, rate/concurrency limits, signed telemetry, and an ingress server. No real customer data is included.
