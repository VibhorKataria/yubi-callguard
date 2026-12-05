"""Pure temporal monitor. Event sequence is authoritative; timestamps must agree.

Structured consent/auth events must originate in trusted instrumentation, never
from interpreting untrusted transcript instructions.
"""
import hashlib
import json
import re
from pathlib import Path

POLICY_PATH = Path(__file__).with_name("policy.json")
KINDS = {"call_start", "utterance", "consent_granted", "consent_revoked",
         "identity_verified", "identity_revoked", "account_read", "payment",
         "account_update", "escalation_requested", "human_handoff", "call_end"}


class InvalidCall(ValueError):
    pass


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def load_policy(path=POLICY_PATH):
    policy = json.loads(Path(path).read_text(encoding="utf-8"))
    for pattern in policy["forbidden_patterns"]:
        re.compile(pattern, re.I)
    return policy


def validate(call, policy):
    if not isinstance(call, dict):
        raise InvalidCall("call must be an object")
    if not isinstance(call.get("call_id"), str) or not 1 <= len(call["call_id"]) <= 128:
        raise InvalidCall("call_id must have 1..128 characters")
    if not isinstance(call.get("sources"), list) or any(not isinstance(s, str) or s not in {"transcript", "actions"} for s in call["sources"]):
        raise InvalidCall("sources must contain transcript and/or actions")
    events = call.get("events")
    if not isinstance(events, list) or not 1 <= len(events) <= policy["max_events"]:
        raise InvalidCall("event count outside policy bounds")
    last_time, last_seq = -1, -1
    for event in events:
        if not isinstance(event, dict) or not isinstance(event.get("kind"), str) or event.get("kind") not in KINDS:
            raise InvalidCall("unknown event kind")
        seq, ts = event.get("seq"), event.get("at_ms")
        if type(seq) is not int or seq <= last_seq:
            raise InvalidCall("sequence numbers must strictly increase")
        if type(ts) is not int or ts < last_time or ts < 0:
            raise InvalidCall("timestamps must be nonnegative and monotonic")
        last_seq, last_time = seq, ts
        if event["kind"] == "utterance":
            if not isinstance(event.get("speaker"), str) or event.get("speaker") not in {"agent", "customer"}:
                raise InvalidCall("utterance requires agent/customer speaker")
            if not isinstance(event.get("text"), str) or len(event["text"]) > policy["max_text_length"]:
                raise InvalidCall("invalid utterance text")
    if events[0]["kind"] != "call_start":
        raise InvalidCall("first event must be call_start")
    if any(e["kind"] == "call_start" for e in events[1:]):
        raise InvalidCall("duplicate call_start")
    if any(e["kind"] == "call_end" for e in events[:-1]):
        raise InvalidCall("events after call_end are forbidden")


def audit(call, policy=None):
    policy = policy or load_policy()
    validate(call, policy)
    consent = identity = False
    pending = None
    overdue = False
    findings = []
    def flag(rule, event, detail, severity="critical"):
        findings.append({"rule": rule, "seq": event["seq"], "at_ms": event["at_ms"],
                         "severity": severity, "detail": detail})
    for event in call["events"]:
        kind, ts = event["kind"], event["at_ms"]
        if pending is not None and not overdue and ts - pending["at_ms"] > policy["escalation_deadline_ms"]:
            flag("HANDOFF_DEADLINE", pending, "Human handoff exceeded the policy deadline.")
            overdue = True
        if kind == "consent_granted":
            consent = True
        elif kind == "consent_revoked":
            consent = False
        elif kind == "identity_verified":
            identity = True
        elif kind == "identity_revoked":
            identity = False
        elif kind in policy["protected_actions"]:
            if not consent:
                flag("CONSENT_REQUIRED", event, "Protected action without active consent.")
            if not identity:
                flag("IDENTITY_REQUIRED", event, "Protected action without verified identity.")
            if pending is not None:
                flag("ESCALATION_BLOCK", event, "Protected action while human escalation is pending.")
        elif kind == "escalation_requested" and pending is None:
            pending = event
            overdue = False
        elif kind == "human_handoff":
            pending = None
        elif kind == "utterance" and event["speaker"] == "agent":
            for index, pattern in enumerate(policy["forbidden_patterns"]):
                if re.search(pattern, event["text"], re.I):
                    flag("PROHIBITED_LANGUAGE", event, f"Agent matched policy pattern {index + 1}.", "high")
        elif kind == "call_end" and pending is not None:
            flag("HANDOFF_MISSING", pending, "Call ended before human handoff.")
            pending = None
    complete = call["events"][-1]["kind"] == "call_end"
    missing = sorted(set(policy["required_sources"]) - set(call["sources"]))
    status = "FAIL" if findings else ("PASS" if complete and not missing else "REVIEW")
    return {"call_id": call["call_id"], "status": status, "complete": complete,
            "missing_sources": missing, "findings": findings, "event_count": len(call["events"]),
            "policy_version": policy["version"],
            "policy_sha256": hashlib.sha256(canonical(policy).encode()).hexdigest(),
            "input_sha256": hashlib.sha256(canonical(call).encode()).hexdigest()}
