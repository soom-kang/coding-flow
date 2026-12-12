"""Deterministic Run state for Coding Flow policy 6.

The conductor calls this instead of re-deriving routing and bookkeeping rules.
Every command prints one JSON object. Exit 0 on success, 2 on invalid input.
"""
import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
import tempfile

SKILL = Path(__file__).resolve().parents[1]
WORKFLOW = SKILL / "workflow.yaml"
SCHEMA = 1
INSTRUCTION_FILES = ("AGENTS.md", "CLAUDE.md", ".claude/CLAUDE.md", "CONTRIBUTING.md", "README.md")
SECRET_NAME = re.compile(r"(^|/)(\.env(\..*)?|id_[a-z0-9]+|.*\.(pem|key|p12|pfx)|credentials.*|secrets?\..*)$", re.I)
ROLES = ("build", "design", "review", "second_review", "documentation")


class FlowError(Exception):
    pass


def _now():
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()


def _git(repo, *args, env=None, check=True):
    result = subprocess.run(["git", "-C", str(repo), *args], stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, env=env, timeout=60)
    if check and result.returncode != 0:
        raise FlowError(f"git {args[0]} failed: {result.stderr.decode(errors='replace').strip()}")
    return result.stdout.decode(errors="replace")


def _is_git(repo):
    try:
        return _git(repo, "rev-parse", "--is-inside-work-tree").strip() == "true"
    except (FlowError, OSError):
        return False


def _runs_root(repo):
    if _is_git(repo):
        common = Path(_git(repo, "rev-parse", "--git-common-dir").strip())
        if not common.is_absolute():
            common = (Path(repo) / common).resolve()
        return common / "coding-flow" / "runs"
    return Path.home() / ".coding-flow" / "runs"


def load_workflow():
    data = json.loads(WORKFLOW.read_text())
    if data.get("version") != 6:
        raise FlowError("workflow.yaml is not policy 6")
    return data


def package_version():
    match = re.search(r'^\s*version:\s*"([^"]+)"', (SKILL / "SKILL.md").read_text(), re.M)
    return match.group(1) if match else "unknown"


def _run_file(run, repo):
    path = Path(run)
    if path.is_file():
        return path
    if (path / "run.json").is_file():
        return path / "run.json"
    for root in (_runs_root(repo), Path.home() / ".coding-flow" / "runs"):
        if (root / run / "run.json").is_file():
            return root / run / "run.json"
    raise FlowError(f"unknown run {run}")


def load_run(run, repo):
    path = _run_file(run, repo)
    state = json.loads(path.read_text())
    if state.get("schema") != SCHEMA or state.get("policy") != 6:
        raise FlowError("run is not a policy 6 record; see references/legacy.md")
    return path, state


def save_run(path, state, event=None):
    if event:
        state["events"].append({"at": _now(), **event})
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n")
    os.replace(tmp, path)


def cmd_init(args):
    repo = Path(args.repo).resolve()
    workflow = load_workflow()
    run_id = dt.datetime.now().strftime("cf-%Y%m%d-%H%M%S-") + secrets.token_hex(2)
    evidence = _runs_root(repo) / run_id
    evidence.mkdir(parents=True, exist_ok=False)
    baseline = {"git": _is_git(repo)}
    if baseline["git"]:
        baseline["head"] = _git(repo, "rev-parse", "HEAD").strip()
        baseline["branch"] = _git(repo, "branch", "--show-current").strip()
        baseline["dirty"] = [line[3:] for line in _git(repo, "status", "--porcelain=v1").splitlines() if line]
    criteria = Path(args.criteria_file).read_text() if args.criteria_file else ""
    state = {
        "schema": SCHEMA, "policy": workflow["version"], "mode": workflow["mode"],
        "package_version": package_version(),
        "workflow_sha256": hashlib.sha256(WORKFLOW.read_bytes()).hexdigest(),
        "run": run_id, "created_at": _now(), "repo": str(repo), "evidence_dir": str(evidence),
        "objective": args.objective, "criteria": criteria, "checks": args.check or [],
        "baseline": baseline, "tier": None, "task_types": [], "candidates": [],
        "records": {}, "events": [],
    }
    save_run(evidence / "run.json", state, {"event": "init"})
    return {"run": run_id, "evidence_dir": str(evidence), "baseline": baseline}


def minimum_tier(flags, workflow):
    reasons = []
    critical = sorted(set(flags.get("task_types", [])) & set(workflow["critical_types"]))
    if critical:
        reasons.append("critical_type:" + ",".join(critical))
    if int(flags.get("write_scopes", 1)) > 1:
        reasons.append("multiple_write_scopes")
    if flags.get("design_unclear"):
        reasons.append("design_unclear")
    if reasons:
        return "L", reasons, bool(critical)
    for key, reason in (("browser_change", "browser_change"), ("new_tests", "new_tests")):
        if flags.get(key):
            reasons.append(reason)
    if not flags.get("known_fix", False):
        reasons.append("fix_not_known")
    if not flags.get("deterministic_check", False):
        reasons.append("no_deterministic_check")
    if int(flags.get("files", 1)) > 3:
        reasons.append("more_than_3_files")
    return ("M" if reasons else "S"), (reasons or ["bounded_known_fix"]), False


def cmd_triage(args):
    path, state = load_run(args.run, args.repo)
    workflow = load_workflow()
    try:
        flags = json.loads(args.flags)
    except json.JSONDecodeError as exc:
        raise FlowError(f"--flags is not JSON: {exc}") from exc
    if not isinstance(flags, dict):
        raise FlowError("--flags must be a JSON object")
    tier, reasons, critical = minimum_tier(flags, workflow)
    chosen = tier
    order = "SML"
    if args.tier:
        if order.index(args.tier) < order.index(tier):
            if critical:
                raise FlowError("critical types cannot go below L")
            if not args.reason:
                raise FlowError("lowering the minimum tier needs --reason")
        chosen = args.tier
    state["tier"] = chosen
    state["needs_design"] = bool(flags.get("design_unclear")) or int(flags.get("write_scopes", 1)) > 1
    state["task_types"] = sorted(set(state["task_types"]) | set(flags.get("task_types", [])))
    save_run(path, state, {"event": "triage", "minimum": tier, "tier": chosen,
                           "reasons": reasons, "override_reason": args.reason})
    return {"run": state["run"], "minimum_tier": tier, "tier": chosen, "reasons": reasons,
            "route": workflow["tiers"][chosen]["route"]}


def _launch(spec, workflow, note=None):
    if spec["effort"] in workflow["forbidden_efforts"]:
        raise FlowError(f"effort {spec['effort']} is forbidden")
    out = {"agent": spec["agent"], "model": spec["model"], "effort": spec["effort"],
           "worker_start_flags": f"--agent {spec['agent']} --model {spec['model']} --effort {spec['effort']}"}
    if note:
        out["note"] = note
    return out


def route(state, workflow, role, task_type=None, writer=None, fallback=False):
    tier = state.get("tier")
    if tier not in workflow["tiers"]:
        raise FlowError("run has no tier; run triage first")
    tiers = workflow["tiers"][tier]
    critical = set(workflow["critical_types"])
    if role == "build":
        if task_type in critical or (task_type is None and set(state["task_types"]) & critical):
            return _launch(workflow["critical"]["build"], workflow, "critical type")
        return _launch(tiers["build"], workflow)
    if role == "design":
        if "design" not in tiers:
            raise FlowError(f"tier {tier} has no design stage")
        if not state.get("needs_design", True):
            return {"skip": True, "note": "one write scope and a clear design: the builder plans inline"}
        return _launch(workflow["design_fallback"] if fallback else tiers["design"], workflow)
    if role == "review":
        if tiers["review"] == "none":
            return {"skip": True, "note": "tier S accepts on check evidence"}
        key = "fallback" if fallback else tiers["review"]
        return _launch(workflow["reviewers"][key], workflow, "read diff_and_checks only")
    if role == "second_review":
        if not set(state["task_types"]) & critical:
            return {"skip": True, "note": "no critical type in this run"}
        key = "second_review_if_astra_writer" if writer and "astra" in writer else "second_review"
        return _launch(workflow["critical"][key], workflow)
    if role == "documentation":
        return _launch(workflow["documentation"], workflow, "only when the user asked for documentation")
    raise FlowError(f"unknown role {role}")


def cmd_route(args):
    _, state = load_run(args.run, args.repo)
    result = route(state, load_workflow(), args.role, args.task_type, args.writer, args.fallback)
    return {"run": state["run"], "tier": state["tier"], "role": args.role, **result}


def _repo_map(repo, max_entries):
    files = [f for f in _git(repo, "ls-files").splitlines() if f and not SECRET_NAME.search(f)]
    dirs = {}
    for name in files:
        parts = name.split("/")
        key = "/".join(parts[:2]) + ("/" if len(parts) > 2 else "")
        dirs[key] = dirs.get(key, 0) + 1
    lines = [f"- {key} ({count} files)" if key.endswith("/") else f"- {key}"
             for key, count in sorted(dirs.items())]
    if len(lines) > max_entries:
        lines = lines[:max_entries] + [f"- ... {len(dirs) - max_entries} more entries"]
    return len(files), lines


def _line_count(path):
    try:
        with open(path, "rb") as handle:
            return sum(1 for _ in handle)
    except OSError:
        return None


def cmd_context(args):
    path, state = load_run(args.run, args.repo)
    repo = Path(state["repo"])
    out = ["# Context pack", "",
           f"Run `{state['run']}` · policy {state['policy']} · tier {state['tier'] or 'untriaged'}", "",
           "## Objective", "", state["objective"], ""]
    if state["criteria"].strip():
        out += ["## Acceptance criteria", "", state["criteria"].strip(), ""]
    if state["checks"]:
        out += ["## Checks", ""] + [f"- `{check}`" for check in state["checks"]] + [""]
    found = [name for name in INSTRUCTION_FILES if (repo / name).is_file()]
    out += ["## Instruction files (read before editing)", ""]
    out += [f"- {name}" for name in found] or ["- none found at the repository root"]
    out.append("")
    if args.paths:
        out += ["## Relevant paths", ""]
        for rel in args.paths:
            if SECRET_NAME.search(rel):
                continue
            target = repo / rel
            if target.is_dir():
                out.append(f"- {rel}/ (directory)")
            elif target.is_file():
                out.append(f"- {rel} ({_line_count(target)} lines)")
            else:
                out.append(f"- {rel} (missing)")
        out.append("")
    base = state["baseline"]
    if base.get("git"):
        out += ["## Baseline", "", f"- branch `{base.get('branch') or '(detached)'}` at `{base['head'][:12]}`"]
        if base.get("dirty"):
            out.append("- pre-existing changes (preserve): " + ", ".join(base["dirty"][:20]))
        total, lines = _repo_map(repo, args.max_entries)
        out += ["", f"## Repository map ({total} tracked files)", ""] + lines + [""]
    out += ["## Rules", "", "- Stay inside your write scope and preserve unrelated changes.",
            "- Do not open secret files (.env, keys, certificates); ask for variable names instead.",
            "- Do not commit, push or deploy.", ""]
    target = Path(state["evidence_dir"]) / "context.md"
    target.write_text("\n".join(out))
    save_run(path, state, {"event": "context", "paths": args.paths or []})
    return {"run": state["run"], "context": str(target), "bytes": target.stat().st_size}


def _snapshot_tree(repo, evidence):
    with tempfile.NamedTemporaryFile(dir=evidence, prefix="index-", delete=False) as handle:
        index = handle.name
    os.unlink(index)
    env = {**os.environ, "GIT_INDEX_FILE": index}
    try:
        _git(repo, "read-tree", "HEAD", env=env)
        _git(repo, "add", "-A", "--", ".", env=env)
        return _git(repo, "write-tree", env=env).strip()
    finally:
        if os.path.exists(index):
            os.unlink(index)


def cmd_candidate(args):
    path, state = load_run(args.run, args.repo)
    repo = Path(state["repo"])
    if not state["baseline"].get("git"):
        raise FlowError("candidate needs a Git workspace; for a folder record paths and hashes manually")
    evidence = Path(state["evidence_dir"])
    tree = _snapshot_tree(repo, evidence)
    base = state["baseline"]["head"]
    diff = _git(repo, "diff", "--binary", base, tree)
    files = [f for f in _git(repo, "diff", "--name-only", base, tree).splitlines() if f]
    (evidence / "candidate.diff").write_text(diff)
    result = {"run": state["run"], "fingerprint": tree, "files": files,
              "candidate_diff": str(evidence / "candidate.diff")}
    previous = state["candidates"][-1]["fingerprint"] if state["candidates"] else None
    if previous and previous != tree:
        (evidence / "delta.diff").write_text(_git(repo, "diff", "--binary", previous, tree))
        result["delta_diff"] = str(evidence / "delta.diff")
    result["unchanged_since_last"] = previous == tree
    if previous != tree:
        state["candidates"].append({"n": len(state["candidates"]) + 1, "fingerprint": tree,
                                    "files": files, "at": _now()})
    save_run(path, state, {"event": "candidate", "fingerprint": tree})
    return result


def _tail(text, lines=120):
    rows = text.splitlines()
    return "\n".join(rows[-lines:]) if len(rows) > lines else text


def cmd_checks(args):
    path, state = load_run(args.run, args.repo)
    if not state["checks"]:
        raise FlowError("no checks recorded; pass --check to init")
    repo = Path(state["repo"])
    evidence = Path(state["evidence_dir"])
    tree = _snapshot_tree(repo, evidence) if state["baseline"].get("git") else None
    results, log = [], [f"# Checks for fingerprint {tree}", ""]
    for command in state["checks"]:
        try:
            proc = subprocess.run(command, shell=True, cwd=repo, stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, timeout=args.timeout)
            code, output = proc.returncode, proc.stdout.decode(errors="replace")
        except subprocess.TimeoutExpired:
            code, output = "timeout", f"timed out after {args.timeout}s"
        results.append({"command": command, "exit": code})
        log += [f"## $ {command}", f"exit: {code}", "```", _tail(output), "```", ""]
    (evidence / "checks.log").write_text("\n".join(log))
    passed = all(r["exit"] == 0 for r in results)
    state.setdefault("check_runs", []).append({"fingerprint": tree, "passed": passed,
                                               "results": results, "at": _now()})
    save_run(path, state, {"event": "checks", "fingerprint": tree, "passed": passed})
    return {"run": state["run"], "fingerprint": tree, "passed": passed, "results": results,
            "log": str(evidence / "checks.log")}


PACKETS = {
    "build": """Read first: {context}
Task: {task}
Write scope: {scope}; leave all other paths untouched.
Checks to run before reporting:
{checks}
Report once with worker_done:
- changed and untracked paths
- each check command and its result (paste failures)
- change notes: what changed and why, 3-6 lines, for the final summary
- files you had to read that the Context pack did not list
- remaining risks
Do not commit, push or deploy. Ask the conductor with `ask` if the scope is wrong.
""",
    "review": """Read first: {context}
Review: {evidence}/candidate.diff (fingerprint {fingerprint})
Check output: {evidence}/checks.log
{delta}Browser: {browser}
Check correctness against each criterion, regressions in touched or called code,
whether the tests prove the criteria, and security in the changed lines.
Report once with worker_done:
- verdict: PASS | FAIL | BLOCKED
- fingerprint you reviewed
- findings: severity, file:line, problem, expected behavior
- missing checks
Read-only: do not edit the candidate.
""",
    "design": """Read first: {context}
Task: {task}
Write {evidence}/plan.md with:
- contracts and data shapes that cross scopes
- Task split: one write scope each, dependencies, critical types
- criteria mapped to Tasks and the checks that prove them
- open decisions for the user
Read-only for the repository.
""",
}


def cmd_packet(args):
    path, state = load_run(args.run, args.repo)
    evidence = Path(state["evidence_dir"])
    context = evidence / "context.md"
    if not context.is_file():
        raise FlowError("run `flow.py context` first")
    values = {"context": context, "evidence": evidence, "task": args.task or state["objective"],
              "scope": ", ".join(args.scope or []) or "(set --scope)",
              "checks": "\n".join(f"- `{c}`" for c in state["checks"]) or "- none recorded",
              "browser": args.browser or "not applicable", "fingerprint": None, "delta": ""}
    if args.role == "build" and not args.scope:
        raise FlowError("a build packet needs --scope")
    if args.role == "review":
        if not state["candidates"]:
            raise FlowError("run `flow.py candidate` first")
        values["fingerprint"] = state["candidates"][-1]["fingerprint"]
        if args.findings:
            values["delta"] = (f"Re-review only: {evidence}/delta.diff and whether these findings are closed:\n"
                               f"{Path(args.findings).read_text().strip()}\n")
    packets = evidence / "packets"
    packets.mkdir(exist_ok=True)
    target = packets / f"{args.role}-{len(list(packets.glob(args.role + '-*.md'))) + 1}.md"
    target.write_text(PACKETS[args.role].format(**values))
    save_run(path, state, {"event": "packet", "role": args.role, "file": target.name})
    return {"run": state["run"], "packet": str(target), "bytes": target.stat().st_size}


def cmd_verdict(args):
    path, state = load_run(args.run, args.repo)
    state.setdefault("verdicts", []).append({"reviewer": args.reviewer, "verdict": args.verdict,
                                             "fingerprint": args.fingerprint, "at": _now()})
    save_run(path, state, {"event": "verdict", "reviewer": args.reviewer, "verdict": args.verdict})
    return {"run": state["run"], "reviewer": args.reviewer, "verdict": args.verdict}


def cmd_accept(args):
    _, state = load_run(args.run, args.repo)
    workflow = load_workflow()
    missing = []
    if state.get("tier") not in workflow["tiers"]:
        raise FlowError("run has no tier; run triage first")
    if not state["candidates"]:
        raise FlowError("no candidate recorded")
    frozen = state["candidates"][-1]["fingerprint"]
    current = _snapshot_tree(Path(state["repo"]), Path(state["evidence_dir"]))
    if current != frozen:
        missing.append("workspace changed after the last candidate")
    runs = [r for r in state.get("check_runs", []) if r["fingerprint"] == frozen]
    if not runs or not runs[-1]["passed"]:
        missing.append("passing checks on the frozen candidate")
    needed = []
    if workflow["tiers"][state["tier"]]["review"] != "none":
        needed.append("primary")
    if set(state["task_types"]) & set(workflow["critical_types"]):
        needed.append("second")
    for reviewer in needed:
        latest = [v for v in state.get("verdicts", []) if v["reviewer"] == reviewer]
        if not latest or latest[-1]["verdict"] != "PASS" or latest[-1]["fingerprint"] != frozen:
            missing.append(f"{reviewer} review PASS on {frozen[:12]}")
    return {"run": state["run"], "tier": state["tier"], "fingerprint": frozen,
            "accepted": not missing, "missing": missing}


def _set(records, key, value):
    parts = key.split(".")
    node = records
    for part in parts[:-1]:
        node = node.setdefault(part, {})
        if not isinstance(node, dict):
            raise FlowError(f"{key} crosses a non-object record")
    node[parts[-1]] = value


def cmd_record(args):
    path, state = load_run(args.run, args.repo)
    try:
        value = json.loads(args.value)
    except json.JSONDecodeError:
        value = args.value
    _set(state["records"], args.key, value)
    save_run(path, state, {"event": "record", "key": args.key})
    return {"run": state["run"], "key": args.key, "value": value}


def cmd_status(args):
    _, state = load_run(args.run, args.repo)
    latest = state["candidates"][-1] if state["candidates"] else None
    return {"run": state["run"], "policy": state["policy"], "package_version": state["package_version"],
            "tier": state["tier"], "objective": state["objective"][:200],
            "evidence_dir": state["evidence_dir"], "latest_candidate": latest,
            "records": state["records"], "last_events": state["events"][-5:]}


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default=".", help="workspace (default: current directory)")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("init")
    p.add_argument("--objective", required=True)
    p.add_argument("--criteria-file")
    p.add_argument("--check", action="append")
    p = sub.add_parser("triage")
    p.add_argument("--run", required=True)
    p.add_argument("--flags", required=True, help="JSON: task_types, write_scopes, browser_change, new_tests (new test files or "
                   "fixtures, not cases added to an existing test file), known_fix, "
                   "deterministic_check, design_unclear, files")
    p.add_argument("--tier", choices=["S", "M", "L"])
    p.add_argument("--reason")
    p = sub.add_parser("route")
    p.add_argument("--run", required=True)
    p.add_argument("--role", required=True, choices=ROLES)
    p.add_argument("--task-type")
    p.add_argument("--writer", help="observed writer model, for second_review")
    p.add_argument("--fallback", action="store_true", help="confirmed scoped provider denial")
    p = sub.add_parser("context")
    p.add_argument("--run", required=True)
    p.add_argument("--paths", nargs="*")
    p.add_argument("--max-entries", type=int, default=200)
    p = sub.add_parser("candidate")
    p.add_argument("--run", required=True)
    p = sub.add_parser("checks")
    p.add_argument("--run", required=True)
    p.add_argument("--timeout", type=int, default=900)
    p = sub.add_parser("packet")
    p.add_argument("--run", required=True)
    p.add_argument("--role", required=True, choices=sorted(PACKETS))
    p.add_argument("--task")
    p.add_argument("--scope", nargs="*")
    p.add_argument("--browser", help="approved URL and start command, for review")
    p.add_argument("--findings", help="file with previous findings, for a re-review")
    p = sub.add_parser("verdict")
    p.add_argument("--run", required=True)
    p.add_argument("--reviewer", required=True, choices=["primary", "second"])
    p.add_argument("--verdict", required=True, choices=["PASS", "FAIL", "BLOCKED"])
    p.add_argument("--fingerprint", required=True)
    p = sub.add_parser("accept")
    p.add_argument("--run", required=True)
    p = sub.add_parser("record")
    p.add_argument("--run", required=True)
    p.add_argument("--key", required=True)
    p.add_argument("--value", required=True)
    p = sub.add_parser("status")
    p.add_argument("--run", required=True)
    return parser


COMMANDS = {"init": cmd_init, "triage": cmd_triage, "route": cmd_route, "context": cmd_context,
            "candidate": cmd_candidate, "checks": cmd_checks, "packet": cmd_packet,
            "verdict": cmd_verdict, "accept": cmd_accept, "record": cmd_record, "status": cmd_status}


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        result = COMMANDS[args.command](args)
    except (FlowError, OSError, ValueError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
