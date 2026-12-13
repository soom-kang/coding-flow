"""P4 checks. No agent launches, provider calls or raw transcript output."""
import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path


class Hold(ValueError):
    """Only fixed diagnostic codes are safe to print."""


def require(condition, reason):
    if not condition:
        raise Hold(reason)


def orca_cli():
    return os.environ.get("ORCA_CLI_COMMAND") or ("orca-dev" if os.environ.get("ORCA_DEV_REPO_ROOT")
                                                 else "orca-ide" if sys.platform == "linux" else "orca")


def workspace(root, *, sandbox=()):
    result = subprocess.run([*sandbox, orca_cli(), "agent", "list", "--worktree", "path:" + str(root.resolve(strict=True)),
                             "--environment", "local", "--json"], cwd=root, capture_output=True, timeout=15)
    data = json.loads(result.stdout)
    if result.returncode or data.get("ok") is not True:
        error = data.get("error") or {}
        if error.get("code") == "runtime_access_denied":
            return {"status": "HOLD", "reason": "runtime_access_denied",
                    "EPERM": (error.get("data") or {}).get("systemCode") == "EPERM"}
        return {"status": "HOLD", "reason": "workspace_unavailable"}
    return data["result"]


TIERS = ("standard", "priority")
ARMS = ("S-delegated", "S-inline", "M-inline", "M-delegated")


def approved_tier(root, *, initial=False):
    """One external approval and one launcher-owned pin per isolated comparison."""
    root = root.resolve(strict=True)
    folder = root.parent
    require(root.name in ARMS and root.is_dir(), "invalid_arm")
    approval = folder / "p4-approval.json"
    require(approval.is_file() and not approval.is_symlink(), "approval_missing")
    contract = json.loads(approval.read_text(encoding="utf-8"))
    require(set(contract) == {"evaluation", "approved", "service_tier"}
            and contract["evaluation"] == folder.name and contract["approved"] is True
            and contract["service_tier"] in TIERS, "approval_invalid")
    tier = contract["service_tier"]
    pin = folder / "p4-tier.lock"
    if pin.exists() or pin.is_symlink():
        require(not pin.is_symlink() and pin.read_text(encoding="utf-8") == tier, "approval_changed")
    else:
        require(initial and not any((folder / (arm + ".start")).exists() for arm in ARMS), "pin_missing")
    return tier


def sandbox_preflight(root):
    """Local CLI sandbox only. Do not infer worker permissions from an unrestricted host."""
    root = root.resolve(strict=True)
    storage = root.parent / "evidence"
    storage.mkdir(mode=0o700, exist_ok=True)
    script = root.parent / "skill" / "scripts" / "flow.py"
    source = Path(__file__).resolve().parents[1] / "skills/coding-flow/scripts/flow.py"
    expected = source.read_bytes().replace(b'dict(workflow["astra_build"], effort="high" if high else "medium")',
                                           b'dict(workflow["astra_build"], effort="high")')
    require(script.is_file() and script.resolve() == script and script.read_bytes() == expected, "stale_flow_copy")
    box = ("codex", "sandbox", "-c", 'sandbox_mode="workspace-write"', "--")
    target = "label.py" if root.name.startswith("S-") else "booking.py"
    probe = subprocess.run([*box, sys.executable, "-B", script, "preflight", "--source-file", target],
                           cwd=root, env=dict(os.environ, CODING_FLOW_EVIDENCE_ROOT=str(storage)),
                           capture_output=True, timeout=90)
    require(probe.returncode == 0 and json.loads(probe.stdout) == {"storage": "external", "snapshot": "verified"},
            "sandbox_storage_or_snapshot_failed")
    listing = workspace(root, sandbox=box)
    require(listing.get("reason") != "runtime_access_denied", "sandbox_orca_access_denied")
    require(listing.get("status") != "HOLD", "sandbox_orca_unavailable")
    require(listing.get("truncated") is False and listing.get("agents") == [], "ambiguous_workspace")
    return str(storage)


def preflight(root):
    """Check approval and isolation. Actual settings must still be observed after launch."""
    tier = approved_tier(root, initial=True)
    listing = workspace(root)
    if listing.get("status") == "HOLD":
        return listing
    require(listing.get("truncated") is False and listing.get("agents") == [], "ambiguous_workspace")
    return {"status": "PREFLIGHT", "approved_tier": tier, "evidence_root": sandbox_preflight(root)}


def pin_for_launch(root, expected):
    """Called by the approved external launcher only, after subscription checks."""
    root = root.resolve(strict=True)
    require(approved_tier(root, initial=True) == expected, "approval_changed")
    try:
        with (root.parent / "p4-tier.lock").open("x", encoding="utf-8") as stream:
            stream.write(expected)
    except FileExistsError:
        pass
    require(approved_tier(root) == expected, "approval_changed")


def observe(listing, orca_id, rows, root, start, thread, expected, coordinator=None):
    """An Astra builder may share the workspace only with its pinned coordinator."""
    require(expected in TIERS, "approval_invalid")
    agents = listing["agents"]
    require(orca_id and listing.get("truncated") is False and len(agents) == (1 if coordinator is None else 2),
            "ambiguous_workspace")
    if coordinator is not None:
        require(root.name.endswith("-delegated") and coordinator and coordinator != orca_id
                and any(a["orcaSessionId"] == coordinator and a["agent"] == "codex"
                        and a["state"] in ("working", "waiting") for a in agents), "coordinator_mismatch")
    require(any(a["orcaSessionId"] == orca_id and a["agent"] == "codex"
                and a["state"] == "working" for a in agents), "host_mismatch")
    turn, tier = identity(rows, root, start, thread)
    require(tier == expected, "tier_mismatch")
    for row in rows:
        if (row["type"] == "turn_context" or row["type"] == "event_msg"
                and row["payload"]["type"] in ("thread_settings_applied", "task_started", "task_complete")):
            raise Hold("session_changed")
        if row["type"] == "token_usage_record":
            p = row["payload"]
            require(p["thread_id"] == p["session_id"] == thread and p["turn_id"] == turn
                    and p["model"] == "gpt-6.3-astra", "response_mismatch")
            require(p.get("service_tier", tier) == tier, "tier_mismatch")
    return tier


def identity(rows, root, start, thread):
    """Check the provider side of a fresh coordinator binding against a trusted receipt."""
    meta = next(rows, None)
    require(meta and meta["type"] == "session_meta", "metadata_missing")
    m = meta["payload"]
    require(thread and thread == m["id"] == m["session_id"] and Path(m["cwd"]).resolve() == root
            and 0 <= datetime.fromisoformat(m["timestamp"].replace("Z", "+00:00")).timestamp() - start <= 60,
            "session_mismatch")
    context = settings = None
    for row in rows:
        p = row["payload"]
        if row["type"] == "token_usage_record" or row["type"] == "event_msg" and p["type"] == "task_complete":
            raise Hold("identity_missing")
        if row["type"] == "turn_context":
            require(context is None, "ambiguous_context")
            context = p
        elif row["type"] == "event_msg" and p["type"] == "thread_settings_applied":
            require(settings is None and p["thread_id"] == thread, "settings_mismatch")
            settings = p["thread_settings"]
        if context and settings:
            break
    require(context and settings and context["turn_id"], "identity_missing")
    for record, key in ((context, "effort"), (settings, "reasoning_effort")):
        require(Path(record["cwd"]).resolve() == root and record["model"] == "gpt-6.3-astra"
                and record[key] == "high", "model_or_workspace_mismatch")
    tier = settings.get("service_tier")
    require(context.get("service_tier", tier) == tier, "tier_mismatch")
    return context["turn_id"], tier if tier in TIERS else "unknown"


def usage(rows, thread, turn, *, requested=None):
    """Reconcile one complete first turn. No inference from file length or missing counters."""
    ids = set()
    names = ("input_tokens", "cached_input_tokens", "cache_write_input_tokens", "output_tokens",
             "reasoning_output_tokens", "total_tokens")
    sums = dict.fromkeys(names, 0)
    pending = None
    done = False
    for row in rows:
        p = row["payload"]
        kind = row["type"]
        if kind == "token_usage_record":
            require(not done and pending is None and p["response_id"] and p["response_id"] not in ids
                    and p["model"] == "gpt-6.3-astra" and thread == p["thread_id"] == p["session_id"]
                    and p["turn_id"] == turn, "response_mismatch")
            if requested is not None:
                require(p.get("service_tier", requested) == requested, "tier_mismatch")
            u = p["usage"]
            require(all(type(u[k]) is int and u[k] >= 0 for k in names)
                    and u["input_tokens"] + u["output_tokens"] == u["total_tokens"]
                    and u["cached_input_tokens"] <= u["input_tokens"]
                    and u["reasoning_output_tokens"] <= u["output_tokens"]
                    and u["cache_write_input_tokens"] == 0, "invalid_counters")
            if not ids:
                first = u["input_tokens"]
            ids.add(p["response_id"])
            for k in names:
                sums[k] += u[k]
                require(p["turn_token_usage"][k] == p["thread_token_usage"][k] == sums[k], "counter_drift")
            pending = u
        elif kind == "event_msg" and p["type"] == "token_count" and p.get("info"):
            info = p["info"]
            require(pending and all(info["last_token_usage"][k] == pending[k]
                                    and info["total_token_usage"][k] == sums[k] for k in names), "usage_mismatch")
            pending = None
        elif kind == "event_msg" and p["type"] == "task_complete":
            require(not done and p["turn_id"] == turn and pending is None and ids, "incomplete_turn")
            done = True
        elif kind == "turn_context" or (kind == "event_msg" and p["type"] in ("thread_settings_applied", "task_started")):
            raise Hold("session_changed")
    require(done, "unfinished")
    return dict(response_count=len(ids), first_input_tokens=first, total_tokens=sums["total_tokens"],
                input_uncached_tokens=sums["input_tokens"] - sums["cached_input_tokens"],
                cache_read_tokens=sums["cached_input_tokens"], cache_write_tokens=0,
                output_tokens=sums["output_tokens"], reasoning_tokens=sums["reasoning_output_tokens"])


def inspect_session(root, receipt, *, audit=False, verify=False):
    """Consume an existing private binding. No discovery by scanning unrelated sessions."""
    root = root.resolve(strict=True)
    thread = receipt["thread"]
    start = receipt["start"]
    with Path(receipt["log"]).open(encoding="utf-8") as stream:
        rows = map(json.loads, stream)
        if audit or verify:
            turn, tier = identity(rows, root, start, thread)
            if verify:
                require(tier == approved_tier(root), "tier_mismatch")
            return {"status": "VERIFIED" if verify else "AUDIT", "requested_tier": tier,
                    "usage": usage(rows, thread, turn, requested=tier)}
        expected = approved_tier(root)
        listing = workspace(root)
        if listing.get("status") == "HOLD":
            return listing
        tier = observe(listing, receipt["orca_id"], rows, root, start, thread, expected,
                       receipt.get("coordinator_id"))
        return {"status": "OBSERVED", "model": "gpt-6.3-astra", "effort": "high",
                "requested_tier": tier, "approved_tier": expected}


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", type=Path)
    parser.add_argument("--mode", choices=("preflight", "observe", "verify", "audit"), default="preflight")
    args = parser.parse_args()
    try:
        if args.mode == "preflight":
            result = preflight(args.workspace)
        else:
            result = inspect_session(args.workspace, json.load(sys.stdin), audit=args.mode == "audit",
                                     verify=args.mode == "verify")
    except Hold as error:
        result = {"status": "HOLD", "reason": str(error)}
    except (OSError, subprocess.SubprocessError, ValueError, TypeError, KeyError, AttributeError):
        result = {"status": "HOLD", "reason": "probe_failed"}
    print(json.dumps(result))
    sys.exit(2 if result["status"] == "HOLD" else 0)
