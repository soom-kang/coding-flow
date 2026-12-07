"""Select a first-assignment route. Never issue an Orca or model request."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

import browser_qa
import opus_route
from local_draft import LOG_SUMMARY_MODEL, LOG_SUMMARY_ROLE, resource_expiry, resource_reason
from quota_observation import summarize
from shadow_recommendation import apply_recommendation

ROOT = Path(__file__).resolve().parents[1]
MAX_INPUT = 256 * 1024
NATIVE_CHECKS = ["coordinator_binding", "native_history_and_writer", "approved_subscription",
                 "accepted_prerequisites_and_worktree", "speed_and_provider_receipt"]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def unique_object(items):
    obj = dict(items)
    if len(obj) != len(items):
        raise ValueError("ambiguous JSON object")
    return obj


def installed():
    """Pin the code and instructions that interpret the Run."""
    paths = [ROOT / "SKILL.md", ROOT / "workflow.yaml", *sorted((ROOT / "scripts").glob("*.py")),
             *sorted((ROOT / "references").glob("*.md")),
             *sorted((ROOT / "references/v4").rglob("*.md")), ROOT / "references/v4/workflow.yaml"]
    blobs = {str(p.relative_to(ROOT.parent)): p.read_bytes() for p in paths}
    policy = json.loads(blobs["coding-flow/workflow.yaml"])
    registry = (ROOT / policy["adaptive_router"]["registry"]).read_bytes()
    pins = {"policy_digest": digest(canonical({k: digest(v) for k, v in blobs.items()})),
            "registry_digest": digest(registry)}
    return policy, json.loads(registry), pins


def native(role, effort=None):
    return {"action": "native", "agent": role["agent"], "model": role["model"],
            "effort": effort or role["effort"]}


def known_text(value):
    return isinstance(value, str) and bool(value.strip())


def scope_ok(req, policy):
    run, current = req.get("run"), req.get("current")
    if not isinstance(run, dict) or not isinstance(current, dict):
        return False
    keys = ("id", "owner", "workspace")
    return (all(known_text(run.get(k)) and run[k] == current.get(k) for k in keys)
            and all(current.get(k) == v for k, v in policy["coordinator"].items()))


def supported(req, choice):
    agent = choice["agent"]
    account = req["accounts"].get(agent)
    if not known_text(account):
        return False
    required = {"agent": agent, "host": req["host"], "account": account, "model": choice["model"],
                "effort": choice["effort"], "subscription_included": True, "destination_approved": True}
    for capability in req["capabilities"]:
        if not isinstance(capability, dict):
            continue
        if (capability.get("subscription_included") is True
                and capability.get("destination_approved") is True
                and required.items() <= capability.items()):
            return True
    return False


def scoped_native_denial(req, choice):
    """Other fixed roles have no automatic provider substitution."""
    denial = req.get("denial")
    if not isinstance(denial, dict):
        return False
    binding = {"run_id": req["run"]["id"], "task_id": req["task"]["id"],
               "host": req["host"], "account": req["accounts"].get(choice["agent"]),
               "model": choice["model"], "dispatch_id": None}
    if (not binding.items() <= denial.items() or denial.get("code") not in
            ("usage_limit_reached", "spend_limit_reached", "model_unavailable")
            or not known_text(denial.get("source"))):
        return False
    seen, reset, now = denial.get("observed_at"), denial.get("resets_at"), req["now"]
    if type(seen) is not int or not 0 <= seen <= now:
        return False
    return now < seen + 300 if reset is None else type(reset) is int and now < reset


def denial_expiry(denial):
    reset = denial.get("resets_at")
    return denial["observed_at"] + 300 if reset is None else reset


def role_route(req, policy):
    """Select the first-assignment baseline. Delegate every prior attempt to native recovery."""
    task = req["task"]
    role = task["role"]
    rules = policy["roles"]
    if role == "implementation":
        kind = task.get("change_class")
        if kind not in ("normal", "difficult"):
            return {"action": "hold"}, "change_class_unknown"
        if task.get("risk") == "R4" and kind == "normal":
            return {"action": "hold"}, "risk_class_conflict"
        return native(rules[role][kind]), "implementation_" + kind
    if role in ("independent_review", "documentation", "test_code"):
        return native(rules[role]), "fixed_role"
    if role == "design":
        rule = rules[role]
        effort = task.get("effort", rule["default_effort"])
        if effort not in (rule["default_effort"], rule["elevated_effort"]):
            return {"action": "hold"}, "design_effort_unknown"
        account = req["accounts"].get("claude")
        decision = opus_route.route("design", req["run"]["id"], req["host"], account,
                                    req.get("denial"), req["now"])
        if decision == "fallback":
            if task.get("fallback_authorized") is not True or task.get("opus_only") is not False:
                return {"action": "hold"}, "design_fallback_unapproved"
            return native(rule["fallback"], effort), "scoped_design_denial"
        return native(rule, effort), "design_primary"
    if role == "browser_test":
        # Bind inputs here; the role-specific helper owns denial, candidate and recovery semantics.
        browser = {"scope": {"run_id": req["run"]["id"], "task_id": task["id"], "host": req["host"],
                             "account": req["accounts"].get("claude")},
                   "native_history_verified": True, "start_unresolved": False, "latest": None,
                   "policy_blocked": False, "primary_authorized": task.get("primary_authorized"),
                   "browser_behavior_changes": task.get("browser_behavior_changes"),
                   "no_impact_reason": task.get("no_impact_reason"),
                   "effort": task.get("effort", rules[role]["effort"]),
                   "fallback_authorized": task.get("fallback_authorized"), "denial": req.get("denial")}
        decision = browser_qa.route(browser, req["now"])
        if decision["action"] in ("primary", "fallback"):
            return native(decision), "browser_" + decision["action"]
        # The caller's N/A explanation stays in the native record.
        return {"action": decision["action"]}, "browser_" + decision["action"]
    if role == "ui_ux":
        if task.get("effort") not in ("medium", "high", "xhigh"):
            return {"action": "policy4_procedure"}, "ui_effort_by_coordinator"
        return native(rules[role], task["effort"]), "fixed_role"
    return {"action": "policy4_procedure"}, "coordinator_or_unmapped_role"


def apply_balanced(req, base, settings, registry, out):
    """Select a typed candidate for a first assignment after native preflight."""
    task = req["task"]
    role, task_type = task["role"], task.get("task_type")
    if role not in settings["balanced_roles"] or not isinstance(task_type, str):
        return
    row = registry["role_recommendations"].get(role, {}).get(task_type, {})
    if not row.get("candidates"):
        return
    reasons = out["reason_codes"]
    security_test = (role, task_type) == ("test_code", "security_concurrency_test")
    elevated = task.get("risk") in ("R3", "R4") or task.get("critical_invariants") is True
    if elevated and role != "implementation" and not security_test:
        reasons.append("balanced_preserves_high_risk_baseline")
        return
    if "implementation_risk_floor" in reasons or "task_type_shadow" in reasons:
        for candidate in (out["recommendation"], *out.get("recommendation_alternatives", ())):
            if security_test and candidate["model"] != "gpt-6.2-astra":
                continue
            if elevated and candidate["effort"] != "xhigh":
                continue
            if candidate["agent"] != base["agent"] and task.get("cross_provider_assignment_approved") is not True:
                reasons.append("balanced_cross_provider_unapproved")
                continue
            out["effective_route"] = candidate
            if candidate != base:
                reasons.append("balanced_assignment")
            return
    if row.get("high_impact") and base["model"] != registry["difficult_implementation_recommendation"]["model"]:
        out["effective_route"] = {"action": "hold"}
        reasons.append("balanced_required_implementation_unavailable")


def route(req, policy, registry, pins):
    now = req["now"]
    out = {"decision_id": digest(canonical([pins, req])), "mode": "shadow",
           "effective_route": {"action": "hold"}, "recommendation": {"action": "hold"},
           "reason_codes": [], "quota": {"state": "unknown", "windows": [], "valid_until": None},
           "valid_until": now + 120, "required_checks": list(NATIVE_CHECKS), "mutates_state": False}
    reasons = out["reason_codes"]

    def stop(reason, action="hold"):
        out["effective_route"] = {"action": action}
        reasons.append(reason)
        return out

    if req.get("schema_version") != 1 or type(req.get("schema_version")) is not int:
        return stop("unsupported_input_schema", "consult_policy4")
    settings = policy["adaptive_router"]
    mode = req.get("mode")
    if (type(req.get("policy_version")) is not int or req["policy_version"] != policy["version"]
            or mode not in ("shadow", settings["mode"])
            or req.get("pins") != pins):
        return stop("checkpoint_policy_binding")
    if not scope_ok(req, policy):
        return stop("coordinator_binding_unverified")
    if any(req[key].get("mode", "shadow") != mode or req[key].get("variant", "personal") != "personal"
           for key in ("run", "current")):
        return stop("checkpoint_policy_binding")
    out["mode"] = mode
    task = req.get("task")
    if (not isinstance(task, dict) or not known_text(task.get("id"))
            or not known_text(task.get("role")) or not known_text(req.get("host"))):
        return stop("comparison_input_incomplete", "consult_policy4")
    if req.get("policy_blocked") is not False:
        return stop("policy_blocked_or_unknown")
    history = req.get("history")
    if (not isinstance(history, dict) or history.get("verified") is not True
            or history.get("start_unresolved") is not False or history.get("active_writer") is not False
            or "latest_dispatch" not in history):
        return stop("reconcile_native_history")
    if history["latest_dispatch"] is not None:
        return stop("same_task_native_recovery", "native_recovery")
    if not isinstance(req.get("accounts"), dict) or not isinstance(req.get("capabilities"), list):
        return stop("capability_evidence_missing", "consult_policy4")
    base, reason = role_route(req, policy)
    reasons.append(reason)
    if reason in ("scoped_design_denial", "design_fallback_unapproved", "browser_fallback"):
        out["valid_until"] = min(out["valid_until"], denial_expiry(req["denial"]))
    if base["action"] != "native":
        out.update(effective_route=base, recommendation=base)
        if reason == "ui_effort_by_coordinator":
            apply_recommendation(req, base, reason, registry, out, supported, scoped_native_denial)
        return out
    if not supported(req, base):
        return stop("baseline_access_unverified")
    if scoped_native_denial(req, base):
        out["valid_until"] = min(out["valid_until"], denial_expiry(req["denial"]))
        return stop("scoped_native_denial")
    out.update(effective_route=base, recommendation=base)
    apply_recommendation(req, base, reason, registry, out, supported, scoped_native_denial)
    if mode == "balanced":
        out["baseline_route"] = base.copy()
        apply_balanced(req, base, settings, registry, out)
    effective = out["effective_route"]
    if effective["action"] != "native":
        return out
    provider = effective["agent"]
    quota = summarize(req.get("quota"), provider=provider, account=req["accounts"][provider],
                      host=req["host"], model=effective["model"], now=now)
    out["quota"] = quota
    if quota["valid_until"] is not None:
        out["valid_until"] = min(out["valid_until"], quota["valid_until"])
    draft = task.get("draft_role")
    if draft != LOG_SUMMARY_ROLE or task["role"] != "documentation":
        return out
    if task.get("draft_optional") is not True or task.get("risk") not in ("R0", "R1"):
        reasons.append("required_writer_only")
        return out
    # Keep the writer recommendation intact even when an optional draft would be deferred.
    state = quota["state"]
    out["draft_recommendation"] = {"action": "native_writer"}
    if state == "critical_estimate":
        out["draft_recommendation"] = {"action": "hold"}
        reasons.append("defer_optional_draft")
    elif state == "protect":
        if task.get("local_data_approved") is not True:
            reasons.append("local_destination_excluded")
        elif task.get("human_review_planned") is not True:
            reasons.append("human_review_unconfirmed")
        else:
            candidate = next((c for c in registry["local_models"] if c["tag"] == LOG_SUMMARY_MODEL), None)
            resource = resource_reason(req.get("resource"), req["host"], candidate, now)
            reasons.append(resource)
            if resource == "resource_ok":
                # resource_reason accepts only fresh snapshots. A recheck is mandatory at handoff.
                out["valid_until"] = min(out["valid_until"], resource_expiry(req["resource"]))
            if candidate is not None and candidate.get("quality_verified") is not True:
                reasons.append("local_quality_unverified")
            # The routing modes do not enable an execution adapter or managed endpoint.
            reasons.append("local_execution_disabled")
    elif state == "conserve":
        reasons.append("no_promoted_lower_effort_for_draft")
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    args = parser.add_mutually_exclusive_group(required=True)
    args.add_argument("--pins", action="store_true")
    args.add_argument("--input", type=Path)
    parser.add_argument("--variant", choices=("personal",), help=argparse.SUPPRESS)
    options = parser.parse_args()
    try:
        policy, registry, pins = installed()
        if options.pins:
            result = pins
        else:
            with options.input.open("rb") as stream:
                raw = stream.read(MAX_INPUT + 1)
            if len(raw) > MAX_INPUT:
                raise ValueError("oversized")
            req = json.loads(raw, object_pairs_hook=unique_object)
            if not isinstance(req, dict) or type(req.get("now")) is not int or req["now"] < 0:
                raise ValueError("time or envelope")
            result = route(req, policy, registry, pins)
    except (OSError, KeyError, TypeError, ValueError, RecursionError, OverflowError):
        print(json.dumps({"mode": "shadow", "effective_route": {"action": "consult_policy4"},
                          "recommendation": {"action": "hold"}, "reason_codes": ["comparison_unavailable"],
                          "mutates_state": False}))
        return 2
    print(json.dumps(result, sort_keys=True, allow_nan=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
