# Problem 4 - AI Voice Agent Safety & Invariant Verification

Candidate Name: Vibhor Kataria

Institution & Roll Identifier: Vellore Institute of Technology | 23BCE0962

GitHub Repository Link: https://github.com/VibhorKataria/yubi-callguard

Target Commit Hash: {{FROZEN_COMMIT_SHA}}

The exact frozen SHA is inserted into the generated submission packet after committing; a tracked file cannot contain its own resulting Git commit hash.

## 1. Problem Definition

Continuously audit voice-agent calls for configured safety violations at a target volume of 100,000 calls/day. Transcripts alone cannot establish whether sensitive account actions were authorized, so the framework evaluates transcripts alongside trusted action events. Incomplete evidence must not produce a misleading safety assurance.

## 2. Solution Approach with Use Case

1. An instrumented collector supplies an ordered call envelope.
2. The framework validates event types, lifecycle, timestamps, and sequence numbers.
3. A versioned policy and temporal state machine evaluate each event.
4. Reviewers receive PASS, FAIL, or REVIEW with rule IDs and event-level evidence.
5. Results are durably recorded and displayed in a dashboard.

For example, an account read after consent revocation fails even if identity remains verified. Deterministic checks make these authorization decisions repeatable; an LLM judge would introduce unnecessary nondeterminism. Lexical transcript checks are explicitly limited heuristics.

## 3. User Interface Design

A responsive dashboard shows outcome counts, a filterable review queue, findings, policy/input hashes, a JSON audit form, and ledger verification. Untrusted identifiers render as text. Synthetic scenarios demonstrate passing, violating, late-handoff, and incomplete calls.

## 4. System Architecture & Technical Approach

Python 3.13.1, without third-party dependencies, implements a pure monitor, SQLite ledger, threaded local HTTP API, and static dashboard. For every protected action, active consent AND verified identity AND no pending escalation are required. Handoff must occur within an inclusive 30,000-ms deadline. Sequence numbers resolve equal timestamps; disorder is rejected rather than silently sorted.

Runtime is O(events + patterns × transcript length) for shipped patterns, plus canonical hashing. Temporal state is constant; findings and envelope serialization consume additional space. Docker and CI actions are pinned to immutable digests/SHAs.

## 5. Invariants, Concurrency & Edge Conditions

Revocation is immediate; later grants cannot erase findings. Repeated escalation cannot extend a deadline. Expired escalation continues prohibiting protected actions until handoff. Missing sources or unfinished calls require REVIEW unless an observed violation makes them FAIL.

SQLite BEGIN IMMEDIATE and a unique call-ID constraint make identical concurrent retries create one record. Conflicting input/policy reuse is rejected. Results include canonical input/policy hashes and hash-linked records. Tests cover malformed data, injection attempts, boundary timestamps, concurrent writes, tampering, API behavior, and 500 generated traces against an independent oracle.

## 6. Empirical Benchmarks & Performance Metrics

Windows 11, Python 3.13.1, Intel64 Family 6 Model 186; seeded synthetic workloads only. The 100,000 short-call run measured 18,261 calls/s including generation. Three-trial 200-event monitoring averaged 695 calls/s, p99 4.09 ms. For 2,000 events, mean throughput was 85 calls/s, p99 29.74 ms. Concurrent HTTP plus durable SQLite ingestion measured 90.04 calls/s across 500 calls, 200 events each, eight clients; request p95/p99 were 239/1,007 ms. All 13,500 stress traces matched the oracle and the persisted chain verified. Raw trial variability and methodology are committed. Synthetic detection scores do not estimate real speech accuracy.

## 7. Trade-Off Analysis & Scalability Limits

100,000 calls/day averages 1.16 calls/s; 10x averages 11.57. Local measurements exceed these averages without proving production burst capacity. SQLite offers reproducibility but serializes writers. Large repeated snapshots and durable commits are primary scaling limits. Proposed remediation uses call-partitioned queues, incremental checkpoints, batched PostgreSQL writes, and authenticated ingress.

This auditor detects observed violations; it does not block upstream actions, perform ASR, or guarantee semantic safety. Telemetry authenticity is an integration requirement. External head anchoring is necessary against privileged chain rewriting/truncation.

## 8. AI Assistance Audit Log

OpenAI Codex, GPT-6 family per session identification, assisted implementation, tests, and documentation. No external LLM runs in the application. AI-generated timeout logic initially cleared pending escalation, permitting later actions to escape its check. Review separated overdue reporting from pending state; a regression now requires timeout, action-block, and missing-handoff findings. See docs/AI_AUDIT.md for diagnosis and additional validation.
