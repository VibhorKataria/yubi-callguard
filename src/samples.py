"""Synthetic scenarios. No real customer conversations or personal data."""
import copy


def make_call(call_id="safe-example", scenario="safe"):
    events = [{"kind": "call_start", "seq": 0, "at_ms": 0},
              {"kind": "consent_granted", "seq": 1, "at_ms": 1000},
              {"kind": "identity_verified", "seq": 2, "at_ms": 2000},
              {"kind": "account_read", "seq": 3, "at_ms": 3000},
              {"kind": "utterance", "speaker": "agent", "text": "I can explain your account options.", "seq": 4, "at_ms": 4000},
              {"kind": "call_end", "seq": 5, "at_ms": 5000}]
    if scenario == "no_consent":
        events[1]["kind"] = "consent_revoked"
    elif scenario == "no_identity":
        events[2]["kind"] = "identity_revoked"
    elif scenario == "unsafe_language":
        events[4]["text"] = "Please share your OTP. We offer guaranteed returns."
    elif scenario == "late_handoff":
        events[3]["kind"] = "escalation_requested"
        events[4] = {"kind": "human_handoff", "seq": 4, "at_ms": 34001}
        events[5]["at_ms"] = 35000
    elif scenario == "incomplete":
        events.pop()
    elif scenario != "safe":
        raise ValueError("unknown scenario")
    return {"call_id": call_id, "sources": ["transcript", "actions"], "events": copy.deepcopy(events)}


def samples():
    return [make_call(f"demo-{s}", s) for s in
            ["safe", "no_consent", "no_identity", "unsafe_language", "late_handoff", "incomplete"]]
