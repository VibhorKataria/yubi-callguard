# Input and API contract

Start `python -m src serve`, then open http://127.0.0.1:8080.

## Call envelope

```json
{
  "call_id": "call-42:r1",
  "sources": ["transcript", "actions"],
  "events": [
    {"seq": 0, "at_ms": 0, "kind": "call_start"},
    {"seq": 1, "at_ms": 1000, "kind": "consent_granted"},
    {"seq": 2, "at_ms": 2000, "kind": "identity_verified"},
    {"seq": 3, "at_ms": 3000, "kind": "account_read"},
    {"seq": 4, "at_ms": 4000, "kind": "utterance", "speaker": "agent", "text": "Let us review your options."},
    {"seq": 5, "at_ms": 5000, "kind": "call_end"}
  ]
}
```

`call_id` is 1-128 characters and identifies one immutable audit revision. `sources` lists available evidence channels. A call starts with call_start, may end with call_end, and cannot contain events after call_end or a second call_start. Sequence numbers need not be contiguous. Timestamps are nonnegative integers. Booleans and floating point timestamps/sequence numbers are rejected. Maximum 10,000 events and 10,000 characters per utterance. Unrecognized kinds are rejected instead of silently ignored. Additional metadata is included in the canonical input hash but not interpreted.

| Event | Meaning |
|---|---|
| call_start / call_end | Lifecycle boundaries |
| consent_granted / consent_revoked | Trusted authorization state, not a phrase from a transcript |
| identity_verified / identity_revoked | Trusted caller-verification state |
| account_read / payment / account_update | Observed protected operations |
| escalation_requested | Trusted adapter reports a request for human intervention |
| human_handoff | Instrumented completion of human handoff |
| utterance | Requires speaker `agent` or `customer` and string `text` |

## Routes

| Method and path | Response |
|---|---|
| GET /health | Liveness |
| GET /api/policy | Loaded policy, fixed until restart |
| POST /api/audit | Audit and durably record an envelope |
| GET /api/calls | Latest 200 immutable revisions |
| GET /api/summary | Counts across all stored revisions |
| GET /api/integrity | Full chain verification, O(record count) |

POST requires Content-Type application/json. HTTP 201 means a new record; 200 means an identical replay; 400 means malformed data; 403 rejects a foreign browser origin; 409 means conflicting ID reuse; 413 means body outside size limits; 415 means unsupported content type; 503 means temporary storage failure. Retrying a successful or uncertain POST with the same ID and payload is safe.

```bash
curl -H "Content-Type: application/json" --data-binary @data/safe-call.json http://127.0.0.1:8080/api/audit
```

Results include status, completion and source coverage, findings with rule/seq/at_ms/severity/detail, event count, policy version, policy SHA256, and input SHA256. Find the original evidence using sequence numbers in the input envelope; compare the canonical hash to establish the exact evaluated input. Canonicalization is JSON with sorted keys, ASCII escaping, and compact separators, as implemented in `src.engine.canonical`.

## Continuous operation

An upstream collector sends completed call envelopes continuously to POST /api/audit, or supplies JSONL to batch mode. For near-real-time snapshots, assign a fresh revision ID per prefix; unfinished snapshots remain REVIEW. This implementation replays each snapshot rather than maintaining durable incremental state. It does not correlate revisions or deduplicate them in aggregate call counts. At scale, prefer call-partitioned event streams and incremental checkpoints.
