"""Deterministic Run state for Coding Flow policy 7.

The conductor calls this instead of re-deriving routing and bookkeeping rules.
Every command prints one JSON object. Exit 0 on success, 2 on invalid input.
"""
import argparse
import datetime as dt
import hashlib
import json
import os
import re
import secrets
import subprocess
import sys
import tempfile
import time
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
WORKFLOW = SKILL / "workflow.yaml"
SCHEMA = 1
INSTRUCTION_FILES = ("AGENTS.md", "CLAUDE.md", ".claude/CLAUDE.md", "CONTRIBUTING.md", "README.md")
SECRET_NAME = re.compile(r"(^|/)(\.env(\..*)?|id_[a-z0-9]+|.*\.(pem|key|p12|pfx)|credentials.*|secrets?\..*)$", re.IGNORECASE)
ROLES = ("build", "design", "review", "second_review")


class FlowError(Exception):
    pass


def _now():
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()


def _git(repo, *args, env=None, check=True):
    result = subprocess.run(["git", "--no-optional-locks", "-C", str(repo), *args], capture_output=True, check=False, env=env, timeout=60)
    if check and result.returncode != 0:
        raise FlowError(f"git {args[0]} failed: {result.stderr.decode(errors='replace').strip()}")
    return result.stdout.decode(errors="replace")


def _runs_root(repo):
    common = Path(_git(repo, "rev-parse", "--git-common-dir").strip())
    repo = Path(repo).resolve()
    common = (repo / common).resolve()
    external = os.environ.get("CODING_FLOW_EVIDENCE_ROOT")
    if external is None:
        return common / "coding-flow" / "runs"
    base = Path(external)
    if (not base.is_absolute() or base.resolve() != base or not base.is_dir()
            or repo in (base, *base.parents) or common in (base, *base.parents)
            or any((p / ".git").exists() for p in (base, *base.parents))):
        raise FlowError("HOLD: use an absolute private evidence directory outside Git workspaces")
    root = base / digest([str(repo), str(common)])
    for folder in (base, root):
        if folder.is_symlink() or (folder.exists() and (
                not folder.is_dir() or folder.stat().st_mode & 0o077
                or (hasattr(os, "getuid") and folder.stat().st_uid != os.getuid()))):
            raise FlowError("HOLD: evidence storage must be owner-only")
    return root


def load_workflow():
    data = json.loads(WORKFLOW.read_text())
    if data.get("version") != 7:
        raise FlowError("workflow.yaml is not policy 7")
    return data


def package_version():
    match = re.search(r'^\s*version:\s*"([^"]+)"', (SKILL / "SKILL.md").read_text(), re.MULTILINE)
    return match.group(1) if match else "unknown"


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def binding(state):
    return digest([state[k] for k in ("run", "repo", "owner", "experiments", "baseline",
                                      "scope", "criteria", "objective", "checks", "workflow_sha256", "inline")])


def load_run(run, repo):
    root = _runs_root(repo)
    path = Path(run)
    if path.name != "run.json" or not path.is_file():
        path = (path if path.is_dir() else root / run) / "run.json"
    path = path.resolve()
    if path.parent.parent != root or not path.is_file():
        raise FlowError("unknown run")
    state = json.loads(path.read_text())
    if state.get("policy") == 6:
        raise FlowError("HOLD: resume with the verified v4.0.1 Policy 6 patch/tag and original owner/workspace; see references/legacy.md")
    if state.get("schema") != SCHEMA or state.get("policy") != 7:
        raise FlowError("HOLD: see references/legacy.md")
    if (state.get("package_version") != package_version()
            or state.get("workflow_sha256") != hashlib.sha256(WORKFLOW.read_bytes()).hexdigest()
            or state["repo"] != str(Path(repo).resolve())
            or path != root / identifier(state["run"]) / "run.json"
            or Path(state["evidence_dir"]) != path.resolve().parent
            or state["baseline"].get("storage", str(root)) != str(root)
            or state["binding"] != binding(state)):
        raise FlowError("HOLD: package, policy, owner, workspace or input drift")
    return path, state


def save_run(path, state, event=None):
    if event:
        state["events"].append({"at": _now(), **event})
    with tempfile.NamedTemporaryFile(dir=path.parent, mode="w", encoding="utf-8", delete=False) as tmp:
        json.dump(state, tmp, indent=2, ensure_ascii=False)
        tmp.write("\n")
    os.replace(tmp.name, path)


def identifier(value):
    if not isinstance(value, str) or value.lower() in ("unknown", "null", "none") or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,160}", value):
        raise FlowError("HOLD: expected an opaque ID")
    return value


def scope_path(value):
    value = value.rstrip("/")
    guard(value)
    if value in ("", ".", ".git") or value.startswith(".git/") or SECRET_NAME.search(value) or Path(value).is_absolute() or ".." in Path(value).parts or str(Path(value)) != value:
        raise FlowError("invalid repository-relative scope")
    return value


def covered(name, scope):
    return any(name == p or name.startswith(p + "/") for p in scope)


def cmd_preflight(args):
    """Exercise the actual state and snapshot paths without creating a Run."""
    repo = Path(args.repo).resolve()
    load_workflow()
    package_version()
    if Path(_git(repo, "rev-parse", "--show-toplevel").strip()).resolve() != repo:
        raise FlowError("HOLD: use a Git repository root")
    dirty(repo)
    before = index_id(repo)
    for name in args.source_file:
        source = repo / scope_path(name)
        if source.resolve() != source or not source.is_file():
            raise FlowError("HOLD: expected a regular source file")
        with source.open("r+b"):
            pass
        with tempfile.NamedTemporaryFile(dir=source.parent):
            pass
    root = _runs_root(repo)
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=root) as scratch:
        folder = Path(scratch)
        path = folder / "run.json"
        path.with_suffix(".lock").touch(exist_ok=False)
        save_run(path, {})
        save_run(path, {"probe": True})
        if json.loads(path.read_text()) != {"probe": True}:
            raise FlowError("HOLD: evidence readback failed")
        tree = _snapshot_tree(repo, folder)
        env = _object_env(repo, folder)
        blob = _git(repo, "hash-object", "-w", str(path), env=env).strip()
        _git(repo, "cat-file", "-e", blob, env=env)
        _git(repo, "diff", "--no-ext-diff", "--name-only", "HEAD", tree, env=env)
        if before != index_id(repo):
            raise FlowError("HOLD: index drift")
    return {"storage": "external" if "CODING_FLOW_EVIDENCE_ROOT" in os.environ else "git",
            "snapshot": "verified"}


def cmd_init(args):
    repo = Path(args.repo).resolve()
    workflow = load_workflow()
    if Path(_git(repo, "rev-parse", "--show-toplevel").strip()).resolve() != repo:
        raise FlowError("HOLD: use a Git repository root")
    experiments = sorted(set(args.experiment))
    if set(experiments) - set(workflow["experiments"]):
        raise FlowError("unsupported experiment")
    if args.criteria_file and SECRET_NAME.search(args.criteria_file):
        raise FlowError("HOLD: unsafe criteria path")
    criteria = Path(args.criteria_file).read_text() if args.criteria_file else args.objective
    criteria = [line.strip() for line in criteria.splitlines() if line.strip()]
    if not criteria or not all(c.strip() for c in args.check):
        raise FlowError("criteria and checks required")
    guard("\n".join([args.objective, *criteria, *args.check]))
    run_id = dt.datetime.now(dt.timezone.utc).strftime("cf-%Y%m%d-%H%M%S-") + secrets.token_hex(3)
    root = _runs_root(repo)
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    evidence = root / run_id
    evidence.mkdir(mode=0o700)
    baseline = {"git": True, "head": _git(repo, "rev-parse", "HEAD").strip(),
                "branch": _git(repo, "branch", "--show-current").strip(),
                "index": index_id(repo), "dirty": dirty(repo), "storage": str(root)}
    baseline["tree"] = _snapshot_tree(repo, evidence)
    state = {"schema": SCHEMA, "policy": 7, "mode": workflow["mode"], "owner": identifier(args.owner),
                 "package_version": package_version(), "experiments": experiments,
                 "workflow_sha256": hashlib.sha256(WORKFLOW.read_bytes()).hexdigest(),
                 "run": run_id, "created_at": _now(), "repo": str(repo), "evidence_dir": str(evidence),
                 "objective": args.objective, "criteria": criteria, "checks": args.check,
                 "scope": [scope_path(p) for p in args.scope], "baseline": baseline,
                 "tier": None, "flags": {}, "candidates": [], "records": {}, "events": [], "actors": [],
                 "verdicts": [], "check_runs": [], "rounds": 0, "epoch": 0}
    state["inline"] = {"trusted": args.trusted_local, "context": args.inline_context,
                       "model": identifier(args.conductor_model) if args.conductor_model else None,
                       "effort": args.conductor_effort,
                       "sources": [scope_path(p) for p in args.source_file]}
    state["binding"] = binding(state)
    save_run(evidence / "run.json", state, {"event": "init"})
    return {"run": run_id, "evidence_dir": str(evidence), "baseline": baseline}


BOOL_FLAGS = {"browser_change", "new_tests", "design_unclear", "known_fix", "deterministic_check",
              "complex_contract", "complex_logic", "unknown_cause", "verification_gap", "feature"}
COUNTS = {"files", "write_scopes"}


def merge_flags(old, new, workflow):
    if not isinstance(new, dict) or set(new) - BOOL_FLAGS - COUNTS - {"task_types"}:
        raise FlowError("unknown flags")
    flags = old.copy()
    for key, value in new.items():
        if key in BOOL_FLAGS:
            if type(value) is not bool:
                raise FlowError("expected boolean")
            if key in ("known_fix", "deterministic_check"):
                flags[key] = value
            else:
                flags[key] = value or old.get(key, False)
        elif key in COUNTS:
            if type(value) is not int or value < 1:
                raise FlowError("expected positive count")
            flags[key] = max(value, old.get(key, 1))
        else:
            if not isinstance(value, list) or any(t not in workflow["critical_types"] for t in value):
                raise FlowError("unknown critical type")
            flags[key] = sorted(set(old.get(key, [])) | set(value))
    return flags


def requirements(state):
    flags = state["flags"]
    critical = bool(flags.get("task_types"))
    design = bool(flags.get("design_unclear"))
    if critical or design or flags.get("complex_contract") or flags.get("write_scopes", 1) > 1:
        tier = "L"
    elif (flags.get("known_fix") and flags.get("deterministic_check")
          and flags.get("files", 4) <= 3 and flags.get("write_scopes") == 1
          and not any(flags.get(k) for k in BOOL_FLAGS - {"known_fix", "deterministic_check"})):
        tier = "S"
    else:
        tier = "M"
    tier = max(tier, state["tier"] or "S", key="SML".index)
    return {"tier": tier, "critical": critical, "design": design, "browser": bool(flags.get("browser_change")),
                "reviews": ["primary", "second"] if critical else [] if tier == "S" else ["primary"]}


def cmd_triage(args):
    path, state = args.loaded
    workflow = load_workflow()
    try:
        flags = merge_flags(state["flags"], json.loads(args.flags), workflow)
    except (ValueError, FlowError) as exc:
        state["invalid_flags"] = True
        save_run(path, state, {"event": "invalid_flags"})
        raise FlowError("HOLD: supply valid risk flags") from exc
    old = requirements(state)
    previous = state["flags"]
    state["flags"] = flags
    tier = requirements(state)["tier"]
    lower = args.tier and "SML".index(args.tier) < "SML".index(tier)
    if lower:
        args.tier = tier
    state["tier"] = args.tier or tier
    state.pop("invalid_flags", None)
    req = requirements(state)
    if (req != old or flags != previous) and (active(state) or current(state) or writers(state)):
        state["epoch"] += 1
        state["reconfirm"] = True
    save_run(path, state, {"event": "triage", **req})
    if lower:
        raise FlowError("cannot lower the risk floor; evidence retained")
    return {"run": state["run"], "minimum_tier": tier, **req}


def _launch(spec, workflow, note=None):
    if spec["effort"] in workflow["forbidden_efforts"]:
        raise FlowError(f"effort {spec['effort']} is forbidden")
    out = {"agent": spec["agent"], "model": spec["model"], "effort": spec["effort"],
           "worker_start_flags": f"--agent {spec['agent']} --model {spec['model']} --effort {spec['effort']}"}
    if note:
        out["note"] = note
    return out


def inline_reason(state, workflow, tier, spec):
    """Only an explicitly trusted, single-scope Astra build can reuse its coordinator."""
    policy = state["inline"]
    if tier not in ("S", "M") or "inline_" + tier.lower() not in state["experiments"]:
        return "tier disabled"
    if "astra_build" not in state["experiments"] or policy["model"] != spec["model"]:
        return "requires matching Astra build"
    if policy["effort"] not in workflow["conductor"]["accepted_efforts"]:
        return "unverified conductor effort"
    if not policy["trusted"] or policy["context"] != "reusable":
        return "requires trusted local workspace and reusable context"
    if state["flags"].get("write_scopes") != 1 or state["flags"].get("verification_gap"):
        return "unconfirmed single scope or verification gap"
    if tier == "S" and not policy["sources"]:
        return "missing production file list"
    if any(a["role"] == "build" and a.get("execution") != "inline" for a in state["actors"]):
        return "keep delegated writer"
    return None


def route(state, workflow, role, task_type=None, writer=None, fallback=False):
    if not state["tier"] or state.get("invalid_flags"):
        raise FlowError("HOLD: run triage first")
    req = requirements(state)
    tier = req["tier"]
    if task_type in workflow["critical_types"] and task_type not in state["flags"].get("task_types", []):
        raise FlowError("HOLD: add this risk through triage first")
    if role == "build":
        if req["critical"]:
            spec = workflow["critical"]["build"]
        elif "astra_build" in state["experiments"]:
            high = tier == "L" or any(state["flags"].get(k) for k in ("unknown_cause", "complex_logic"))
            spec = dict(workflow["astra_build"], effort="high" if high else "medium")
        else:
            spec = workflow["tiers"][tier]["build"]
        reason = inline_reason(state, workflow, tier, spec)
        if reason:
            return dict(_launch(spec, workflow), execution="delegated", reason=reason)
        return {"execution": "inline", "model": spec["model"], "effort": state["inline"]["effort"],
                "reason": "trusted single scope, matching Astra and reusable context"}
    if role == "design":
        if not req["design"]:
            return {"skip": True}
        return _launch(workflow["design_fallback"] if fallback else workflow["tiers"]["L"]["design"], workflow)
    if fallback and req["critical"]:
        raise FlowError("HOLD: Critical reviews require Sonnet and Opus")
    if role == "second_review":
        if not req["critical"]:
            return {"skip": True}
        if writer != workflow["critical"]["build"]["model"]:
            raise FlowError("HOLD: verify the Critical writer")
        return _launch(workflow["critical"]["second_review"], workflow)
    if not req["reviews"]:
        return {"skip": True}
    return _launch(workflow["reviewers"]["fallback" if fallback else "cross"], workflow)


def cmd_route(args):
    _, state = args.loaded
    if args.role == "build" and any(a.get("execution") == "inline" for a in active(state)):
        raise FlowError("HOLD: inline writer active")
    if args.role == "build" and current(state):
        raise FlowError("HOLD: frozen candidate")
    if state.get("reconfirm") or state.get("uncertain"):
        raise FlowError("HOLD: unresolved scope or worker liveness")
    result = route(state, load_workflow(), args.role, args.task_type, args.writer, args.fallback)
    return {"run": state["run"], "tier": state["tier"], "role": args.role, **result}


def _repo_map(repo, max_entries):
    files = [f for f in _git(repo, "ls-files").splitlines() if f and not SECRET_NAME.search(f)]
    dirs: dict[str, int] = {}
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
    path, state = args.loaded
    repo = Path(state["repo"])
    out = ["# Context pack", "",
           f"Run `{state['run']}` · policy {state['policy']} · tier {state['tier'] or 'untriaged'}", "",
           "## Objective", "", state["objective"], ""]
    if "\n".join(state["criteria"]):
        out += ["## Acceptance criteria", "", "\n".join(state["criteria"]), ""]
    if state["checks"]:
        out += ["## Checks", ""] + [f"- `{check}`" for check in state["checks"]] + [""]
    found = [name for name in INSTRUCTION_FILES if (repo / name).is_file()]
    out += ["## Instruction files (read before editing)", ""]
    out += [f"- {name}" for name in found] or ["- none found at the repository root"]
    out.append("")
    if args.paths:
        out += ["## Relevant paths", ""]
        for rel in args.paths:
            if SECRET_NAME.search(rel) or Path(rel).is_absolute() or ".." in Path(rel).parts:
                continue
            target = repo / rel
            if repo not in target.resolve().parents:
                continue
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
    if args.max_entries > 0:
        total, lines = _repo_map(repo, args.max_entries)
        out += ["", f"## Repository map ({total} tracked files)", ""] + lines + [""]
    out += ["## Rules", "", "- Stay inside your write scope and preserve unrelated changes.",
            "- Do not open secret files (.env, keys, certificates); ask for variable names instead.",
            "- Do not commit, push or deploy.", ""]
    target = Path(state["evidence_dir"]) / "context.md"
    guard("\n".join(out))
    target.write_text("\n".join(out))
    save_run(path, state, {"event": "context"})
    return {"run": state["run"], "context": str(target), "bytes": target.stat().st_size}


def _object_env(repo, directory):
    objects = Path(directory) / "objects"
    objects.mkdir(mode=0o700, exist_ok=True)
    if objects.is_symlink():
        raise FlowError("HOLD: unsafe snapshot storage")
    original = (Path(repo) / _git(repo, "rev-parse", "--git-path", "objects").strip()).resolve()
    if os.pathsep in str(original):
        raise FlowError("HOLD: ambiguous Git alternate path")
    return {**os.environ, "GIT_OBJECT_DIRECTORY": str(objects),
            "GIT_ALTERNATE_OBJECT_DIRECTORIES": str(original)}


def _snapshot_tree(repo, evidence, *, transient=False):
    with tempfile.TemporaryDirectory(dir=evidence) as temp:
        env = _object_env(repo, temp if transient else evidence)
        env["GIT_INDEX_FILE"] = str(Path(temp) / "index")
        opts = ("-c", "core.splitIndex=false", "-c", "core.fsmonitor=false")
        _git(repo, *opts, "read-tree", "HEAD", env=env)
        _git(repo, *opts, "add", "-A", "--", ".", env=env)
        return _git(repo, *opts, "write-tree", env=env).strip()


SENSITIVE = re.compile(r"(?i)(?:password|api[_-]?key|token|secret|authorization|cookie)\s*[:=]\s*\S|"
                       r"BEGIN [A-Z ]*PRIVATE KEY|SENSITIVE_MARKER|gh[pousr]_[\w]{20,}|sk-[\w-]{20,}")


def guard(text):
    if SENSITIVE.search(text) or "\x00" in text or "\ufffd" in text:
        raise FlowError("HOLD: sensitive or binary evidence; isolate a safe workspace")


def index_id(repo):
    return digest(_git(repo, "ls-files", "--stage", "-z"))


def dirty(repo):
    data = _git(repo, "status", "--porcelain=v1", "-z", "--no-renames", "-uall")
    paths = [line[3:] for line in data.split("\0") if line]
    for name in paths:
        if SECRET_NAME.search(name):
            raise FlowError("HOLD: sensitive path")
        guard(name)
        path = Path(repo) / name
        if path.is_symlink() or (path.exists() and not path.is_file()):
            raise FlowError("HOLD: unsupported file type")
        if path.is_file():
            guard(path.read_bytes().decode(errors="replace"))
    return paths


def snapshot(state, *, transient=False):
    repo, base = Path(state["repo"]), state["baseline"]
    if (_git(repo, "rev-parse", "HEAD").strip() != base["head"] or index_id(repo) != base["index"]
            or _git(repo, "branch", "--show-current").strip() != base["branch"]):
        raise FlowError("HOLD: HEAD or index drift")
    dirty(repo)
    tree = _snapshot_tree(repo, state["evidence_dir"], transient=transient)
    if transient:
        return tree, []
    files = _git(repo, "diff", "--no-renames", "--name-only", "-z", base["tree"], tree,
                 env=_object_env(repo, state["evidence_dir"])).split("\0")[:-1]
    if any(not covered(f, state["scope"]) or f in base["dirty"] for f in files):
        raise FlowError("HOLD: out-of-scope or pre-existing edit")
    return tree, files


def safe_diff(state, start, end):
    text = _git(state["repo"], "diff", "--no-ext-diff", "--no-textconv", "--no-renames", start, end,
                env=_object_env(state["repo"], state["evidence_dir"]))
    guard(text)
    if "Binary files " in text:
        raise FlowError("HOLD: binary diff")
    return text


def writers(state):
    return [a for a in state["actors"] if a["role"] == "build" and a["epoch"] == state["epoch"]]


def active(state):
    return [a for a in state["actors"] if not a.get("released")]


def valid_coverage(state):
    coverage = state["records"].get("coverage")
    return (isinstance(coverage, list) and len(coverage) == len(state["criteria"])
            and all(type(i) is int and 1 <= i <= len(state["checks"]) for i in coverage))


CHECK_PATH = re.compile(
    r"(?:^|[./_-])(?:tests?|specs?|checks?|fixtures?|snapshots?|__tests__|__snapshots__|"
    r"conftest|pytest|jest|vitest|playwright|cypress|tox|config|harness|coverage)(?:[./_-]|$)"
    r"|(?:^|/)(?:Makefile|pyproject.toml|package.json|setup.cfg|go.mod|Cargo.toml|.*lock)$"
    r"|\.(?:ini|toml|ya?ml|json|snap)$", re.IGNORECASE)


CHECK_EDIT = re.compile(
    r"^[+-](?![+-]{2})(?:.*?\b(?:assert\w*|expect|test_\w+|pytest|unittest|describe|it|test|"
    r"skip|xfail|ignore|fixture|snapshot|noqa|nocover)\b|.*?#\[cfg\(test\)\])",
    re.MULTILINE | re.IGNORECASE)


def needs_review(state, files, inline, diff):
    # A filename heuristic can only add review. S inline also requires a positive source list.
    return (len(files) > 3 or any(CHECK_PATH.search(f) for f in files)
            or (inline and (CHECK_EDIT.search(diff) or any(
                f not in state["inline"]["sources"] for f in files))))


def cmd_candidate(args):
    path, state = args.loaded
    authors = writers(state)
    inline = len(authors) == 1 and authors[0].get("execution") == "inline"
    if (state.get("uncertain") or not authors or state.get("reconfirm") or state.get("invalid_flags")
            or (active(state) and (not inline or active(state) != authors))):
        raise FlowError("HOLD: require verified, released writers")
    tree, files = snapshot(state)
    if not valid_coverage(state):
        raise FlowError("HOLD: map criteria before freeze")
    if len(writers(state)) != state["flags"].get("write_scopes", 1):
        raise FlowError("HOLD: reconcile all write scopes")
    if not files or any(not any(covered(f, a["scope"]) for a in writers(state)) for f in files):
        raise FlowError("HOLD: no attributable change")
    if inline:
        observed(state, authors[0], "build")
        if authors[0]["released"] and authors[0]["released"] != tree:
            raise FlowError("HOLD: changed after inline freeze")
        authors[0]["released"] = tree
    text = safe_diff(state, state["baseline"]["tree"], tree)
    if requirements(state)["tier"] == "S" and needs_review(state, files, inline, text):
        state["tier"] = "M"
        state["flags"]["files"] = max(len(files), state["flags"].get("files", 1))
        state["reconfirm"] = True
        state["epoch"] += 1
        save_run(path, state, {"event": "expanded", "fingerprint": tree})
        raise FlowError("HOLD: check inputs, uncertain source or expanded scope require M review")
    integration = state.get("integration", {})
    if any(a.get("child") for a in writers(state)) and (
            integration.get("epoch") != state["epoch"] or integration.get("tree") != tree):
        raise FlowError("HOLD: verify child integration against destination")
    latest = current(state)
    if latest:
        if latest["fingerprint"] == tree:
            return dict(latest, unchanged_since_last=True)
        raise FlowError("HOLD: changed frozen candidate; require a new writer epoch")
    number = len(state["candidates"]) + 1
    folder = path.parent / f"candidate-{number}-{tree}"
    folder.mkdir(exist_ok=True)
    target = folder / "candidate.diff"
    target.write_text(text)
    item = {"n": number, "fingerprint": tree, "files": files, "at": _now(), "epoch": state["epoch"],
                "candidate_diff": str(target), "diff_digest": digest(text)}
    state["candidates"].append(item)
    save_run(path, state, {"event": "candidate", "fingerprint": tree})
    return dict(item, unchanged_since_last=False)


def current(state):
    if state["candidates"] and state["candidates"][-1]["epoch"] == state["epoch"]:
        return state["candidates"][-1]


def environment(state):
    return digest([state["binding"], state["checks"], sys.version, sys.executable, sys.platform,
                   os.environ.get("PATH"), state["records"].get("environment")])


def cmd_checks(args):
    path, state = args.loaded
    candidate = current(state)
    if state.get("uncertain") or not candidate or active(state) or state.get("invalid_flags") or state.get("reconfirm"):
        raise FlowError("HOLD: freeze first")
    if not state["records"].get("environment"):
        raise FlowError("BLOCKED: record the dependency and environment identifier")
    if any(v["verdict"] == "FAIL" for v in votes(state, candidate).values()):
        raise FlowError("HOLD: fix open findings first")
    tree = candidate["fingerprint"]
    if snapshot(state)[0] != tree:
        raise FlowError("HOLD: freeze again")
    log = Path(candidate["candidate_diff"]).with_name(f"checks-{len(state['check_runs'])+1}.log")
    receipt = {"run": state["run"], "repo": state["repo"], "policy": state["workflow_sha256"],
                   "candidate": candidate["n"], "fingerprint": tree, "environment": environment(state),
                   "started": _now(), "source": "flow.py", "results": [], "log": str(log), "passed": False}
    state["check_runs"].append(receipt)
    save_run(path, state, {"event": "checks_started"})
    code: int | str
    for command in state["checks"]:
        try:
            code = subprocess.run(command, shell=True, check=False, cwd=state["repo"], stdout=subprocess.DEVNULL,
                                  stderr=subprocess.STDOUT, timeout=args.timeout).returncode
        except (subprocess.TimeoutExpired, OSError):
            code = "blocked"
        after = snapshot(state)[0]
        receipt["results"].append({"command": command, "exit": code, "before": tree, "after": after})
        if after != tree or code != 0:
            break
    receipt["ended"] = _now()
    receipt["passed"] = all(r["exit"] == 0 and r["after"] == tree for r in receipt["results"])
    log.write_text("".join(f"exit: {r['exit']}\n" for r in receipt["results"]))
    receipt["log_digest"] = digest(log.read_text())
    save_run(path, state, {"event": "checks", "passed": receipt["passed"]})
    return receipt


def check_status(state, candidate):
    if not state["check_runs"] or state["check_runs"][-1]["candidate"] != candidate["n"]:
        return "CANDIDATE"
    r = state["check_runs"][-1]
    if (not r.get("ended") or r["environment"] != environment(state) or r["source"] != "flow.py"
            or r["run"] != state["run"] or r["repo"] != state["repo"] or r["policy"] != state["workflow_sha256"]
            or r["fingerprint"] != candidate["fingerprint"] or not Path(r["log"]).is_file()
            or r["log_digest"] != digest(Path(r["log"]).read_text())
            or any(x["exit"] in ("blocked", 126, 127) or x["after"] != r["fingerprint"]
                   or x["before"] != r["fingerprint"] for x in r["results"])):
        return "BLOCKED"
    if not r["passed"] or any(x["exit"] != 0 for x in r["results"]):
        return "FAIL"
    if [x["command"] for x in r["results"]] != state["checks"]:
        return "BLOCKED"
    return "CHECKS_PASSED"


REVIEW = {"primary": "review", "second": "second_review"}


def votes(state, candidate):
    return {v["reviewer"]: v for v in state["verdicts"]
            if v["candidate"] == candidate["n"] and v["receipt"] == len(state["check_runs"])}


def observed(state, row, role):
    if row.get("execution") == "inline":
        spec = route(state, load_workflow(), "build")
        identifier(row.get("approval"))
        if (role != "build" or row["session"] != state["owner"] or row["dispatch"] is not None
                or row["scope"] != state["scope"] or row["task"] != "inline-build"
                or any(row.get(k) != spec.get(k) for k in ("execution", "model", "effort"))):
            raise FlowError("HOLD: inline writer mismatch")
        return
    for k in ("dispatch", "session", "approval"):
        identifier(row.get(k))
    if row["session"] == state["owner"]:
        raise FlowError("HOLD: conductor cannot act as a worker")
    for other in state["actors"]:
        if (other["session"] == row["session"] or other["dispatch"] == row["dispatch"]) and other["role"] != role:
            raise FlowError("HOLD: participant identity reused across roles")
    workflow = load_workflow()
    reason = row.get("fallback")
    if reason:
        if role not in ("design", "review") or reason not in [
                "transfer_denied", *workflow["reviewers"]["fallback"]["triggers"]]:
            raise FlowError("HOLD: unauthorized fallback")
        if reason != "transfer_denied":
            identifier(row.get("denied_dispatch"))
    spec = route(state, workflow, role, writer=workflow["critical"]["build"]["model"], fallback=bool(reason))
    if spec.get("execution") == "inline":
        raise FlowError("HOLD: use observe inline instead of starting a worker")
    if spec.get("skip") or any(row.get(k) != spec[k] for k in ("model", "effort")):
        raise FlowError("HOLD: observed role mismatch")


def begin(state, row):
    role = row["role"]
    if role not in ROLES or state.get("reconfirm") or state.get("uncertain"):
        raise FlowError("HOLD: resolve role, scope or liveness first")
    observed(state, row, role)
    live = active(state)
    if any(a["dispatch"] == row["dispatch"] or a["session"] == row["session"] for a in live):
        raise FlowError("duplicate Dispatch")
    req = requirements(state)
    if role in REVIEW.values():
        c = current(state)
        if c:
            prior = votes(state, c)
            if any(v["verdict"] == "FAIL" for v in prior.values()):
                raise FlowError("HOLD: open finding")
            if any(REVIEW[v["reviewer"]] == role and v["verdict"] == "PASS"
                   and (not v["qa"] or v["qa"]["until"] > time.time()) for v in prior.values()):
                raise FlowError("already reviewed")
        if (not c or row.get("fingerprint") != c["fingerprint"] or snapshot(state)[0] != c["fingerprint"]
                or check_status(state, c) != "CHECKS_PASSED"):
            raise FlowError("require current passing checks")
        if live and ("parallel_review" not in state["experiments"] or
                     any(a["role"] not in REVIEW.values() or a["role"] == role for a in live)):
            raise FlowError("review already active")
        row.update(candidate=c["n"], receipt=len(state["check_runs"]))
    elif role == "design":
        if live or writers(state):
            raise FlowError("HOLD: design before writing")
    else:
        if req["design"] and not any(a["role"] == "design" and a.get("released")
                                     and a["epoch"] == state["epoch"] for a in state["actors"]):
            raise FlowError("HOLD: missing design")
        if state["flags"].get("write_scopes", 1) <= len(writers(state)):
            raise FlowError("HOLD: reclassify additional writers")
        if row.get("child"):
            identifier(row["child"])
            if state["flags"].get("write_scopes", 1) < 2:
                raise FlowError("HOLD: triage child scopes first")
        if not isinstance(row.get("scope"), list) or not row["scope"]:
            raise FlowError("missing writer scope")
        scope = [scope_path(p) for p in row["scope"]]
        if any(not covered(p, state["scope"]) for p in scope):
            raise FlowError("scope not approved")
        if live and (len(live) >= load_workflow()["limits"]["max_simultaneous_workers"]
                     or any(a["role"] != "build" or not row.get("child") or not a.get("child")
                            or row["child"] == a["child"] or any(covered(p, a["scope"]) for p in scope)
                            or any(covered(p, scope) for p in a["scope"]) for a in live)):
            raise FlowError("HOLD: overlapping or active worker")
        if current(state):
            raise FlowError("HOLD: settle reviews and record a fix first")
        row["scope"] = scope
    state["actors"].append(dict(row, epoch=state["epoch"], released=False))


def cmd_observe(args):
    path, state = args.loaded
    row = json.loads(args.data)
    if not isinstance(row, dict) or set(row) - {
            "role", "dispatch", "session", "model", "effort", "approval", "scope", "child",
            "fingerprint", "fallback", "denied_dispatch", "request", "task", "evidence", "exited", "result"}:
        raise FlowError("invalid observation")
    guard(json.dumps(row))
    event_id = identifier(args.event)
    action = args.action
    signature = digest([action, row])
    for event in state["events"]:
        if event.get("id") == event_id:
            if event["digest"] != signature:
                raise FlowError("conflicting event")
            return {"duplicate": True}
    if "evidence" in row:
        identifier(row["evidence"])
    if action == "inline":
        if (set(row) != {"session", "model", "effort", "approval"} or state.get("reconfirm")
                or state.get("uncertain") or active(state) or writers(state) or current(state)
                or not state["records"].get("orca_run") or not state["records"].get("environment")
                or not valid_coverage(state)):
            raise FlowError("HOLD: verify inline inputs, checks and writer availability")
        previous = next((a for a in reversed(state["actors"]) if a.get("execution") == "inline"), None)
        expected = previous["released"] if previous else state["baseline"]["tree"]
        if snapshot(state, transient=True)[0] != expected:
            raise FlowError("HOLD: workspace changed before inline start")
        row.update(role="build", execution="inline", task="inline-build", dispatch=None,
                   scope=state["scope"], epoch=state["epoch"], released=False)
        observed(state, row, "build")
        state["actors"].append(row)
    elif action == "start":
        if not state["records"].get("orca_run"):
            raise FlowError("HOLD: record the native Run first")
        begin(state, row)
    elif action == "release":
        actor = next((a for a in active(state) if a["dispatch"] == row["dispatch"]), None)
        if not actor or actor["session"] != row["session"]:
            raise FlowError("unknown active worker")
        if actor.get("execution") == "inline" and row.get("result") != "STOPPED":
            raise FlowError("HOLD: candidate freezes and releases the inline writer")
        if actor["role"] in REVIEW.values():
            raise FlowError("use a verdict, including BLOCKED for an interrupted review")
        if row.get("result") not in ("PASS", "STOPPED") or (
                row["result"] == "STOPPED" and not state.get("reconfirm")):
            raise FlowError("HOLD: failed or incomplete handoff")
        actor["released"] = identifier(row["evidence"])
        if actor.get("execution") == "inline":
            actor["released"] = snapshot(state)[0]
    elif action == "integrated":
        if active(state) or state.get("uncertain") or not any(a.get("child") for a in writers(state)):
            raise FlowError("HOLD: settle child writers first")
        if row.get("fingerprint") != snapshot(state)[0]:
            raise FlowError("HOLD: destination changed")
        state["integration"] = {"epoch": state["epoch"], "tree": row["fingerprint"],
                                    "evidence": identifier(row["evidence"])}
    elif action == "confirm":
        if active(state) or not state.get("reconfirm"):
            raise FlowError("HOLD: release all workers before scope confirmation")
        state["reconfirm"] = False
        state["confirmation"] = identifier(row["approval"])
    elif action == "uncertain":
        state.setdefault("uncertain", {})[identifier(row["request"])] = event_id
    elif action == "settle":
        identifier(row["evidence"])
        del state["uncertain"][row["request"]]
    elif action == "fix":
        if active(state) or state.get("uncertain") or decision(state)["state"] != "FAIL":
            raise FlowError("HOLD: settle all workers and failures before fixing")
        state["rounds"] += 1
        state["epoch"] += 1
    elif action == "recover":
        if active(state) or state.get("uncertain") or row.get("exited") is not True:
            raise FlowError("HOLD: verify exit first")
        task = identifier(row["task"])
        if task in state.setdefault("recovered", {}):
            raise FlowError("HOLD: recovery exhausted")
        state["recovered"][task] = identifier(row["evidence"])
    save_run(path, state, {"event": action, "id": event_id, "digest": signature,
                           "evidence": row.get("evidence")})
    return {"recorded": action, "rounds": state["rounds"]}


def cmd_verdict(args):
    path, state = args.loaded
    c = current(state)
    role = REVIEW[args.reviewer]
    actor = next((a for a in active(state) if a["role"] == role and a["session"] == args.session
                  and a["dispatch"] == args.dispatch), None)
    if (not actor or not c or args.fingerprint != c["fingerprint"] or actor["candidate"] != c["n"]
            or actor["receipt"] != len(state["check_runs"]) or snapshot(state)[0] != args.fingerprint):
        raise FlowError("HOLD: missing independent identity or stale verdict")
    observed(state, actor, role)
    qa = None
    if args.verdict == "PASS" and args.reviewer == "primary" and requirements(state)["browser"]:
        if not args.qa or not args.qa_until or args.qa_until <= time.time():
            raise FlowError("BLOCKED: current Playwright evidence required")
        qa = {"reference": identifier(args.qa), "until": args.qa_until}
    actor["released"] = identifier(args.evidence)
    vote = dict(actor, actor=state["actors"].index(actor), reviewer=args.reviewer, verdict=args.verdict, qa=qa, at=_now())
    state["verdicts"].append(vote)
    save_run(path, state, {"event": "verdict", "reviewer": args.reviewer})
    return {"verdict": args.verdict, "fingerprint": args.fingerprint}


def decision(state):
    req = requirements(state)
    c = current(state)
    workflow = load_workflow()

    def result(status, *actions, missing=()):
        return {"state": status, "candidate": c["fingerprint"] if c else None, "next_actions": list(actions),
                    "parallel_allowed": len(actions) > 1, "blocked_reasons": list(missing),
                    "requires_judgment": status in ("HOLD", "BLOCKED", "FAIL", "INIT")}

    def launch(role):
        spec = route(state, workflow, role, writer=workflow["critical"]["build"]["model"])
        return {k: v for k, v in dict(spec, role=role).items() if k in ("role", "model", "effort", "execution")}

    for reason in ("invalid_flags", "reconfirm", "uncertain"):
        if state.get(reason):
            return result("HOLD", missing=[reason])
    if not state["tier"]:
        return result("INIT", {"command": "triage"})
    if any(a.get("execution") == "inline" for a in active(state)):
        if c:
            return result("HOLD", missing=["inline freeze mismatch"])
        return result("BUILDING", {"command": "candidate"})
    if any(a["role"] in ("build", "design") for a in active(state)):
        return result("BUILDING")
    if not c:
        if writers(state):
            if len(writers(state)) < state["flags"].get("write_scopes", 1):
                return result("TRIAGED", launch("build"))
            if (any(a.get("child") for a in writers(state))
                    and state.get("integration", {}).get("epoch") != state["epoch"]):
                return result("HOLD", missing=["verify manual integration"])
            return result("BUILDING", {"command": "candidate"})
        design = req["design"] and not any(a["role"] == "design" and a["epoch"] == state["epoch"]
                                           for a in state["actors"])
        return result("TRIAGED", launch("design" if design else "build"))
    try:
        if snapshot(state, transient=True)[0] != c["fingerprint"]:
            return result("HOLD", missing=["workspace changed after the last candidate"])
        if digest(Path(c["candidate_diff"]).read_text()) != c["diff_digest"]:
            return result("HOLD", missing=["diff changed"])
        if not writers(state):
            return result("HOLD", missing=["missing writer"])
        for actor in writers(state):
            observed(state, actor, "build")
            if actor.get("execution") == "inline" and actor["released"] != c["fingerprint"]:
                return result("HOLD", missing=["inline freeze mismatch"])
        status = check_status(state, c)
        if status == "CANDIDATE":
            return result(status, {"command": "checks"})
        reviews = votes(state, c)
        if status == "BLOCKED" and not any(v["verdict"] == "FAIL" for v in reviews.values()):
            return result(status, missing=["check receipt invalid or unavailable"])
        if active(state):
            return result("REVIEWING")
        for vote in reviews.values():
            if (vote["fingerprint"] != c["fingerprint"] or vote["role"] != REVIEW[vote["reviewer"]]
                    or not vote.get("released") or vote["actor"] >= len(state["actors"])
                    or any(vote.get(k) != v for k, v in state["actors"][vote["actor"]].items())):
                return result("HOLD", missing=["unbound verdict"])
            observed(state, vote, REVIEW[vote["reviewer"]])
        if status == "FAIL" or any(v["verdict"] == "FAIL" for v in reviews.values()):
            if state["rounds"] >= workflow["limits"]["fix_rounds"]:
                return result("HOLD", missing=["fix budget exhausted"])
            return result("FAIL", missing=["check or review failed"])
        if any(v["verdict"] == "BLOCKED" for v in reviews.values()):
            return result("BLOCKED", missing=["review blocked"])
        needed = [name for name in req["reviews"] if name not in reviews]
        if needed:
            roles = needed if "parallel_review" in state["experiments"] else needed[:1]
            return result("REVIEWING" if reviews else status, *(launch(REVIEW[r]) for r in roles),
                          missing=[r + " review" for r in needed])
        if req["browser"]:
            qa = reviews["primary"]["qa"]
            if not qa or qa["until"] <= time.time():
                return result("BLOCKED", missing=["expired QA"])
        if not valid_coverage(state):
            return result("HOLD", missing=["map each criterion to a passing check"])
        return result("ACCEPTED")
    except (FlowError, OSError, KeyError) as exc:
        return result("HOLD", missing=[str(exc)])


def cmd_status(args):
    _, state = args.loaded
    result = decision(state)
    if args.command == "accept":
        return {"run": state["run"], "tier": state["tier"], "fingerprint": result["candidate"],
                    "accepted": result["state"] == "ACCEPTED", "missing": result["blocked_reasons"] or
                    ([] if result["state"] == "ACCEPTED" else [result["state"]])}
    if args.command == "status":
        result.update({k: state[k] for k in ("run", "policy", "package_version", "owner", "tier", "records",
                                             "evidence_dir", "experiments", "rounds")})
        result.update(latest_candidate=current(state), last_events=state["events"][-5:])
    return result


PACKETS = {
    "build": """Read first: {context}
Task: {task}
Write scope: {scope}; leave all other paths untouched.
Checks to run before reporting:
{checks}
Report once with worker_done:
- changed and untracked paths
- each check command and its result (omit sensitive output)
- change notes: what changed and why, 3-6 lines, for the final summary
- files you had to read that the Context pack did not list
- remaining risks
Do not commit, push or deploy. Ask the conductor with `ask` if the scope is wrong.
""",
    "review": """Read first: {context}
Review: {diff} (fingerprint {fingerprint})
Check output: {log}
{delta}Browser: {browser}
Check correctness against each criterion, regressions in touched or called code,
whether tests prove the original criteria, and security in the changed lines.
Flag weakened assertions, skipped cases or altered fixtures that hide regressions.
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
    path, state = args.loaded
    evidence = path.parent
    context = evidence / "context.md"
    if not context.is_file():
        raise FlowError("run context first")
    values = {"context": context, "evidence": evidence, "task": args.task or state["objective"],
                  "scope": ", ".join(args.scope or []), "checks": "\n".join("- " + c for c in state["checks"]),
                  "browser": args.browser or "not applicable", "delta": ""}
    if state.get("invalid_flags") or state.get("uncertain") or state.get("reconfirm"):
        raise FlowError("HOLD: unresolved Run")
    if args.role == "build" and route(state, load_workflow(), "build")["execution"] == "inline":
        raise FlowError("inline builds need no worker packet")
    if args.role == "build" and (current(state) or not args.scope or any(not covered(scope_path(p), state["scope"]) for p in args.scope)):
        raise FlowError("approved build scope required")
    if args.role == "review":
        if args.findings and SECRET_NAME.search(args.findings):
            raise FlowError("HOLD: unsafe findings path")
        c = current(state)
        if not c or check_status(state, c) != "CHECKS_PASSED" or snapshot(state)[0] != c["fingerprint"]:
            raise FlowError("current checked candidate required")
        if args.reviewer not in requirements(state)["reviews"]:
            raise FlowError("review not required")
        if requirements(state)["browser"] and args.reviewer == "primary" and not args.browser:
            raise FlowError("browser target required")
        values.update(diff=c["candidate_diff"], fingerprint=c["fingerprint"], log=state["check_runs"][-1]["log"])
        if digest(Path(values["diff"]).read_text()) != c["diff_digest"]:
            raise FlowError("HOLD: changed diff")
        if args.findings:
            values["delta"] = "Recheck findings: " + Path(args.findings).read_text() + "\n"
            previous = next((v for v in reversed(state["verdicts"]) if v["reviewer"] == args.reviewer
                             and v["verdict"] != "BLOCKED"), None)
            if ("delta_review" in state["experiments"] and previous and args.session == previous["session"]
                    and not args.full and not state.get("confirmation")
                    and not state["flags"].get("complex_contract")
                    and not set(state["flags"].get("task_types", [])) - {"concurrency"}
                    and state["check_runs"][previous["receipt"] - 1]["environment"] == environment(state)
                    and previous["fingerprint"] != c["fingerprint"]):
                target = Path(values["diff"]).with_name(f"{args.reviewer}-{previous['candidate']}-delta.diff")
                target.write_text(safe_diff(state, previous["fingerprint"], c["fingerprint"]))
                values["diff"] = target
    text = PACKETS[args.role].format(**values)
    if args.role == "review" and args.reviewer == "second":
        text += "Focus on contracts, failure recovery, data and permission boundaries.\n"
    guard(text)
    packets = evidence / "packets"
    packets.mkdir(exist_ok=True)
    target = packets / f"{args.role}-{len(state['events'])}.md"
    target.write_text(text)
    save_run(path, state, {"event": "packet", "role": args.role, "file": target.name})
    return {"run": state["run"], "packet": str(target), "bytes": target.stat().st_size}


def _set(records, key, value):
    parts = key.split(".")
    node = records
    for part in parts[:-1]:
        node = node.setdefault(part, {})
        if not isinstance(node, dict):
            raise FlowError(f"{key} crosses a non-object record")
    node[parts[-1]] = value


def cmd_record(args):
    path, state = args.loaded
    try:
        value = json.loads(args.value)
    except json.JSONDecodeError:
        value = args.value
    if (args.key == "coverage" and state["actors"]
            and value != state["records"].get("coverage")):
        raise FlowError("HOLD: pin coverage before freeze")
    if args.key not in ("environment", "coverage", "dispatch.build", "orca_run"):
        raise FlowError("unsupported record key")
    if args.key == "orca_run" and state["records"].get("orca_run", value) != value:
        raise FlowError("HOLD: native Run already bound")
    if args.key != "coverage":
        identifier(value)
    elif not isinstance(value, list) or any(type(i) is not int for i in value):
        raise FlowError("invalid coverage")
    guard(args.key + "=" + args.value)
    _set(state["records"], args.key, value)
    save_run(path, state, {"event": "record", "key": args.key})
    return {"run": state["run"], "key": args.key, "value": value}


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--coordinator", default=os.getenv("CODING_FLOW_OWNER"))
    parser.add_argument("--repo", default=".", help="workspace (default: current directory)")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("preflight")
    p.add_argument("--source-file", action="append", default=[], help="probe edit access without altering this file")
    p = sub.add_parser("init")
    p.add_argument("--objective", required=True)
    p.add_argument("--criteria-file")
    p.add_argument("--check", action="append", required=True)
    p.add_argument("--owner", required=True)
    p.add_argument("--scope", nargs="+", required=True)
    p.add_argument("--experiment", action="append", default=[])
    p.add_argument("--trusted-local", action="store_true")
    p.add_argument("--inline-context", choices=("reusable", "long", "unknown"), default="unknown")
    p.add_argument("--conductor-model")
    p.add_argument("--conductor-effort", choices=("medium", "high", "xhigh"))
    p.add_argument("--source-file", action="append", default=[], help="exact production file eligible for S inline")
    p = sub.add_parser("observe")
    p.add_argument("--run", required=True)
    p.add_argument("--event", required=True)
    p.add_argument("--action", choices=("inline", "start", "integrated", "release", "fix", "confirm", "uncertain", "settle", "recover"), required=True)
    p.add_argument("--data", default="{}")
    p = sub.add_parser("next")
    p.add_argument("--run", required=True)
    p = sub.add_parser("triage")
    p.add_argument("--run", required=True)
    p.add_argument("--flags", required=True, help="JSON: task_types, write_scopes, browser_change, new_tests (new test files or "
                   "fixtures, not cases added to an existing test file), known_fix, "
                   "deterministic_check, design_unclear, files")
    p.add_argument("--tier", choices=["S", "M", "L"])
    p = sub.add_parser("route")
    p.add_argument("--run", required=True)
    p.add_argument("--role", required=True, choices=ROLES)
    p.add_argument("--task-type")
    p.add_argument("--writer", help="observed writer model, for second_review")
    p.add_argument("--fallback", action="store_true", help="confirmed scoped provider denial")
    p = sub.add_parser("context")
    p.add_argument("--run", required=True)
    p.add_argument("--paths", nargs="*")
    p.add_argument("--max-entries", type=int, default=0)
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
    p.add_argument("--reviewer", choices=REVIEW, default="primary")
    p.add_argument("--session")
    p.add_argument("--full", action="store_true")
    p.add_argument("--findings", help="file with previous findings, for a re-review")
    p = sub.add_parser("verdict")
    p.add_argument("--run", required=True)
    p.add_argument("--reviewer", required=True, choices=["primary", "second"])
    p.add_argument("--verdict", required=True, choices=["PASS", "FAIL", "BLOCKED"])
    p.add_argument("--dispatch", required=True)
    p.add_argument("--session", required=True)
    p.add_argument("--evidence", required=True)
    p.add_argument("--qa")
    p.add_argument("--qa-until", type=int)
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


COMMANDS = {"init": cmd_init, "preflight": cmd_preflight, "triage": cmd_triage, "route": cmd_route, "context": cmd_context,
            "candidate": cmd_candidate, "checks": cmd_checks, "packet": cmd_packet,
            "verdict": cmd_verdict, "accept": cmd_status, "next": cmd_status, "observe": cmd_observe, "record": cmd_record, "status": cmd_status}


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        if args.command not in ("init", "preflight"):
            args.loaded = path, state = load_run(args.run, args.repo)
            if args.coordinator != state["owner"]:
                raise FlowError("HOLD: verify --coordinator against the recorded owner")
        if args.command in ("init", "preflight", "next", "status", "accept", "route"):
            result = COMMANDS[args.command](args)
        else:
            lock = path.with_suffix(".lock")
            try:
                lock.touch(exist_ok=False)
            except FileExistsError as exc:
                raise FlowError("HOLD: busy Run; reconcile before retrying") from exc
            try:
                if json.loads(path.read_text()) != state:
                    raise FlowError("HOLD: concurrent change; reload")
                result = COMMANDS[args.command](args)
            finally:
                lock.unlink()
    except (KeyError, TypeError, AttributeError, IndexError):
        print(json.dumps({"error": "HOLD: invalid or incomplete evidence"}), file=sys.stderr)
        return 2
    except PermissionError:
        print(json.dumps({"error": "HOLD: storage permission denied; verify private CODING_FLOW_EVIDENCE_ROOT"}), file=sys.stderr)
        return 2
    except (FlowError, OSError, ValueError, subprocess.TimeoutExpired) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
