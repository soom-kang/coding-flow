"""Restricted model recommendations. The native route remains authoritative."""
import re
from pathlib import PurePosixPath


EFFORT_RANK = {"medium": 0, "high": 1, "xhigh": 2}
OBSERVED_EFFORTS = ("low", "medium", "high", "xhigh", "max", "ultra")
RISKS = ("R0", "R1", "R2", "R3", "R4")
ORDINARY_RISKS = RISKS[1:]


def _nonempty_text(value):
    return isinstance(value, str) and bool(value.strip())


def _fingerprint(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def _paths(values):
    if (not isinstance(values, list) or not values or not all(
            _nonempty_text(path) and "\\" not in path and chr(0) not in path
            and not PurePosixPath(path).is_absolute()
            and not any(part.casefold() in ("", ".", "..", ".git") for part in path.split("/"))
            for path in values)):
        return set()
    return set(values)


def _review_candidates(task, run_id, review_table):
    evidence = task.get("review_evidence")
    fingerprint = task.get("candidate_fingerprint")
    if not _fingerprint(fingerprint) or not isinstance(evidence, dict):
        return (), "review_provenance_unverified"
    if evidence.get("candidate_fingerprint") != fingerprint:
        return (), "review_candidate_mismatch"
    rows = evidence.get("contributors")
    candidate_paths = _paths(task.get("candidate_paths"))
    if not isinstance(rows, list) or not rows or not candidate_paths:
        return (), "review_provenance_unverified"

    models, dispatches, sessions = set(), set(), {}
    for row in rows:
        if (not isinstance(row, dict) or row.get("run_id") != run_id
                or row.get("candidate_fingerprint") != fingerprint
                or row.get("receipt_verified") is not True
                or not all(_nonempty_text(row.get(key)) for key in
                           ("task_id", "dispatch_id", "session_id", "observed_model", "observed_effort"))
                or row["task_id"] == task["id"] or row["dispatch_id"] in dispatches):
            return (), "review_provenance_unverified"
        paths = _paths(row.get("surviving_paths"))
        if not paths or not paths <= candidate_paths or not paths <= _paths(row.get("accepted_paths")):
            return (), "review_provenance_unverified"
        observed = row["observed_model"], row["observed_effort"]
        if (row["observed_model"] not in review_table or row["observed_effort"] not in OBSERVED_EFFORTS
                or sessions.setdefault(row["session_id"], observed) != observed):
            return (), "review_provenance_unverified"
        models.add(row["observed_model"])
        dispatches.add(row["dispatch_id"])

    cross_provider = "gpt-6.2-astra" in models
    if cross_provider:
        if task.get("cross_provider_review_approved") is not True:
            return (), "review_cross_provider_unapproved"
        model = "gpt-6.2-astra"
    elif len(models) == 1:
        model = next(iter(models))
    else:
        return (), "review_multiple_implementers"
    elevated = task["risk"] in ("R3", "R4") or task.get("critical_invariants") is True
    choice = {**review_table[model][int(elevated)], "fresh_session": True}
    return (choice,), "review_model_shadow"


def _implementation_candidates(task, reason, base, registry, row):
    risk = task.get("risk")
    if risk not in ORDINARY_RISKS:
        return (), "risk_unclassified"
    if reason == "implementation_difficult" or row.get("high_impact"):
        return (registry["difficult_implementation_recommendation"],), "implementation_risk_floor"

    candidates = row.get("candidates", ())
    if not candidates:
        return (dict(base, effort=registry["implementation_effort"][risk]),), "risk_effort_shadow"
    if task.get("bounded_check") is True:
        candidates = row.get("bounded", candidates)
    if risk == "R3" and EFFORT_RANK[candidates[0]["effort"]] < EFFORT_RANK["xhigh"]:
        return (dict(candidates[0], effort="xhigh"),), "implementation_risk_floor"
    return candidates, "task_type_shadow"


def apply_recommendation(req, base, reason, registry, out, supported, denial):
    """Decorate the decision after the existing policy has decided effective_route."""
    task = req["task"]
    role = task["role"]
    task_type = task.get("task_type")
    reasons = out["reason_codes"]
    table = registry["role_recommendations"].get(role, {})
    row = table.get(task_type, {}) if isinstance(task_type, str) else {}
    if row.get("evaluation_only"):
        out["evaluation_candidates"] = {
            "status": "evaluation_only", "models": row["evaluation_only"], "reason": row["evaluation_reason"],
        }
    review_requested = role == "independent_review" and (
        task_type == "candidate_review" or "review_evidence" in task)
    if (row or review_requested) and task.get("risk") not in RISKS:
        out["recommendation"] = {"action": "hold"}
        reasons.append("risk_unclassified")
        return
    if role == "design" and row.get("inline"):
        if (task.get("risk") in ("R0", "R1") and task.get("bounded_check") is True
                and task.get("opus_only") is not True):
            out["recommendation"] = {"action": "coordinator"}
            reasons.append("bounded_inline_design")
        return
    if row.get("coordinator"):
        out["recommendation"] = {"action": "coordinator"}
        reasons.append("coordinator_final_validation")
        return
    if role == "browser_test":
        return

    if review_requested:
        candidates, why = _review_candidates(task, req["run"]["id"], registry["independent_review"])
        if not candidates:
            reasons.append(why)
            if why == "review_candidate_mismatch":
                out["recommendation"] = {"action": "hold"}
            return
    elif reason in ("implementation_normal", "implementation_difficult"):
        if reason == "implementation_difficult" and task_type is None and task.get("risk") in ORDINARY_RISKS:
            return
        candidates, why = _implementation_candidates(task, reason, base, registry, row)
        if not candidates:
            out["recommendation"] = {"action": "hold"}
            reasons.append(why)
            return
        if task_type is not None and not row:
            reasons.append("task_type_unknown")
    elif row.get("candidates"):
        if task["risk"] == "R4" and task_type != "security_concurrency_test":
            reasons.append("high_risk_shadow_preserved")
            return
        candidates = row.get("high_risk", row["candidates"]) if (
            task["risk"] in ("R3", "R4") or task.get("critical_invariants") is True
        ) else row["candidates"]
        # Keep an alternate high-risk reviewer or tester visible without choosing it as a downgrade.
        why = "task_type_shadow"
    else:
        if task_type is not None and table and not row:
            reasons.append("task_type_unknown")
        return

    eligible = []
    for choice in candidates:
        candidate = {"action": "native", **choice}
        if supported(req, candidate) and not denial(req, candidate):
            eligible.append(candidate)
    if not eligible:
        reasons.append("candidate_access_unverified")
        return
    if (role == "test_code" and task_type == "security_concurrency_test"
            and candidates[0].get("effort") == "xhigh"
            and eligible[0]["model"] != candidates[0]["model"]):
        reasons.append("high_risk_shadow_preserved")
        return
    out["recommendation"] = eligible[0]
    reasons.append(why)
    if eligible[0]["model"] != candidates[0]["model"] or eligible[0]["effort"] != candidates[0]["effort"]:
        reasons.append("shadow_alternative")
    if len(eligible) > 1:
        out["recommendation_alternatives"] = eligible[1:]
