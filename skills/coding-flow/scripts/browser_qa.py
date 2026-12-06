"""Check Browser QA routing and evidence without starting or changing Orca Tasks."""
import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
import time

PRIMARY = "claude-sonnet-5-5"
FALLBACK = "gpt-6.1-sol"
SONNET_EFFORTS = ("medium", "high", "xhigh")
DENIALS = ("usage_limit_reached", "spend_limit_reached", "model_unavailable")
SCOPE = ("run_id", "task_id", "host", "account")
BINDINGS = ("run_id", "task_id", "dispatch_id", "candidate_fingerprint",
            "tested_url", "browser_session_id", "provider", "model", "effort", "speed")


def text(value):
    return isinstance(value, str) and bool(value.strip())


def timestamp(value):
    return type(value) is int or (type(value) is float and math.isfinite(value))


def verified_denial(denial, scope, dispatch, now):
    if not isinstance(denial, dict) or not all(denial.get(key) == scope[key] for key in SCOPE):
        return False
    if ("dispatch_id" not in denial or denial["dispatch_id"] != dispatch
            or denial.get("model") != PRIMARY or denial.get("code") not in DENIALS
            or not text(denial.get("source"))):
        return False
    seen = denial.get("observed_at")
    if not timestamp(seen) or seen > now:
        return False
    reset = denial.get("resets_at")
    return now - seen < 300 if reset is None else timestamp(reset) and reset > now


def wait(reason):
    return {"action": "hold", "reason": reason}


def launch(request, *, fallback=False, predecessor=None, retry_of=None):
    model = FALLBACK if fallback else PRIMARY
    fast = request.get("fast")
    eligible = (
        isinstance(fast, dict)
        and fast.get("requested_in_task") is True
        and fast.get("model") == model
        and fast.get("supported") is True
        and fast.get("subscription_included") is True
    )
    return {
        "action": "fallback" if fallback else "primary",
        "agent": "codex" if fallback else "claude",
        "model": model,
        "effort": "high" if fallback else request.get("effort", "high"),
        "speed": "fast" if eligible else "standard",
        "predecessor": predecessor,
        "retry_of": retry_of,
        "reserve_retry": predecessor is not None,
    }


def route(request, now):
    impact = request.get("browser_behavior_changes")
    if impact is False and text(request.get("no_impact_reason")):
        return {"action": "not_applicable", "reason": request["no_impact_reason"]}
    if impact is not True:
        return wait("browser_impact_unverified")
    scope = request.get("scope")
    if not isinstance(scope, dict) or not all(text(scope.get(key)) for key in SCOPE):
        return wait("missing_scope")
    if request.get("primary_authorized") is not True or request.get("policy_blocked") is not False:
        return wait("authorization_or_policy")
    if request.get("effort", "high") not in SONNET_EFFORTS:
        return wait("unsupported_effort")
    if request.get("native_history_verified") is not True or request.get("start_unresolved") is not False:
        return wait("reconcile_native_history")
    if "latest" not in request:
        return wait("reconcile_native_history")

    latest = request["latest"]
    if latest is None:
        if not verified_denial(request.get("denial"), scope, None, now):
            return launch(request)
        if request.get("fallback_authorized") is not True:
            return wait("fallback_unauthorized")
        return launch(request, fallback=True)

    if not isinstance(latest, dict) or not text(latest.get("dispatch_id")):
        return wait("reconcile_native_history")
    predecessor = latest["dispatch_id"]
    if latest.get("role") != "primary" or request.get("retry_available") is not True:
        return wait("fallback_or_retry_exhausted")
    status = latest.get("task_status")
    if (status not in ("ready", "failed", "blocked") or latest.get("settled") is not True
            or latest.get("exited") is not True):
        return wait("await_settlement_and_exit")
    if not verified_denial(request.get("denial"), scope, predecessor, now):
        return wait("no_verified_denial")
    if request.get("fallback_authorized") is not True:
        return wait("fallback_unauthorized")
    return launch(request, fallback=True, predecessor=predecessor,
                  retry_of=predecessor if status != "ready" else None)


def artifact_exists(root, raw):
    if not text(raw):
        return False
    path = Path(raw)
    if path.is_absolute() or ".." in path.parts:
        return False
    candidate = (root / path).resolve()
    return candidate.is_relative_to(root) and candidate.is_file() and candidate.stat().st_size > 0


def verdict(status, reason):
    return {"verdict": status, "reason": reason}


def verify(job, root):
    expected, observed, report = (job.get(part) for part in ("expected", "observed", "report"))
    if not all(isinstance(part, dict) for part in (expected, observed, report)):
        return verdict("UNVERIFIED", "missing_receipt_or_report")
    for key in BINDINGS:
        if not text(expected.get(key)) or expected[key] != observed.get(key):
            return verdict("UNVERIFIED", "unverified_" + key)
    assignment = (expected["provider"], expected["model"])
    allowed_efforts = {("claude", PRIMARY): SONNET_EFFORTS, ("codex", FALLBACK): ("high",)}
    if (expected["speed"] not in ("standard", "fast")
            or expected["effort"] not in allowed_efforts.get(assignment, ())):
        return verdict("UNVERIFIED", "unsupported_qa_assignment")
    if any(expected[key] != report.get(key) for key in BINDINGS):
        return verdict("UNVERIFIED", "mismatched_report")
    for key in ("provider_session_id", "browser_session_id"):
        prior = expected.get("prior_" + key + "s")
        if not isinstance(prior, list) or not text(observed.get(key)) or observed[key] in prior:
            return verdict("UNVERIFIED", "session_independence")
    status = report.get("verdict")
    if status in ("BLOCKED", "UNVERIFIED"):
        return verdict(status, "reported_" + status.lower())
    log_name = observed.get("browser_log")
    if (observed.get("browser_tool") != "playwright-cli"
            or not text(observed.get("browser_tool_version"))
            or not artifact_exists(root, log_name)):
        return verdict("UNVERIFIED", "missing_browser_evidence")
    log_digest = sha256((root / log_name).read_bytes()).hexdigest()
    if log_digest != observed.get("browser_log_sha256"):
        return verdict("UNVERIFIED", "mismatched_browser_log")
    required = expected.get("required_checks")
    visual = expected.get("visual_checks", [])
    checks = report.get("checks")
    if (not isinstance(required, list) or not required or not all(text(item) for item in required)
            or not isinstance(checks, list) or not all(isinstance(check, dict) for check in checks)
            or not isinstance(visual, list) or not all(item in required for item in visual)):
        return verdict("UNVERIFIED", "missing_checks")
    ids = [check.get("id") for check in checks]
    if len(required) != len(set(required)) or not all(text(item) for item in ids) or sorted(ids) != sorted(required):
        return verdict("UNVERIFIED", "incomplete_or_duplicate_checks")
    for check in checks:
        evidence = check.get("evidence")
        if (check.get("verdict") not in ("PASS", "FAIL") or not text(check.get("expected"))
                or not text(check.get("observed")) or not isinstance(evidence, list) or not evidence
                or not all(artifact_exists(root, name) for name in evidence)):
            return verdict("UNVERIFIED", "missing_check_evidence")
        if check["id"] in visual and not any(Path(name).suffix.lower() in (".png", ".jpeg", ".jpg", ".webp")
                                              for name in evidence):
            return verdict("UNVERIFIED", "missing_visual_evidence")
    actual = "FAIL" if any(check["verdict"] == "FAIL" for check in checks) else "PASS"
    if actual != status:
        return verdict("UNVERIFIED", "contradictory_verdict")
    return verdict(actual, "evidence_matched")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("route").add_argument("input", type=Path)
    verify_parser = commands.add_parser("verify")
    verify_parser.add_argument("input", type=Path)
    verify_parser.add_argument("evidence_dir", type=Path)
    args = parser.parse_args()
    try:
        payload = json.loads(args.input.read_bytes())
        if not isinstance(payload, dict):
            raise ValueError("expected an object")
        if args.command == "route":
            result = route(payload, time.time())
        else:
            result = verify(payload, args.evidence_dir.resolve(strict=True))
    except (OSError, ValueError, RuntimeError):
        result = wait("invalid_input") if args.command == "route" else verdict("UNVERIFIED", "invalid_input")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
