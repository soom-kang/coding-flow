"""Filter one event or summarize chronological JSONL for one comparison arm."""
import argparse
import json
import math
import re
import sys
from collections import Counter

IDS = ["request_id", "run_id", "event_id", "logical_task_id", "native_task_id", "dispatch_id", "session_id", "turn_id"]
NUMBERS = ["input_uncached_tokens", "cache_read_tokens", "cache_write_tokens", "output_tokens", "reasoning_tokens", "total_tokens", "wall_ms", "queue_ms", "tool_ms", "check_ms", "user_wait_ms", "quota_value"]
SPECS = ("requested", "launched", "observed")
DETAILS = ("response_count", "input_uncached_tokens", "cache_read_tokens", "cache_write_tokens",
           "output_tokens", "reasoning_tokens", "pre_build_tokens")
NUMBERS += ["response_count", "first_input_tokens", "pre_build_tokens"]
OPTIONS = {
    "result": "unknown accepted fail blocked hold",
    "role": "conductor design build integrate review second_review explore capture documentation mixed",
    "usage_source": "unknown turn cumulative",
    "execution": "inline delegated",
    "kind": "turn baseline wake fix end defect violation",
    "severity": "low medium high critical",
    "provider": "codex claude antigravity",
    "quota_unit": "percent requests tokens",
}


def validate(row):
    if not isinstance(row, dict) or set(row).difference(IDS, NUMBERS, SPECS, OPTIONS):
        raise ValueError
    for key in IDS:
        value = row.get(key)
        if value is None and key not in IDS[:3]:
            continue
        if not isinstance(value, str) or not re.fullmatch(r"[a-zA-Z0-9_.:-]{1,96}", value):
            raise ValueError
    for key in NUMBERS:
        value = row.get(key)
        if value is not None and (type(value) is not int or value < 0):
            raise ValueError
    for key, options in OPTIONS.items():
        if row.get(key) is not None and row[key] not in options.split():
            raise ValueError
    for key in SPECS:
        spec = row.get(key)
        if spec is not None and (not isinstance(spec, dict) or set(spec) != {"model", "effort"}
                                 or spec["model"] not in ("gpt-6.3-astra", "gpt-6.2-sol", "gpt-6.1-terra",
                                                         "claude-opus-5-5", "claude-sonnet-5-5",
                                                         "gemini-4-neon", "gemini-4-hydrogen")
                                 or spec["effort"] not in ("medium", "high", "xhigh")):
            raise ValueError
    for key in ("response_count", "first_input_tokens", "pre_build_tokens"):
        value = row.get(key)
        if value is None:
            continue
        if (row.get("kind", "turn") != "turn" or row.get("usage_source") != "turn"
                or row.get("total_tokens") is None
                or (key == "response_count" and not value)
                or (key != "response_count" and value > row["total_tokens"])):
            raise ValueError
    if row.get("response_count") is not None:
        parts = [row.get(k) for k in ("input_uncached_tokens", "cache_read_tokens", "cache_write_tokens", "output_tokens")]
        if sum(v for v in parts if v is not None) > row["total_tokens"]:
            raise ValueError
        if None not in parts and sum(parts) != row["total_tokens"]:
            raise ValueError
        if row.get("output_tokens") is not None and (row.get("reasoning_tokens") or 0) > row["output_tokens"]:
            raise ValueError
    return row


def summary(rows):
    events: dict[tuple, dict] = {}
    turns: dict[tuple, dict] = {}
    counters: dict[str, int] = {}
    final: dict[str, dict] = {}
    sessions, reworked, measured = set(), set(), set()
    kinds: Counter[str] = Counter()
    defects: Counter[str] = Counter()
    roles: Counter[str] = Counter()
    details = dict.fromkeys(DETAILS, 0)
    first_inputs = {}
    missing = resets = 0
    for row in rows:
        q = row["request_id"]
        key = row["run_id"], row["event_id"]
        if key in events:
            if events[key] != row:
                raise ValueError
            continue
        events[key] = row
        session, turn = row.get("session_id"), row.get("turn_id")
        kind = row.get("kind", "turn")
        if session:
            sessions.add(session)
        if kind in ("turn", "baseline") and session and turn:
            if (session, turn) in turns:
                if turns[session, turn] != dict(row, event_id=None):
                    raise ValueError
                continue
            turns[session, turn] = dict(row, event_id=None)
        kinds[kind] += 1
        final.setdefault(q, {})
        if row.get("result") in ("accepted", "fail", "hold", "blocked"):
            final[q] = row
        if kind == "fix" or row.get("result") == "fail":
            reworked.add(q)
        if kind == "defect":
            defects[row.get("severity") or "unknown"] += 1
        if kind not in ("turn", "baseline"):
            continue
        total = row.get("total_tokens")
        source = row.get("usage_source")
        if source == "cumulative" and session and total is not None:
            previous = counters.get(session)
            counters[session] = total
            if kind == "baseline":
                continue
            if previous is None or total < previous:
                resets += int(previous is not None)
                total = None
            else:
                total -= previous
        elif source != "turn":
            total = None
        if total is None or not session or not turn:
            missing += 1
        else:
            measured.add(q)
            roles[row.get("role") or "mixed"] += total
            first_inputs.setdefault(session, row.get("first_input_tokens"))
            for field in DETAILS:
                if source != "turn" or row.get(field) is None:
                    details[field] = None
                elif details[field] is not None:
                    details[field] += row[field]

    accepted = {q for q, r in final.items() if r.get("result") == "accepted"}
    times = sorted(r["wall_ms"] for r in final.values() if r.get("wall_ms") is not None)
    n, a = len(final), len(accepted)
    known = sum(roles.values())
    complete = not missing and all(final.values()) and measured == set(final)
    if missing or not measured:
        details = dict.fromkeys(DETAILS)
    details["first_input_tokens"] = (sum(first_inputs.values()) if first_inputs and not missing
                                     and None not in first_inputs.values() else None)
    return {**details, "requests": n, "accepted": a, "acceptance_rate": a/n if n else None,
                "first_pass_rate": len(accepted - reworked)/n if n else None,
                "rework_rate": len(reworked)/n if n else None, "defects": defects,
                "violations": kinds["violation"], "sessions": len(sessions), "wakes": kinds["wake"],
                "turns": kinds["turn"], "missing_usage": missing, "resets": resets,
                "known_tokens": known, "tokens_by_role": roles,
                "conductor_share": roles["conductor"]/known if complete and known and "mixed" not in roles else None,
                "tokens_per_accepted": known/a if complete and a else None,
                "ms_per_accepted": sum(times)/a if a and len(times) == n else None,
                "p90_ms": times[math.ceil(n*.9)-1] if n and len(times) == n else None,
                "median_ms": (times[(n-1)//2]+times[n//2])/2 if n and len(times) == n else None}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("event", "summary"))
    args = parser.parse_args()
    try:
        if args.command == "event":
            print(json.dumps(validate(json.load(sys.stdin))))
        else:
            print(json.dumps(summary(validate(json.loads(line)) for line in sys.stdin)))
    except (ValueError, TypeError, KeyError):
        sys.exit(2)
