"""Deterministic Run state for Coding Flow policy 8.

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
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
WORKFLOW = SKILL / "workflow.yaml"
SCHEMA = 1
POLICY = 8
INSTRUCTION_FILES = ("AGENTS.md", "CLAUDE.md", ".claude/CLAUDE.md", "CONTRIBUTING.md", "README.md")
SECRET_NAME = re.compile(r"(^|/)(\.env(\..*)?|id_[a-z0-9]+|.*\.(pem|key|p12|pfx)|credentials.*|secrets?\..*)$", re.IGNORECASE)
ROLES = ("build", "design", "review", "second_review", "explore", "capture")
SUPPORT_ROLES = ("explore", "capture")


class FlowError(Exception):
    pass


def _now():
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()


def _git(repo, *args, env=None, check=True):
    result = subprocess.run(["git", "--no-optional-locks", "-C", str(repo), *args], capture_output=True, check=False, env=env, timeout=60)
    if check and result.returncode != 0:
        raise FlowError(f"git {args[0]} failed: {result.stderr.decode(errors='replace').strip()}")
    return result.stdout.decode(errors="replace")


def _git_common_dir(repo):
    repo = Path(repo).resolve()
    common = Path(_git(repo, "rev-parse", "--git-common-dir").strip())
    return str((repo / common).resolve())


def _worktree_paths(repo):
    out = _git(repo, "worktree", "list", "--porcelain", check=False)
    paths = []
    for line in out.splitlines():
        if line.startswith("worktree "):
            p = line[len("worktree "):].strip()
            try:
                paths.append(str(Path(p).resolve()))
            except OSError:
                paths.append(p)
    return paths


def _runs_root(repo):
    common = Path(_git_common_dir(repo))
    repo = Path(repo).resolve()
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
    if data.get("version") != POLICY:
        raise FlowError(f"workflow.yaml is not policy {POLICY}")
    return data


def package_version():
    match = re.search(r'^\s*version:\s*"([^"]+)"', (SKILL / "SKILL.md").read_text(), re.MULTILINE)
    return match.group(1) if match else "unknown"


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def binding(state):
    return digest([state[k] for k in ("run", "origin_run", "parent_run", "origin_tree", "repo", "owner",
                                      "profile", "agy_approval", "experiments", "baseline",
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
    if state.get("policy") == 7:
        raise FlowError("HOLD: finish Policy 7 Run with v4.1.0 and original owner/workspace; see references/legacy.md")
    if state.get("schema") != SCHEMA or state.get("policy") != POLICY:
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


def scopes_overlap(scope_a, scope_b):
    return (any(covered(p, scope_b) for p in scope_a)
            or any(covered(p, scope_a) for p in scope_b))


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


def _copy_objects(src_evidence, dst_evidence):
    src = Path(src_evidence) / "objects"
    dst = Path(dst_evidence) / "objects"
    dst.mkdir(mode=0o700, exist_ok=True)
    if not src.exists():
        return
    if src.is_symlink() or dst.is_symlink():
        raise FlowError("HOLD: unsafe snapshot storage")
    for item in src.rglob("*"):
        if item.is_symlink():
            raise FlowError("HOLD: unsafe snapshot object")
        rel = item.relative_to(src)
        target = dst / rel
        if item.is_dir():
            target.mkdir(mode=0o700, exist_ok=True)
        elif item.is_file() and not target.exists():
            target.parent.mkdir(mode=0o700, exist_ok=True)
            shutil.copy2(item, target)


def _load_parent_run(run_ref, repo, owner):
    root = _runs_root(repo)
    target_common = _git_common_dir(repo)
    path = Path(run_ref)
    if path.name != "run.json" or not path.is_file():
        path = (path if path.is_dir() else root / run_ref) / "run.json"
    if not path.is_file() and os.environ.get("CODING_FLOW_EVIDENCE_ROOT"):
        ext_base = Path(os.environ["CODING_FLOW_EVIDENCE_ROOT"])
        matches = [p for p in sorted(ext_base.glob(f"*/{run_ref}/run.json")) if p.is_file()]
        if len(matches) == 1:
            path = matches[0]
    path = path.resolve()
    valid_parent_root = (path.parent.parent == root)
    if not valid_parent_root and os.environ.get("CODING_FLOW_EVIDENCE_ROOT"):
        ext_base = Path(os.environ["CODING_FLOW_EVIDENCE_ROOT"]).resolve()
        valid_parent_root = (path.parent.parent.parent == ext_base)
    if not valid_parent_root or not path.is_file():
        raise FlowError("HOLD: unknown parent run for --continues")
    state = json.loads(path.read_text())
    if state.get("schema") != SCHEMA or state.get("policy") != POLICY:
        raise FlowError("HOLD: parent run is not Policy 8")
    parent_common = state.get("baseline", {}).get("common_dir")
    if parent_common and parent_common != target_common:
        raise FlowError("HOLD: parent run belongs to a different repository")
    expected_storage = str(path.parent.parent)
    if (state.get("package_version") != package_version()
            or state.get("workflow_sha256") != hashlib.sha256(WORKFLOW.read_bytes()).hexdigest()
            or state.get("owner") != owner
            or path != path.parent.parent / identifier(state["run"]) / "run.json"
            or Path(state["evidence_dir"]) != path.resolve().parent
            or state["baseline"].get("storage", expected_storage) != expected_storage
            or state["binding"] != binding(state)):
        raise FlowError("HOLD: parent run binding or owner drift")
    if state.get("continued_by"):
        raise FlowError(f"HOLD: parent run {state['run']} was already continued by {state['continued_by']}")
    if state.get("discarded"):
        raise FlowError(f"HOLD: parent run {state['run']} was already discarded")
    return path, state


def _sync_accepted_marker(state):
    """Record accepted_fingerprint when a Run reaches ACCEPTED; clear it on any invalidation."""
    try:
        res = decision(state)
    except Exception:
        state.pop("accepted_fingerprint", None)
        return
    if res["state"] == "ACCEPTED" and res.get("candidate"):
        try:
            if not _same_workspace_unresolved(state):
                state["accepted_fingerprint"] = res["candidate"]
                return
        except Exception:
            pass
    state.pop("accepted_fingerprint", None)


def _run_index_path(common_dir):
    return Path(common_dir).resolve() / "coding-flow" / "run-index.json"


def _index_lock_path(index_path):
    return index_path.with_suffix(".lock")


def _pid_alive(pid):
    if not isinstance(pid, int) or pid <= 0:
        return False
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def _acquire_index_lock(index_path):
    parent = index_path.parent
    if parent.is_symlink():
        raise FlowError(f"HOLD: unsafe run index directory symlink ({parent})")
    try:
        parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    except OSError as exc:
        raise FlowError(f"HOLD: cannot write run index in Git common directory ({index_path}): {exc}") from exc
    lock = _index_lock_path(index_path)
    if lock.is_symlink():
        raise FlowError(f"HOLD: unsafe run index lock symlink ({lock})")
    payload = json.dumps({"pid": os.getpid(), "host": socket.gethostname(), "created_at": _now()}) + "\n"
    for _ in range(50):
        try:
            fd = os.open(str(lock), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(payload)
            return lock
        except FileExistsError:
            time.sleep(0.02)
        except OSError as exc:
            raise FlowError(f"HOLD: cannot write run index in Git common directory ({index_path}): {exc}") from exc
    raise FlowError(
        f"HOLD: busy run index ({lock}); verify owner exit and unlock with `flow index-unlock --approval <approval-id>`"
    )


def _release_index_lock(lock):
    if lock and lock.exists():
        lock.unlink()


def _read_run_index(index_path):
    if index_path.is_symlink():
        raise FlowError(f"HOLD: unsafe run index symlink ({index_path})")
    if not index_path.exists():
        return {}
    try:
        data = json.loads(index_path.read_text(encoding="utf-8"))
        if (not isinstance(data, dict) or data.get("schema") != SCHEMA
                or not isinstance(data.get("runs"), dict)):
            raise ValueError("invalid run index schema")
        runs = {}
        for run_id, entry in data["runs"].items():
            if (not isinstance(run_id, str) or not isinstance(entry, dict)
                    or entry.get("run") != run_id
                    or entry.get("storage") not in ("git", "external")
                    or not isinstance(entry.get("evidence_dir"), str) or not entry["evidence_dir"]
                    or not isinstance(entry.get("repo"), str)
                    or entry.get("status") not in ("creating", "active", "resolved")
                    or (entry.get("origin_tree") is not None and not isinstance(entry.get("origin_tree"), str))):
                raise ValueError("invalid run index entry")
            if entry["status"] == "resolved":
                res = entry.get("resolution")
                if (not isinstance(res, dict)
                        or not isinstance(res.get("approval"), str) or not res["approval"]
                        or not isinstance(res.get("reason"), str) or not res["reason"]
                        or not isinstance(res.get("at"), str) or not res["at"]):
                    raise ValueError("invalid resolved entry")
            runs[run_id] = entry
        return runs
    except (OSError, ValueError, TypeError) as exc:
        raise FlowError(f"HOLD: corrupted or unreadable run index ({index_path})") from exc


def _write_run_index_unlocked(index_path, runs):
    payload = {"schema": SCHEMA, "runs": runs}
    try:
        with tempfile.NamedTemporaryFile(dir=index_path.parent, mode="w", encoding="utf-8", delete=False) as tmp:
            json.dump(payload, tmp, indent=2, ensure_ascii=False)
            tmp.write("\n")
        os.chmod(tmp.name, 0o600)
        os.replace(tmp.name, index_path)
    except OSError as exc:
        raise FlowError(f"HOLD: cannot write run index in Git common directory ({index_path}): {exc}") from exc


def _resolve_index_run_file(index_path, entry):
    storage = entry.get("storage")
    ev = Path(entry["evidence_dir"])
    if storage == "git":
        if ev.is_absolute() or ".." in ev.parts:
            raise FlowError(f"HOLD: corrupted run index entry for {entry.get('run')} ({index_path})")
        return index_path.parent / ev / "run.json"
    if storage == "external":
        if not ev.is_absolute():
            raise FlowError(f"HOLD: corrupted run index entry for {entry.get('run')} ({index_path})")
        return ev / "run.json"
    raise FlowError(f"HOLD: corrupted run index entry for {entry.get('run')} ({index_path})")


def _upsert_run_index(common_dir, entry):
    index_path = _run_index_path(common_dir)
    lock = _acquire_index_lock(index_path)
    try:
        runs = _read_run_index(index_path)
        runs[entry["run"]] = dict(entry)
        _write_run_index_unlocked(index_path, runs)
    finally:
        _release_index_lock(lock)


def _delete_run_index_entry(common_dir, run_id):
    index_path = _run_index_path(common_dir)
    lock = _acquire_index_lock(index_path)
    try:
        runs = _read_run_index(index_path)
        if run_id in runs:
            del runs[run_id]
            _write_run_index_unlocked(index_path, runs)
    finally:
        _release_index_lock(lock)


def _transient_tree(repo):
    with tempfile.TemporaryDirectory() as temp:
        return _snapshot_tree(repo, temp, transient=True)


def _child_run_readable(child_id, parent_id, parent_run_file, index_path, index_runs):
    if not isinstance(child_id, str) or not child_id:
        return False
    candidates = []
    if child_id in index_runs:
        entry = index_runs[child_id]
        if entry.get("status") == "resolved":
            return True
        try:
            candidates.append(_resolve_index_run_file(index_path, entry))
        except FlowError:
            pass
    sibling = parent_run_file.parent.parent / child_id / "run.json"
    if sibling not in candidates:
        candidates.append(sibling)
    for rf in candidates:
        if rf.is_symlink() or not rf.is_file():
            continue
        try:
            child_st = json.loads(rf.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if (isinstance(child_st, dict) and child_st.get("policy") == POLICY
                and child_st.get("run") == child_id and child_st.get("parent_run") == parent_id):
            return True
    return False


def _same_workspace_unresolved(state):
    return _unresolved_preserved_runs(
        state["repo"], _runs_root(state["repo"]),
        exclude_origin=state.get("origin_run") or state["run"],
        only_repo=state["repo"],
    )


def _unresolved_preserved_runs(repo, root, *, exclude_origin=None, only_repo=None):
    target_common = _git_common_dir(repo)
    index_path = _run_index_path(target_common)
    default_root = (Path(target_common) / "coding-flow" / "runs").resolve()
    root_resolved = root.resolve()
    external = os.environ.get("CODING_FLOW_EVIDENCE_ROOT")
    known_wt_hashes = {digest([wt, target_common]) for wt in _worktree_paths(repo)}
    only_repo_resolved = str(Path(only_repo).resolve()) if only_repo else None

    run_files = {}
    indexed_labels = {}
    belongs_by_index = set()
    resolved_run_ids = set()
    resolved_paths = set()
    index_runs = _read_run_index(index_path)
    for run_id, entry in index_runs.items():
        if only_repo_resolved is not None:
            try:
                entry_repo = str(Path(entry["repo"]).resolve())
            except OSError:
                entry_repo = entry["repo"]
            if entry_repo != only_repo_resolved:
                continue
        rf = _resolve_index_run_file(index_path, entry)
        if entry["status"] == "resolved":
            resolved_run_ids.add(run_id)
            try:
                resolved_paths.add(rf.resolve())
            except OSError:
                pass
            continue
        if entry["status"] == "creating":
            if rf.is_symlink() or not rf.is_file():
                raise FlowError(
                    f"HOLD: incomplete Run {run_id} in creating state ({rf}); "
                    f"resolve with `flow index-resolve --run {run_id} --resolve-approval <approval-id>`"
                )
        if rf.is_symlink() or not rf.is_file():
            raise FlowError(
                f"HOLD: unreadable or corrupted Run file {run_id} ({rf}); "
                f"resolve with `flow index-resolve --run {run_id} --resolve-approval <approval-id>`"
            )
        resolved = rf.resolve()
        run_files[resolved] = True
        indexed_labels[resolved] = run_id
        belongs_by_index.add(resolved)

    for search_root in (default_root, root_resolved):
        if search_root.is_dir():
            for rf in sorted(search_root.glob("*/run.json")):
                resolved = rf.resolve()
                if resolved in resolved_paths or rf.parent.name in resolved_run_ids:
                    continue
                run_files[resolved] = True
    if external is not None:
        ext_base = Path(external).resolve()
        if ext_base.is_dir():
            for rf in sorted(ext_base.glob("*/*/run.json")):
                resolved = rf.resolve()
                if resolved in resolved_paths:
                    continue
                belongs = resolved.parent.parent == root_resolved or resolved.parent.parent.name in known_wt_hashes
                run_files[resolved] = run_files.get(resolved, False) or belongs

    blocking = []
    for run_file in sorted(run_files):
        belongs_by_dir = run_files[run_file]
        try:
            st = json.loads(run_file.read_text())
            if not isinstance(st, dict):
                raise ValueError("Run file is not a JSON object")
        except (OSError, ValueError) as exc:
            must_hold = belongs_by_dir if only_repo_resolved is None else (
                run_file in belongs_by_index or (external is not None and run_file.parent.parent == root_resolved)
            )
            if must_hold:
                label = indexed_labels.get(run_file) or run_file.parent.name
                raise FlowError(
                    f"HOLD: unreadable or corrupted Run file {label} ({run_file}); "
                    f"resolve with `flow index-resolve --run {label} --resolve-approval <approval-id>`"
                ) from exc
            continue
        if st.get("policy") != POLICY:
            continue
        if only_repo_resolved is not None:
            st_repo = st.get("repo")
            if not isinstance(st_repo, str):
                continue
            try:
                st_repo_resolved = str(Path(st_repo).resolve())
            except OSError:
                st_repo_resolved = st_repo
            if st_repo_resolved != only_repo_resolved:
                continue
        if run_file not in belongs_by_index and run_file.parent.parent != default_root:
            run_common = (st.get("baseline") or {}).get("common_dir")
            if run_common is None:
                if belongs_by_dir:
                    run_common = target_common
                elif isinstance(st.get("repo"), str) and Path(st["repo"]).is_dir():
                    try:
                        run_common = _git_common_dir(st["repo"])
                    except Exception:
                        run_common = None
            if run_common != target_common:
                continue
        run_label = st.get("run") or indexed_labels.get(run_file) or run_file.parent.name
        run_origin = st.get("origin_run") or run_label
        if exclude_origin and run_origin == exclude_origin:
            continue
        try:
            if st.get("discarded"):
                continue
            if st.get("continued_by"):
                if _child_run_readable(st["continued_by"], run_label, run_file, index_path, index_runs):
                    continue
            has_pending_build = any(d.get("role") == "build" for d in pending_intents(st))
            has_writes = bool(cumulative_writers(st)) or bool(st.get("preserved")) or has_pending_build
            if not has_writes:
                continue
            c = current(st)
            if (st.get("accepted_fingerprint") and c and st["accepted_fingerprint"] == c["fingerprint"]
                    and not st.get("hold_reason") and not st.get("reconfirm") and not st.get("uncertain")
                    and not active(st) and not pending_intents(st)):
                continue
            run_repo = st.get("repo")
            if not isinstance(run_repo, str) or not Path(run_repo).is_dir():
                raise FlowError(f"HOLD: unresolved Run {run_label} workspace missing ({run_repo})")
            if decision(st)["state"] == "ACCEPTED":
                continue
        except FlowError:
            raise
        except Exception as exc:
            raise FlowError(f"HOLD: cannot verify Run {run_label} ({run_file}): {exc}") from exc
        blocking.append(run_label)
    return blocking


def cmd_index_unlock(args):
    if not args.approval:
        raise FlowError("HOLD: index-unlock requires --approval <approval-id>")
    approval = identifier(args.approval)
    repo = Path(args.repo).resolve()
    common_dir = _git_common_dir(repo)
    index_path = _run_index_path(common_dir)
    lock = _index_lock_path(index_path)
    if lock.is_symlink():
        raise FlowError(f"HOLD: unsafe run index lock symlink ({lock})")
    if not lock.exists():
        raise FlowError("no run index lock to unlock")
    try:
        meta = json.loads(lock.read_text(encoding="utf-8"))
        if (not isinstance(meta, dict) or not isinstance(meta.get("pid"), int)
                or meta["pid"] <= 0 or not isinstance(meta.get("host"), str) or not meta["host"]):
            raise ValueError("missing lock owner metadata")
    except (OSError, ValueError) as exc:
        raise FlowError(f"HOLD: cannot verify run index lock owner ({lock})") from exc
    cur_host = socket.gethostname()
    if meta["host"] != cur_host:
        raise FlowError(f"HOLD: run index lock belongs to another host ({meta['host']}); cannot verify owner process")
    if _pid_alive(meta["pid"]):
        raise FlowError(f"HOLD: run index lock owner process {meta['pid']} is still alive on {cur_host}")
    lock.unlink()
    return {
        "unlocked": True,
        "lock": str(lock),
        "approval": approval,
        "stale_pid": meta["pid"],
        "host": meta["host"],
        "created_at": meta.get("created_at"),
    }


def cmd_index_resolve(args):
    if not args.resolve_approval:
        raise FlowError("HOLD: index-resolve requires --resolve-approval <approval-id>")
    run_id = identifier(args.run)
    approval = identifier(args.resolve_approval)
    reason = (args.reason or "manual_index_resolve").strip()
    if not reason:
        raise FlowError("reason must be non-empty")
    guard(reason)
    repo = Path(args.repo).resolve()
    common_dir = _git_common_dir(repo)
    index_path = _run_index_path(common_dir)
    lock = _acquire_index_lock(index_path)
    try:
        runs = _read_run_index(index_path)
        entry = runs.get(run_id)
        if not entry:
            raise FlowError(f"unknown indexed run {run_id}")
        if entry["status"] == "resolved":
            raise FlowError(f"run {run_id} is already resolved in run index")
        rf = _resolve_index_run_file(index_path, entry)
        if entry["status"] == "active" and not rf.is_symlink() and rf.is_file():
            readable = False
            try:
                st = json.loads(rf.read_text(encoding="utf-8"))
                if (isinstance(st, dict) and st.get("policy") == POLICY
                        and isinstance(st.get("repo"), str) and Path(st["repo"]).is_dir()):
                    decision(st)
                    readable = True
            except Exception:
                readable = False
            if readable:
                raise FlowError(
                    f"HOLD: run {run_id} is readable; use --continues or observe discard instead of index-resolve"
                )
        entry_repo = entry.get("repo")
        origin_tree = entry.get("origin_tree")
        warning = None
        if isinstance(entry_repo, str) and Path(entry_repo).is_dir() and isinstance(origin_tree, str) and origin_tree:
            cur_tree = _transient_tree(entry_repo)
            if cur_tree != origin_tree:
                raise FlowError(
                    f"HOLD: workspace {entry_repo} differs from recorded origin_tree; "
                    "continue via --continues or restore origin_tree to discard before index-resolve"
                )
            preserved_check = "verified_origin_tree"
        else:
            preserved_check = "unverifiable"
            warning = "보존 변경을 확인할 수 없음"
        resolution = {
            "approval": approval,
            "reason": reason,
            "at": _now(),
            "preserved_check": preserved_check,
        }
        if warning:
            resolution["warning"] = warning
        entry["status"] = "resolved"
        entry["resolution"] = resolution
        runs[run_id] = entry
        _write_run_index_unlocked(index_path, runs)
        result = {
            "resolved": True,
            "run": run_id,
            "approval": approval,
            "reason": reason,
            "status": "resolved",
            "preserved_check": preserved_check,
        }
        if warning:
            result["warning"] = warning
        return result
    finally:
        _release_index_lock(lock)


def cmd_init(args):
    repo = Path(args.repo).resolve()
    workflow = load_workflow()
    if Path(_git(repo, "rev-parse", "--show-toplevel").strip()).resolve() != repo:
        raise FlowError("HOLD: use a Git repository root")
    if bool(args.continues) != bool(args.continue_approval):
        raise FlowError("HOLD: --continues requires --continue-approval")
    owner = identifier(args.owner)
    experiments = sorted(set(args.experiment))
    if set(experiments) - set(workflow["experiments"]):
        raise FlowError("unsupported experiment")
    profile = args.profile
    if profile not in workflow["profiles"]:
        raise FlowError("unsupported profile")
    if profile == "economy" and experiments:
        raise FlowError("HOLD: economy profile cannot combine with experiments")
    agy_approval = identifier(args.agy_approval) if args.agy_approval is not None else None
    if args.criteria_file and SECRET_NAME.search(args.criteria_file):
        raise FlowError("HOLD: unsafe criteria path")
    criteria = Path(args.criteria_file).read_text() if args.criteria_file else args.objective
    criteria = [line.strip() for line in criteria.splitlines() if line.strip()]
    if not criteria or not all(c.strip() for c in args.check):
        raise FlowError("criteria and checks required")
    guard("\n".join([args.objective, *criteria, *args.check]))
    scope = [scope_path(p) for p in args.scope]
    root = _runs_root(repo)
    root.mkdir(parents=True, exist_ok=True, mode=0o700)

    parent_path = None
    parent_lock = None
    parent = None
    continue_approval = None
    common_dir = _git_common_dir(repo)
    index_path = _run_index_path(common_dir)
    storage_kind = "git" if os.environ.get("CODING_FLOW_EVIDENCE_ROOT") is None else "external"
    if args.continues:
        continue_approval = identifier(args.continue_approval)
        parent_path, parent_preview = _load_parent_run(args.continues, repo, owner)
        parent_origin = parent_preview.get("origin_run") or parent_preview["run"]
        unresolved = _unresolved_preserved_runs(repo, root, exclude_origin=parent_origin)
        if unresolved:
            raise FlowError(f"HOLD: unresolved writes from {unresolved[0]} require --continues and --continue-approval, or verified discard")
        parent_lock = parent_path.with_suffix(".lock")
        try:
            parent_lock.touch(exist_ok=False)
        except FileExistsError as exc:
            raise FlowError("HOLD: busy parent run; reconcile before continuing") from exc
    else:
        unresolved = _unresolved_preserved_runs(repo, root)
        if unresolved:
            raise FlowError(f"HOLD: unresolved writes from {unresolved[0]} require --continues and --continue-approval, or verified discard")
        inherited_writers = []

    run_id = dt.datetime.now(dt.timezone.utc).strftime("cf-%Y%m%d-%H%M%S-") + secrets.token_hex(3)
    evidence = root / run_id
    ev_index_field = f"runs/{run_id}" if storage_kind == "git" else str(evidence.resolve())
    evidence_created = False
    index_recorded = False
    parent_updated = False
    parent_original_bytes = None
    try:
        if parent_path:
            _, parent = _load_parent_run(parent_path, repo, owner)
            if active(parent) or pending_intents(parent) or parent.get("uncertain"):
                raise FlowError("HOLD: settle active workers and pending intents in parent run before continuing")
            inherited_writers = cumulative_writers(parent)
            if has_agy_writer(inherited_writers, workflow) and experiments:
                raise FlowError("HOLD: cannot combine AGY write history with experiments")
            parent_original_bytes = parent_path.read_bytes()
            pre_origin_tree = parent.get("origin_tree") or parent["baseline"]["tree"]
        else:
            pre_origin_tree = _transient_tree(repo)
        # K4: record 'creating' in the single common-dir run index BEFORE creating Run files
        _upsert_run_index(common_dir, {
            "run": run_id,
            "storage": storage_kind,
            "evidence_dir": ev_index_field,
            "repo": str(repo),
            "origin_tree": pre_origin_tree,
            "status": "creating",
        })
        index_recorded = True
        evidence.mkdir(mode=0o700)
        evidence_created = True
        if parent:
            _copy_objects(parent["evidence_dir"], evidence)
        baseline = {"git": True, "head": _git(repo, "rev-parse", "HEAD").strip(),
                    "branch": _git(repo, "branch", "--show-current").strip(),
                    "index": index_id(repo), "dirty": dirty(repo),
                    "storage": str(root), "common_dir": _git_common_dir(repo)}
        baseline["tree"] = _snapshot_tree(repo, evidence)
        if parent:
            origin_run = parent.get("origin_run") or parent["run"]
            origin_tree = parent.get("origin_tree") or parent["baseline"]["tree"]
            origin_dirty = list(parent.get("origin_dirty", parent["baseline"]["dirty"]))
            obj_type = _git(repo, "cat-file", "-t", origin_tree, env=_object_env(repo, evidence)).strip()
            if obj_type != "tree":
                raise FlowError("HOLD: cannot verify parent origin_tree")
            prior_files = _git(repo, "diff", "--no-renames", "--name-only", "-z", origin_tree, baseline["tree"],
                               env=_object_env(repo, evidence)).split("\0")[:-1]
            if any(not covered(f, scope) and f not in origin_dirty for f in prior_files):
                raise FlowError("HOLD: new Run scope must cover inherited changes from origin_tree")
            open_findings = list(parent.get("open_findings", []))
            if parent.get("candidates"):
                last_c = parent["candidates"][-1]
                for v in votes(parent, last_c).values():
                    if v.get("verdict") == "FAIL":
                        item = {"candidate": last_c["n"], "fingerprint": last_c["fingerprint"],
                                "reviewer": v["reviewer"], "evidence": v.get("released")}
                        if item not in open_findings:
                            open_findings.append(item)
            recovery_counts = dict(parent.get("recovery_counts", {}))
            recovered = dict(parent.get("recovered", {}))
            denied_tasks = {k: list(v) for k, v in parent.get("denied_tasks", {}).items()}
            scope_bindings = [dict(b, scope=list(b["scope"])) for b in parent.get("scope_bindings", [])]
            rounds = parent.get("rounds", 0)
            tier = parent.get("tier")
            flags = dict(parent.get("flags", {}))
            preserved = bool(parent.get("preserved") or prior_files or inherited_writers)
        else:
            origin_run = run_id
            origin_tree = baseline["tree"]
            origin_dirty = list(baseline["dirty"])
            open_findings = []
            recovery_counts = {}
            recovered = {}
            denied_tasks = {}
            scope_bindings = []
            rounds = 0
            tier = None
            flags = {}
            preserved = False

        state = {"schema": SCHEMA, "policy": POLICY, "mode": workflow["mode"], "owner": owner,
                 "package_version": package_version(), "profile": profile, "agy_approval": agy_approval,
                 "agy_revoked": False, "experiments": experiments,
                 "workflow_sha256": hashlib.sha256(WORKFLOW.read_bytes()).hexdigest(),
                 "run": run_id, "origin_run": origin_run, "parent_run": parent["run"] if parent else None,
                 "continue_approval": continue_approval, "origin_tree": origin_tree,
                 "origin_dirty": origin_dirty, "created_at": _now(), "repo": str(repo),
                 "evidence_dir": str(evidence), "objective": args.objective, "criteria": criteria,
                 "checks": args.check, "scope": scope, "baseline": baseline,
                 "tier": tier, "flags": flags, "candidates": [], "records": {}, "events": [], "actors": [],
                 "inherited_writers": inherited_writers, "decisions": {}, "quota": [],
                 "scope_bindings": scope_bindings,
                 "recovery_counts": recovery_counts, "recovered": recovered,
                 "denied_tasks": denied_tasks, "confirmed_findings": [], "support_reports": [],
                 "open_findings": open_findings, "verdicts": [], "check_runs": [],
                 "rounds": rounds, "epoch": 0, "preserved": preserved}
        state["inline"] = {"trusted": args.trusted_local, "context": args.inline_context,
                           "model": identifier(args.conductor_model) if args.conductor_model else None,
                           "effort": args.conductor_effort,
                           "sources": [scope_path(p) for p in args.source_file]}
        state["binding"] = binding(state)
        save_run(evidence / "run.json", state, _event_fields(
            state, event="init", outcome="continued" if parent else "created"))
        # K4: promote run index entry to 'active' after run.json is persisted
        _upsert_run_index(common_dir, {
            "run": run_id,
            "storage": storage_kind,
            "evidence_dir": ev_index_field,
            "repo": str(repo),
            "origin_tree": origin_tree,
            "status": "active",
        })
        # K1: update parent continued_by LAST, only after child run.json and active index succeed
        if parent and parent_path:
            parent["continued_by"] = run_id
            parent_updated = True
            save_run(parent_path, parent, _event_fields(parent, event="continued", outcome=run_id))
    except BaseException as orig_exc:
        rollback_errors = []
        if parent_updated and parent_path and parent_original_bytes is not None:
            try:
                with tempfile.NamedTemporaryFile(dir=parent_path.parent, mode="wb", delete=False) as tmp:
                    tmp.write(parent_original_bytes)
                os.replace(tmp.name, parent_path)
            except Exception as rb_exc:
                rollback_errors.append(f"restore parent {parent['run']}: {rb_exc}")
        if evidence_created:
            try:
                if evidence.exists():
                    shutil.rmtree(evidence)
            except Exception as rb_exc:
                rollback_errors.append(f"remove child evidence {evidence}: {rb_exc}")
        if index_recorded:
            try:
                _delete_run_index_entry(common_dir, run_id)
            except Exception as rb_exc:
                rollback_errors.append(f"remove run index entry {run_id}: {rb_exc}")
        if rollback_errors:
            parent_note = f" (parent {parent['run']})" if parent else ""
            raise FlowError(
                f"HOLD: failed to roll back failed init {run_id}{parent_note}; "
                f"remaining issues: {'; '.join(rollback_errors)}; original error: {orig_exc}"
            ) from orig_exc
        raise
    finally:
        if parent_lock and parent_lock.exists():
            parent_lock.unlink()
    return {"run": run_id, "origin_run": origin_run, "parent_run": state["parent_run"],
            "evidence_dir": str(evidence), "baseline": baseline,
            "profile": profile, "agy_approval": agy_approval}


BOOL_FLAGS = {"browser_change", "new_tests", "design_unclear", "known_fix", "deterministic_check",
              "complex_contract", "complex_logic", "unknown_cause", "verification_gap", "feature",
              "local_search_narrowed"}
EXACT_BOOL_FLAGS = {"known_fix", "deterministic_check", "local_search_narrowed"}
COUNTS = {"files", "write_scopes"}


def merge_flags(old, new, workflow):
    if not isinstance(new, dict) or set(new) - BOOL_FLAGS - COUNTS - {"task_types", "expected_files"}:
        raise FlowError("unknown flags")
    flags = old.copy()
    for key, value in new.items():
        if key in BOOL_FLAGS:
            if type(value) is not bool:
                raise FlowError("expected boolean")
            if key in EXACT_BOOL_FLAGS:
                flags[key] = value
            else:
                flags[key] = value or old.get(key, False)
        elif key in COUNTS:
            if type(value) is not int or value < 1:
                raise FlowError("expected positive count")
            flags[key] = max(value, old.get(key, 1))
        elif key == "expected_files":
            if not isinstance(value, list) or not all(isinstance(p, str) for p in value):
                raise FlowError("expected list of repository-relative file paths")
            flags[key] = [scope_path(p) for p in value]
        else:
            if not isinstance(value, list) or any(t not in workflow["critical_types"] for t in value):
                raise FlowError("unknown critical type")
            flags[key] = sorted(set(old.get(key, [])) | set(value))
    return flags


def agy_approved(state):
    return bool(state.get("agy_approval")) and not state.get("agy_revoked")


def cumulative_writers(state):
    inherited = list(state.get("inherited_writers", []))
    local = [a for a in state.get("actors", []) if a.get("role") == "build" and a.get("wrote") is not False]
    return inherited + local


def has_agy_writer(writers_list, workflow):
    models = workflow.get("models", {})
    return any(
        w.get("agent") == "antigravity"
        or models.get(w.get("model"), {}).get("family") == "gemini"
        or str(w.get("model", "")).startswith("gemini-")
        for w in writers_list
    )


def hydrogen_precheck_reason(state, expected_files=None):
    if state.get("profile") != "economy" or not agy_approved(state):
        return None
    if any(CHECK_PATH.search(p) for p in state.get("scope", [])):
        return "scope_matches_needs_review"
    files = expected_files if expected_files is not None else state.get("flags", {}).get("expected_files")
    if files is not None:
        if not files:
            return "expected_files_unspecified"
        if len(files) > 3:
            return "expected_files_exceeds_3"
        if any(CHECK_PATH.search(f) for f in files):
            return "expected_files_matches_needs_review"
        return None
    scope = state.get("scope", [])
    if not scope or len(scope) > 3:
        return "expected_files_unspecified"
    repo = Path(state["repo"])
    if all((repo / p).is_file() and not (repo / p).is_dir() for p in scope):
        return None
    return "expected_files_unspecified"


def requirements(state):
    flags = state["flags"]
    critical = bool(flags.get("task_types"))
    design = bool(flags.get("design_unclear"))
    if critical or design or flags.get("complex_contract") or flags.get("write_scopes", 1) > 1:
        tier = "L"
    elif (flags.get("known_fix") and flags.get("deterministic_check")
          and flags.get("files", 4) <= 3 and flags.get("write_scopes") == 1
          and not any(flags.get(k) for k in BOOL_FLAGS - EXACT_BOOL_FLAGS)):
        tier = "S"
    else:
        tier = "M"
    tier = max(tier, state["tier"] or "S", key="SML".index)
    agy_wrote = has_agy_writer(cumulative_writers(state), load_workflow())
    if critical:
        reviews = ["primary", "second"]
    elif tier == "S" and not agy_wrote:
        reviews = []
    else:
        reviews = ["primary"]
    return {"tier": tier, "critical": critical, "design": design, "browser": bool(flags.get("browser_change")),
            "agy_written": agy_wrote, "reviews": reviews}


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
    state.pop("accepted_fingerprint", None)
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


def active_quota_blocks(state):
    return [q for q in state.get("quota", []) if not q.get("cleared")]


def quota_exclusion_reason(state, workflow, spec):
    info = workflow["models"].get(spec["model"], {})
    provider = info.get("provider")
    pool = info.get("pool")
    for block in active_quota_blocks(state):
        scope = block["quota_scope"]
        if scope == "global":
            return f"quota:global:{block['reason']}"
        if scope == "model" and block.get("model") == spec["model"]:
            return f"quota:model:{block['reason']}"
        if scope == "pool" and block.get("pool") == pool:
            return f"quota:pool:{block['reason']}"
        if scope in ("provider", "unknown") and block.get("provider") == provider:
            return f"quota:{scope}:{block['reason']}"
    return None


def conductor_quota_blocks(state, workflow):
    conductor_spec = workflow["conductor"]
    reason = quota_exclusion_reason(state, workflow, conductor_spec)
    return [reason] if reason else []


def _candidate_entry(spec, status, reason=None):
    entry = {"agent": spec["agent"], "model": spec["model"], "effort": spec["effort"], "status": status}
    if reason:
        entry["reason"] = reason
    return entry


def _evaluate_review(state, workflow, req, *, extra_writers=(), reviewer="primary", fallback=False, denied_models=()):
    all_writers = [*cumulative_writers(state), *extra_writers]
    agy_wrote = has_agy_writer(all_writers, workflow)
    w_models = {w["model"] for w in all_writers if w.get("model")}
    w_providers = {workflow["models"][m]["provider"] for m in w_models if m in workflow["models"]}

    if reviewer == "second":
        if not req["critical"]:
            return {"skip": True, "reason": "second_review_not_required", "candidates": [], "excluded": []}
        pool = workflow["routing"]["review"]["critical_second"]
    else:
        if not req["critical"] and req["tier"] == "S" and not agy_wrote:
            return {"skip": True, "reason": "s_review_not_required", "candidates": [], "excluded": []}
        if req["critical"]:
            pool = workflow["routing"]["review"]["critical_primary"]
        elif req["browser"]:
            pool = workflow["routing"]["review"]["ui"]
        elif req["tier"] == "S" and agy_wrote:
            pool = workflow["routing"]["review"]["agy_s"]
        else:
            pool = workflow["routing"]["review"]["ordinary"]

    candidates = []
    excluded = []
    if reviewer == "primary" and not req["critical"]:
        neon = workflow["routing"]["review"]["ordinary"][0]
        if req["browser"]:
            excluded.append(_candidate_entry(neon, "excluded", "ui_requires_playwright_qa"))
            candidates.append(_candidate_entry(neon, "excluded", "ui_requires_playwright_qa"))
        elif req["tier"] == "S" and agy_wrote:
            excluded.append(_candidate_entry(neon, "excluded", "agy_writer_excludes_gemini"))
            candidates.append(_candidate_entry(neon, "excluded", "agy_writer_excludes_gemini"))

    selected = None
    for spec in pool:
        reason = None
        if spec["agent"] == "antigravity" and not agy_approved(state):
            reason = "agy_revoked" if state.get("agy_revoked") else "agy_unapproved"
        elif agy_wrote and (spec["agent"] == "antigravity" or workflow["models"][spec["model"]]["family"] == "gemini"):
            reason = "agy_writer_excludes_gemini"
        elif spec["model"] in w_models:
            reason = "same_model_as_writer"
        elif spec["model"] in denied_models:
            reason = "denied_for_logical_task"
        else:
            q_reason = quota_exclusion_reason(state, workflow, spec)
            if q_reason:
                reason = q_reason
            elif fallback and reviewer == "primary" and not req["critical"] and spec["model"] != "gpt-6.3-astra":
                reason = "explicit_fallback_requested"

        if reason:
            entry = _candidate_entry(spec, "excluded", reason)
            candidates.append(entry)
            excluded.append(entry)
        elif selected is None:
            selected = spec
            candidates.append(_candidate_entry(spec, "selected"))
        else:
            candidates.append(_candidate_entry(spec, "eligible"))

    if not selected:
        return {"selected": None, "candidates": candidates, "excluded": excluded}

    launched = _launch(selected, workflow)
    reduced = workflow["models"][selected["model"]]["provider"] in w_providers
    return {**launched, "selected": launched, "candidates": candidates, "excluded": excluded,
            "reduced_independence": reduced, "qa_required": bool(req["browser"] and reviewer == "primary")}


def _evaluate_design(state, workflow, req, *, fallback=False, denied_models=()):
    if not req["design"]:
        return {"skip": True, "reason": "design_not_required", "candidates": [], "excluded": []}
    pool = workflow["routing"]["design"]["critical" if req["critical"] else "L"]
    candidates = []
    excluded = []
    selected = None
    for spec in pool:
        reason = "denied_for_logical_task" if spec["model"] in denied_models else quota_exclusion_reason(state, workflow, spec)
        if not reason and fallback and not req["critical"] and spec["model"] != "gpt-6.3-astra":
            reason = "explicit_fallback_requested"
        if reason:
            entry = _candidate_entry(spec, "excluded", reason)
            candidates.append(entry)
            excluded.append(entry)
        elif selected is None:
            selected = spec
            candidates.append(_candidate_entry(spec, "selected"))
        else:
            candidates.append(_candidate_entry(spec, "eligible"))
    if not selected:
        return {"selected": None, "candidates": candidates, "excluded": excluded}
    launched = _launch(selected, workflow)
    return {**launched, "selected": launched, "candidates": candidates, "excluded": excluded}


def _evaluate_support(state, workflow, req, *, requested_role="support"):
    if req["critical"]:
        return {"skip": True, "reason": "not_allowed_for_critical", "candidates": [], "excluded": []}
    if req["tier"] == "S":
        return {"skip": True, "reason": "not_allowed_for_s", "candidates": [], "excluded": []}
    if has_agy_writer(cumulative_writers(state), workflow):
        return {"skip": True, "reason": "agy_writer_disables_support", "candidates": [], "excluded": []}
    used = [a for a in state.get("actors", []) if a.get("role") in SUPPORT_ROLES]
    if used:
        return {"skip": True, "reason": "support_already_used", "candidates": [], "excluded": []}

    capture_eligible = bool(req["browser"])
    explore_eligible = (
        not req["browser"]
        and bool(state["flags"].get("unknown_cause"))
        and state["flags"].get("local_search_narrowed") is False
        and not writers(state)
        and not any(a.get("role") == "build" and a.get("epoch") == state["epoch"] for a in state.get("actors", []))
    )

    if requested_role == "capture":
        if not capture_eligible:
            return {"skip": True, "reason": "capture_requires_browser_change", "candidates": [], "excluded": []}
        target_role = "capture"
    elif requested_role == "explore":
        if capture_eligible:
            return {"skip": True, "reason": "capture_prioritized_over_explore", "candidates": [], "excluded": []}
        if not explore_eligible:
            reason = "explore_only_before_build" if writers(state) else "explore_requires_unknown_cause_and_unnarrowed_local_search"
            return {"skip": True, "reason": reason, "candidates": [], "excluded": []}
        target_role = "explore"
    else:
        if capture_eligible:
            target_role = "capture"
        elif explore_eligible:
            target_role = "explore"
        else:
            return {"skip": True, "reason": "no_applicable_optional_support", "candidates": [], "excluded": []}

    pool = (workflow["routing"]["support"]["capture"][req["tier"]]
            if target_role == "capture" else workflow["routing"]["support"]["explore"])
    candidates = []
    excluded = []
    selected = None
    for spec in pool:
        reason = None
        if spec["agent"] == "antigravity" and not agy_approved(state):
            reason = "agy_revoked" if state.get("agy_revoked") else "agy_unapproved"
        else:
            reason = quota_exclusion_reason(state, workflow, spec)
        if reason:
            entry = _candidate_entry(spec, "excluded", reason)
            candidates.append(entry)
            excluded.append(entry)
        elif selected is None:
            selected = spec
            candidates.append(_candidate_entry(spec, "selected"))
        else:
            candidates.append(_candidate_entry(spec, "eligible"))
    if not selected:
        return {"skip": True, "reason": f"{target_role}_unavailable", "support_role": target_role,
                "candidates": candidates, "excluded": excluded}
    launched = _launch(selected, workflow)
    return {**launched, "support_role": target_role, "selected": launched,
            "candidates": candidates, "excluded": excluded}


def route(state, workflow, role, task_type=None, writer=None, fallback=False, expected_files=None, denied_models=()):
    if not state["tier"] or state.get("invalid_flags"):
        raise FlowError("HOLD: run triage first")
    c_blocks = conductor_quota_blocks(state, workflow)
    if c_blocks:
        raise FlowError(f"HOLD: conductor quota blocked ({c_blocks[0]})")
    req = requirements(state)
    tier = req["tier"]
    if task_type in workflow["critical_types"] and task_type not in state["flags"].get("task_types", []):
        raise FlowError("HOLD: add this risk through triage first")

    if role in ("support", "explore", "capture"):
        return _evaluate_support(state, workflow, req, requested_role=role)

    if role == "build":
        effective_tier = tier
        pre_escalated = False
        escalation_reason = None
        if not req["critical"] and effective_tier == "S":
            escalation_reason = hydrogen_precheck_reason(state, expected_files=expected_files)
            if escalation_reason:
                effective_tier = "M"
                pre_escalated = True
        eff_req = dict(req, tier=effective_tier)
        if req["critical"]:
            pool = workflow["routing"]["build"]["critical"]
        elif "astra_build" in state["experiments"]:
            high = effective_tier == "L" or any(state["flags"].get(k) for k in ("unknown_cause", "complex_logic"))
            pool = [dict(workflow["astra_build"], effort="high" if high else "medium")]
        else:
            pool = workflow["routing"]["build"][state.get("profile", "standard")][effective_tier]

        candidates = []
        excluded = []
        selected = None
        paired_review = None
        for spec in pool:
            reason = None
            if spec["agent"] == "antigravity" and not agy_approved(state):
                reason = "agy_revoked" if state.get("agy_revoked") else "agy_unapproved"
            elif spec["model"] in denied_models:
                reason = "denied_for_logical_task"
            else:
                reason = quota_exclusion_reason(state, workflow, spec)

            pair = None
            if not reason:
                primary = _evaluate_review(state, workflow, eff_req, extra_writers=[spec], reviewer="primary")
                if not primary.get("skip") and not primary.get("selected"):
                    reason = "no_eligible_reviewer_pair"
                elif eff_req["critical"]:
                    second = _evaluate_review(state, workflow, eff_req, extra_writers=[spec], reviewer="second")
                    if not second.get("selected"):
                        reason = "critical_opus_blocked"
                    elif eff_req["design"]:
                        des = _evaluate_design(state, workflow, eff_req)
                        if not des.get("selected"):
                            reason = "critical_design_opus_blocked"
                    if not reason:
                        pair = {"primary": primary["selected"], "second": second["selected"]}
                elif not primary.get("skip"):
                    pair = {"primary": primary["selected"], "reduced_independence": primary.get("reduced_independence", False)}

            if reason:
                entry = _candidate_entry(spec, "excluded", reason)
                candidates.append(entry)
                excluded.append(entry)
            elif selected is None:
                selected = spec
                paired_review = pair
                candidates.append(_candidate_entry(spec, "selected"))
            else:
                candidates.append(_candidate_entry(spec, "eligible"))

        if not selected:
            raise FlowError("HOLD: no eligible build and required reviewer pair")
        inline_why = inline_reason(state, workflow, effective_tier, selected)
        if inline_why:
            launched = _launch(selected, workflow)
            return {**launched, "execution": "delegated", "reason": inline_why,
                    "selected": launched, "candidates": candidates, "excluded": excluded,
                    "paired_review": paired_review, "effective_tier": effective_tier,
                    "pre_escalated": pre_escalated, "escalation_reason": escalation_reason}
        inline_spec = {"agent": selected["agent"], "execution": "inline",
                       "model": selected["model"], "effort": state["inline"]["effort"]}
        return {**inline_spec, "reason": "trusted single scope, matching Astra and reusable context",
                "selected": inline_spec, "candidates": candidates, "excluded": excluded,
                "paired_review": paired_review, "effective_tier": effective_tier,
                "pre_escalated": pre_escalated, "escalation_reason": escalation_reason}

    if role == "design":
        if fallback and req["critical"]:
            raise FlowError("HOLD: Critical design requires Opus without fallback")
        res = _evaluate_design(state, workflow, req, fallback=fallback, denied_models=denied_models)
        if res.get("skip"):
            return res
        if not res.get("selected"):
            raise FlowError("HOLD: no eligible design candidate")
        return res

    if fallback and req["critical"]:
        raise FlowError("HOLD: Critical reviews require Sonnet and Opus")

    if role == "second_review":
        if not req["critical"]:
            return {"skip": True, "reason": "second_review_not_required", "candidates": [], "excluded": []}
        if writer != workflow["critical"]["build"]["model"]:
            raise FlowError("HOLD: verify the Critical writer")
        res = _evaluate_review(state, workflow, req, reviewer="second", fallback=fallback, denied_models=denied_models)
        if not res.get("selected"):
            raise FlowError("HOLD: no eligible second_review candidate")
        return res

    res = _evaluate_review(state, workflow, req, reviewer="primary", fallback=fallback, denied_models=denied_models)
    if res.get("skip"):
        return res
    if not res.get("selected"):
        raise FlowError("HOLD: no eligible review candidate")
    return res


def _resolve_build_scope_binding(state, scope, requested_scope_id, *, persist=False):
    norm = sorted(set(scope))
    req_sid = identifier(requested_scope_id) if requested_scope_id else None
    bindings = state.setdefault("scope_bindings", [])
    if req_sid:
        for b in bindings:
            if b["scope_id"] == req_sid and b["scope"] != norm:
                raise FlowError("HOLD: scope_id already pinned to a different write scope")
    overlapping = [b for b in bindings if scopes_overlap(norm, b["scope"])]
    if req_sid and any(b["scope_id"] != req_sid for b in overlapping):
        raise FlowError("HOLD: conflicting scope_id for same or overlapping write scope")
    exact = [b for b in overlapping if b["scope"] == norm]
    if exact:
        return exact[0]["logical_task"], [b["logical_task"] for b in overlapping]
    if overlapping:
        return overlapping[0]["logical_task"], [b["logical_task"] for b in overlapping]
    sid = req_sid or ",".join(norm)
    origin = state.get("origin_run") or state["run"]
    ltask = f"{origin}:build:{sid}"
    if persist:
        bindings.append({"scope_id": sid, "scope": norm, "logical_task": ltask})
    return ltask, [ltask]


def logical_task_id(state, role, scope=None, scope_id=None):
    origin = state.get("origin_run") or state["run"]
    if role in REVIEW.values():
        sid = "candidate"
    elif scope_id:
        sid = identifier(scope_id)
    elif role == "build":
        norm = sorted(scope or state["scope"])
        sid = ",".join(norm)
    else:
        sid = role
    return f"{origin}:{role}:{sid}"


def pending_intents(state):
    return [d for d in state.get("decisions", {}).values() if d.get("launch_state") == "pending"]


def _event_fields(state, **extra):
    base = {
        "decision_id": None, "parent_run": state.get("parent_run"),
        "origin_tree": state.get("origin_tree"),
        "writers": [w.get("model") for w in cumulative_writers(state)],
        "launch_state": None, "task": None, "role": None, "tier": state.get("tier"),
        "agent": None, "model": None, "effort": None, "quota_scope": None,
        "reason": None, "reset_at": None, "denied_dispatch": None,
        "recovery_count": None, "fingerprint": None, "outcome": None,
    }
    base.update(extra)
    return base


def cmd_decide(args):
    path, state = args.loaded
    workflow = load_workflow()
    if state.get("invalid_flags") or state.get("reconfirm") or state.get("uncertain") or state.get("hold_reason"):
        raise FlowError("HOLD: unresolved Run state")
    if args.event:
        event_id = identifier(args.event)
        sig = digest(["decide", args.role, args.scope, args.scope_id, args.task_type, args.writer,
                      args.fallback, args.fingerprint, args.expected_file])
        for ev in state["events"]:
            if ev.get("id") == event_id:
                if ev.get("digest") != sig:
                    raise FlowError("HOLD: conflicting event")
                return state["decisions"][ev["decision_id"]]
    else:
        event_id = None
        sig = None

    if args.role == "build":
        if any(a.get("execution") == "inline" for a in active(state)):
            raise FlowError("HOLD: inline writer active")
        if current(state):
            raise FlowError("HOLD: frozen candidate")
        if any(a.get("role") == "explore" for a in active(state)):
            raise FlowError("HOLD: wait for explore worker to finish before build")

    expected_files = [scope_path(p) for p in args.expected_file] if args.expected_file else None
    scope = None
    related_ltasks = []
    if args.role == "build":
        scope = [scope_path(p) for p in (args.scope or state["scope"])]
        if not scope or any(not covered(p, state["scope"]) for p in scope):
            raise FlowError("scope not approved")
        # F2: block overlapping pending build intents and overlapping active build workers
        for pend in pending_intents(state):
            if pend.get("role") == "build" and scopes_overlap(scope, pend.get("scope") or state["scope"]):
                raise FlowError("HOLD: overlapping pending build intent exists")
        live_builds = [a for a in active(state) if a["role"] == "build"]
        if live_builds and any(scopes_overlap(scope, a["scope"]) for a in live_builds):
            raise FlowError("HOLD: overlapping or active worker")
        # F3: pin scope_id to write scope and share budget across overlapping scopes
        ltask, related_ltasks = _resolve_build_scope_binding(state, scope, args.scope_id, persist=True)
    else:
        ltask = logical_task_id(state, args.role, scope=scope, scope_id=args.scope_id)
        related_ltasks = [ltask]

    # Collect denied history across this logical task and any overlapping pinned scope
    denied_map = state.setdefault("denied_tasks", {})
    denied_list = []
    for k in related_ltasks:
        denied_list.extend(denied_map.get(k, []))
    denied_models = {e["model"] for e in denied_list if e.get("model")}

    # Suspect 3: fix round must reuse the original build dispatch, session and model
    fix_orig = None
    if args.role == "build" and state.get("fix_epoch") == state["epoch"] and state.get("fix_writers"):
        norm_scope = sorted(set(scope))
        fix_orig = next((w for w in state["fix_writers"] if sorted(set(w["scope"])) == norm_scope), None)
        if not fix_orig:
            raise FlowError("HOLD: fix round must target original build scope")
        if fix_orig.get("execution") == "inline":
            raise FlowError("HOLD: use observe inline for inline fix round")
        c_blocks = conductor_quota_blocks(state, workflow)
        if c_blocks:
            raise FlowError(f"HOLD: conductor quota blocked ({c_blocks[0]})")
        if fix_orig["model"] in denied_models or quota_exclusion_reason(state, workflow, fix_orig):
            raise FlowError("HOLD: original writer unavailable for fix")
        if fix_orig.get("agent") == "antigravity" and not agy_approved(state):
            raise FlowError("HOLD: AGY approval missing or revoked for fix")
        launched = _launch(fix_orig, workflow)
        routed = {**launched, "execution": "delegated", "selected": launched,
                  "candidates": [_candidate_entry(fix_orig, "selected")], "excluded": [],
                  "paired_review": None, "effective_tier": state["tier"],
                  "pre_escalated": False, "escalation_reason": None}
    else:
        routed = route(state, workflow, args.role, args.task_type, args.writer, args.fallback,
                       expected_files=expected_files, denied_models=denied_models)
    if routed.get("skip"):
        return {"run": state["run"], "tier": state["tier"], "role": args.role, **routed}

    actual_role = routed["support_role"] if args.role == "support" else args.role
    if args.role == "support":
        ltask = logical_task_id(state, actual_role, scope=scope, scope_id=args.scope_id)
        related_ltasks = [ltask]

    if any(d["logical_task"] == ltask for d in pending_intents(state)):
        raise FlowError("HOLD: unresolved launch intent for logical task")

    if actual_role == "build":
        if any(a["role"] == "build" and a["epoch"] == state["epoch"]
               and (a.get("logical_task") == ltask or scopes_overlap(scope, a.get("scope") or []))
               and a.get("wrote") is not False
               for a in state["actors"]):
            raise FlowError("HOLD: logical task already has an assigned writer")
        if state["flags"].get("write_scopes", 1) <= len(writers(state)):
            raise FlowError("HOLD: reclassify additional writers")
        eff_tier = routed.get("effective_tier", state["tier"])
        eff_needs_review = eff_tier in ("M", "L") or requirements(state)["critical"] or routed["selected"]["agent"] == "antigravity"
        if state["flags"].get("write_scopes", 1) >= workflow["limits"]["max_simultaneous_workers"] and eff_needs_review:
            raise FlowError("HOLD: planned writers and required reviewer exceed max simultaneous workers")

    if len(active(state)) + len(pending_intents(state)) >= workflow["limits"]["max_simultaneous_workers"]:
        raise FlowError("HOLD: max simultaneous workers reached")

    # Recovery budget check shared across logical task and any overlapping pinned scope.
    # Only an unconsumed denial triggers recovery; fix rounds and post-fix re-reviews do not consume recovery.
    rec_counts = state.setdefault("recovery_counts", {})
    rec_count = max((rec_counts.get(k, 0) for k in related_ltasks), default=0)
    recovery_attempt = False
    if denied_list:
        reserved = any(state.get("recovered", {}).get(k) for k in related_ltasks)
        unconsumed_denial = len(denied_list) > rec_count
        if unconsumed_denial:
            if rec_count >= workflow["limits"]["recovery_per_task"]:
                raise FlowError("HOLD: recovery exhausted for logical task")
            rec_count += 1
            for k in related_ltasks:
                rec_counts[k] = rec_count
            recovery_attempt = True
        elif reserved and not any(d.get("logical_task") in related_ltasks and d.get("recovery_attempt")
                                  and d.get("launch_state") in ("pending", "started")
                                  for d in state.get("decisions", {}).values()):
            recovery_attempt = True

    if actual_role == "build" and routed.get("pre_escalated"):
        state["tier"] = routed["effective_tier"]

    fp = args.fingerprint
    if actual_role in REVIEW.values():
        c = current(state)
        if not c:
            raise FlowError("HOLD: freeze candidate before review decision")
        fp = fp or c["fingerprint"]
        if fp != c["fingerprint"]:
            raise FlowError("HOLD: fingerprint mismatch")

    dec_id = "dec-" + secrets.token_hex(6)
    selected = dict(routed["selected"])
    if actual_role == "build" and "execution" not in selected:
        selected["execution"] = routed.get("execution", "delegated")
    pre_tree = snapshot(state, transient=True)[0] if actual_role == "build" else None
    record = {
        "decision_id": dec_id,
        "logical_task": ltask,
        "role": actual_role,
        "scope": scope,
        "tier": routed.get("effective_tier", state["tier"]),
        "profile": state.get("profile", "standard"),
        "agy_approval": state.get("agy_approval"),
        "qa_capable": bool(routed.get("qa_required", False)),
        "quota_snapshot": active_quota_blocks(state),
        "writers_snapshot": [w.get("model") for w in cumulative_writers(state)],
        "candidates": routed.get("candidates", []),
        "excluded": routed.get("excluded", []),
        "selected": selected,
        "paired_review": routed.get("paired_review"),
        "reduced_independence": bool(routed.get("reduced_independence", False)),
        "fingerprint": fp,
        "pre_tree": pre_tree,
        "recovery_attempt": recovery_attempt,
        "recovery_count": rec_count,
        "launch_state": "pending",
        "dispatch": None,
        "denied_dispatch": None,
        "outcome": "pending",
        "created_at": _now(),
    }
    if fix_orig:
        record["required_dispatch"] = fix_orig["dispatch"]
        record["required_session"] = fix_orig["session"]
        record["fix_round"] = state["rounds"]
    if "worker_start_flags" in routed:
        record["worker_start_flags"] = routed["worker_start_flags"]
    state.setdefault("decisions", {})[dec_id] = record
    ev_payload = _event_fields(
        state, event="decide", decision_id=dec_id, launch_state="pending",
        task=ltask, role=actual_role, tier=record["tier"],
        agent=selected.get("agent"), model=selected.get("model"), effort=selected.get("effort"),
        recovery_count=rec_count, fingerprint=fp, outcome="pending",
    )
    if event_id:
        ev_payload["id"] = event_id
        ev_payload["digest"] = sig
    save_run(path, state, ev_payload)
    return record
def cmd_route(args):
    _, state = args.loaded
    if args.role == "build" and any(a.get("execution") == "inline" for a in active(state)):
        raise FlowError("HOLD: inline writer active")
    if args.role == "build" and current(state):
        raise FlowError("HOLD: frozen candidate")
    if state.get("reconfirm") or state.get("uncertain"):
        raise FlowError("HOLD: unresolved scope or worker liveness")
    expected_files = [scope_path(p) for p in args.expected_file] if args.expected_file else None
    result = route(state, load_workflow(), args.role, args.task_type, args.writer, args.fallback,
                   expected_files=expected_files)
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
    origin_tree = state.get("origin_tree") or base["tree"]
    origin_dirty = state.get("origin_dirty", base["dirty"])
    files = _git(repo, "diff", "--no-renames", "--name-only", "-z", origin_tree, tree,
                 env=_object_env(repo, state["evidence_dir"])).split("\0")[:-1]
    if any(not covered(f, state["scope"]) or f in origin_dirty for f in files):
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
    return [a for a in state["actors"]
            if a["role"] == "build" and a["epoch"] == state["epoch"] and a.get("wrote") is not False]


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
    other_unresolved = _same_workspace_unresolved(state)
    if other_unresolved:
        raise FlowError(f"HOLD: unresolved writes from {other_unresolved[0]} in this workspace")
    tree, files = snapshot(state)
    if not valid_coverage(state):
        raise FlowError("HOLD: map criteria before freeze")
    if len(writers(state)) != state["flags"].get("write_scopes", 1):
        raise FlowError("HOLD: reconcile all write scopes")
    all_writers = cumulative_writers(state)
    if not files or any(not any(covered(f, a["scope"]) for a in all_writers) for f in files):
        raise FlowError("HOLD: no attributable change")
    if inline:
        observed(state, authors[0], "build")
        if authors[0]["released"] and authors[0]["released"] != tree:
            raise FlowError("HOLD: changed after inline freeze")
        authors[0]["released"] = tree
        authors[0]["wrote"] = True
    origin_tree = state.get("origin_tree") or state["baseline"]["tree"]
    text = safe_diff(state, origin_tree, tree)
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
    if any(v["verdict"] == "FAIL" for v in votes(state, candidate).values()) or any(
            f["candidate"] == candidate["n"] and f["fingerprint"] == candidate["fingerprint"]
            and f.get("reproduced") is True for f in state.get("confirmed_findings", [])):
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
    _sync_accepted_marker(state)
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


def observed(state, row, role, *, verify_dec_binding=True):
    workflow = load_workflow()
    if row.get("execution") == "inline":
        if state.get("profile") == "economy" or has_agy_writer(cumulative_writers(state), workflow):
            raise FlowError("HOLD: inline build forbidden with economy profile or AGY writes")
        identifier(row.get("approval"))
        if (role != "build" or row["session"] != state["owner"] or row["dispatch"] is not None
                or row["scope"] != state["scope"] or row["task"] != "inline-build"):
            raise FlowError("HOLD: inline writer mismatch")
        dec_id = row.get("decision_id")
        if not dec_id or dec_id not in state.get("decisions", {}):
            raise FlowError("HOLD: inline writer missing frozen decision")
        sel = state["decisions"][dec_id]["selected"]
        if (sel.get("execution") != "inline" or row.get("model") != sel.get("model")
                or row.get("effort") != sel.get("effort")):
            raise FlowError("HOLD: inline writer mismatch")
        return
    for k in ("dispatch", "session", "approval"):
        identifier(row.get(k))
    if row["session"] == state["owner"]:
        raise FlowError("HOLD: conductor cannot act as a worker")
    for other in [*state.get("inherited_writers", []), *state["actors"]]:
        if other is row:
            continue
        if (other.get("session") == row["session"] or other.get("dispatch") == row["dispatch"]) and other.get("role") != role:
            raise FlowError("HOLD: participant identity reused across roles")

    dec_id = row.get("decision_id")
    if not dec_id or dec_id not in state.get("decisions", {}):
        raise FlowError("HOLD: start requires a recorded decision_id")
    dec = state["decisions"][dec_id]
    sel = dec["selected"]
    if dec["role"] != role:
        raise FlowError("HOLD: decision role mismatch")
    if row.get("model") != sel["model"] or row.get("effort") != sel["effort"]:
        raise FlowError("HOLD: observed model or effort mismatches frozen decision")
    if row.get("agent") and row["agent"] != sel["agent"]:
        raise FlowError("HOLD: observed agent mismatches frozen decision")
    if sel.get("execution") == "inline":
        raise FlowError("HOLD: use observe inline instead of starting a worker")
    if sel["agent"] == "antigravity":
        if not agy_approved(state):
            raise FlowError("HOLD: AGY approval missing or revoked")
        if not row.get("model_verified_evidence"):
            raise FlowError("HOLD: AGY start requires model verification evidence before data transfer")
        identifier(row["model_verified_evidence"])
    if verify_dec_binding:
        if role == "build":
            dec_scope = dec.get("scope")
            actor_scope = row.get("scope")
            if (not isinstance(actor_scope, list) or not actor_scope
                    or any(not covered(p, state["scope"]) for p in actor_scope)
                    or not dec_scope or any(not covered(p, dec_scope) for p in actor_scope)):
                raise FlowError("HOLD: build start scope outside decided scope")
            changed_files = row.get("changed_files")
            if changed_files is not None:
                if (not isinstance(changed_files, list)
                        or any(not covered(f, actor_scope) or not covered(f, dec_scope) for f in changed_files)):
                    raise FlowError("HOLD: out-of-scope or pre-existing edit")
        elif role in REVIEW.values():
            if not dec.get("fingerprint") or row.get("fingerprint") != dec["fingerprint"]:
                raise FlowError("HOLD: review decision fingerprint mismatch")
    if role in REVIEW.values():
        all_w = cumulative_writers(state)
        if row["model"] in {w.get("model") for w in all_w}:
            raise FlowError("HOLD: same model cannot review its own changes")
        if any(row["session"] == w.get("session") for w in all_w):
            raise FlowError("HOLD: reviewer cannot share session with writer")
        if has_agy_writer(all_w, workflow) and (
                sel["agent"] == "antigravity"
                or workflow["models"].get(row["model"], {}).get("family") == "gemini"):
            raise FlowError("HOLD: AGY writer excludes Gemini review")
    reason = row.get("fallback")
    if reason:
        if role not in ("design", "review") or reason not in [
                "transfer_denied", *workflow["quota_triggers"]]:
            raise FlowError("HOLD: unauthorized fallback")
        if reason != "transfer_denied":
            identifier(row.get("denied_dispatch"))


def begin(state, row):
    role = row["role"]
    if role not in ROLES or state.get("reconfirm") or state.get("uncertain") or state.get("hold_reason"):
        raise FlowError("HOLD: resolve role, scope or liveness first")
    dec_id = row.get("decision_id")
    dec = state.get("decisions", {}).get(dec_id) if dec_id else None
    if not dec or dec.get("launch_state") != "pending":
        raise FlowError("HOLD: start requires an unresolved pending decision_id")
    observed(state, row, role, verify_dec_binding=False)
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
        if not dec.get("fingerprint") or dec["fingerprint"] != c["fingerprint"] or row.get("fingerprint") != dec["fingerprint"]:
            raise FlowError("HOLD: review decision fingerprint mismatch")
        if live and any(a["role"] not in (*REVIEW.values(), *SUPPORT_ROLES) for a in live):
            raise FlowError("HOLD: non-review worker active")
        review_live = [a for a in live if a["role"] in REVIEW.values()]
        if review_live and ("parallel_review" not in state["experiments"]
                            or any(a["role"] == role for a in review_live)):
            raise FlowError("review already active")
        row.update(candidate=c["n"], receipt=len(state["check_runs"]))
    elif role == "design":
        if live or writers(state):
            raise FlowError("HOLD: design before writing")
    elif role in SUPPORT_ROLES:
        if any(a["role"] in SUPPORT_ROLES for a in state["actors"]):
            raise FlowError("HOLD: optional support already used")
        if role == "explore" and (live or writers(state)):
            raise FlowError("HOLD: explore runs before build with no active writers")
        if len(live) >= load_workflow()["limits"]["max_simultaneous_workers"]:
            raise FlowError("HOLD: max simultaneous workers reached")
    else:
        if any(a["role"] == "explore" for a in live):
            raise FlowError("HOLD: wait for explore worker to finish before build")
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
        if any(d["decision_id"] != dec_id and d.get("role") == "build"
               and scopes_overlap(scope, d.get("scope") or state["scope"])
               for d in pending_intents(state)):
            raise FlowError("HOLD: unresolved overlapping pending build intent")
        if dec.get("required_dispatch") and (
                row["dispatch"] != dec["required_dispatch"] or row["session"] != dec["required_session"]):
            raise FlowError("HOLD: fix round must reuse the original build dispatch and session")
        if live and (len(live) >= load_workflow()["limits"]["max_simultaneous_workers"]
                     or any(a["role"] != "build" or not row.get("child") or not a.get("child")
                            or row["child"] == a["child"] or scopes_overlap(scope, a["scope"]) for a in live)):
            raise FlowError("HOLD: overlapping or active worker")
        dec_scope = dec.get("scope")
        if not dec_scope or any(not covered(p, dec_scope) for p in scope):
            raise FlowError("HOLD: build start scope outside decided scope")
        if current(state):
            raise FlowError("HOLD: settle reviews and record a fix first")
        row["scope"] = scope
        row["pre_tree"] = snapshot(state)[0]
    row["agent"] = dec["selected"]["agent"]
    row["logical_task"] = dec["logical_task"]
    if role == "build":
        row.setdefault("wrote", None)
    dec["launch_state"] = "started"
    dec["dispatch"] = row["dispatch"]
    dec["outcome"] = "started"
    state["actors"].append(dict(row, epoch=state["epoch"], released=False))


def cmd_observe(args):
    path, state = args.loaded
    row = json.loads(args.data)
    if not isinstance(row, dict) or set(row) - {
            "role", "dispatch", "session", "model", "effort", "agent", "approval", "scope", "child",
            "fingerprint", "fallback", "denied_dispatch", "request", "task", "evidence", "exited", "result",
            "quota_scope", "pool", "provider", "reason", "reset_at", "decision_id", "model_verified_evidence",
            "launch_state", "wrote", "finding_id", "reproduced", "source_dispatch", "summary", "late",
            "reconciled_result", "worker_present"}:
        raise FlowError("invalid observation")
    guard(json.dumps(row))
    event_id = identifier(args.event)
    action = args.action
    signature = digest([action, row])
    for event in state["events"]:
        if event.get("id") == event_id:
            if event["digest"] != signature:
                raise FlowError("HOLD: conflicting event")
            return {"duplicate": True}
    if "evidence" in row:
        identifier(row["evidence"])
    if action == "inline":
        if (set(row) != {"session", "model", "effort", "approval"} or state.get("reconfirm")
                or state.get("uncertain") or active(state) or writers(state) or current(state)
                or pending_intents(state) or state.get("hold_reason")
                or not state["records"].get("orca_run") or not state["records"].get("environment")
                or not valid_coverage(state)):
            raise FlowError("HOLD: verify inline inputs, checks and writer availability")
        previous = next((a for a in reversed(state["actors"]) if a.get("execution") == "inline"), None)
        expected = previous["released"] if previous else state["baseline"]["tree"]
        if snapshot(state, transient=True)[0] != expected:
            raise FlowError("HOLD: workspace changed before inline start")
        wf = load_workflow()
        spec = route(state, wf, "build")
        if (spec.get("execution") != "inline" or row.get("model") != spec.get("model")
                or row.get("effort") != spec.get("effort")):
            raise FlowError("HOLD: inline writer mismatch")
        dec_id = "dec-" + secrets.token_hex(6)
        ltask, _ = _resolve_build_scope_binding(state, state["scope"], None, persist=True)
        state.setdefault("decisions", {})[dec_id] = {
            "decision_id": dec_id, "logical_task": ltask, "role": "build",
            "scope": list(state["scope"]), "tier": spec.get("effective_tier", state["tier"]),
            "profile": state.get("profile", "standard"), "agy_approval": state.get("agy_approval"),
            "qa_capable": False, "quota_snapshot": active_quota_blocks(state),
            "writers_snapshot": [w.get("model") for w in cumulative_writers(state)],
            "candidates": spec.get("candidates", []), "excluded": spec.get("excluded", []),
            "selected": {"agent": "codex", "model": spec["model"], "effort": spec["effort"], "execution": "inline"},
            "paired_review": spec.get("paired_review"), "reduced_independence": False,
            "fingerprint": None, "pre_tree": expected, "recovery_attempt": False, "recovery_count": 0,
            "launch_state": "started", "dispatch": None, "denied_dispatch": None,
            "outcome": "started", "created_at": _now(),
        }
        row.update(role="build", execution="inline", task="inline-build", dispatch=None,
                   agent="codex", decision_id=dec_id, logical_task=ltask,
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
        if actor["role"] == "build" and actor.get("execution") != "inline":
            if row.get("wrote") is False:
                if snapshot(state, transient=True)[0] != actor.get("pre_tree"):
                    raise FlowError("HOLD: workspace changed; cannot claim wrote=false")
                actor["wrote"] = False
                actor["changed_files"] = []
            else:
                cur_tree, _ = snapshot(state)
                dec_scope = (state.get("decisions", {}).get(actor.get("decision_id")) or {}).get("scope") or actor["scope"]
                changed = []
                if actor.get("pre_tree"):
                    changed = _git(state["repo"], "diff", "--no-renames", "--name-only", "-z",
                                   actor["pre_tree"], cur_tree,
                                   env=_object_env(state["repo"], state["evidence_dir"])).split("\0")[:-1]
                    if any(not covered(f, actor["scope"]) or not covered(f, dec_scope) for f in changed):
                        raise FlowError("HOLD: out-of-scope or pre-existing edit")
                actor["wrote"] = True
                actor["changed_files"] = changed
                if (row["result"] == "STOPPED" and actor.get("agent") == "antigravity"
                        and requirements(state)["tier"] != "S"
                        and cur_tree != actor.get("pre_tree")):
                    tree, files = snapshot(state)
                    actor["released"] = identifier(row["evidence"])
                    actor["partial"] = True
                    state["partial_write"] = {"tree": tree, "files": files, "dispatch": actor["dispatch"],
                                              "session": actor["session"], "evidence": actor["released"],
                                              "reason": "agy_escalation_after_write", "at": _now()}
                    state["preserved"] = True
                    state["hold_reason"] = "partial_write"
                    save_run(path, state, _event_fields(
                        state, event="partial_write", id=event_id, digest=signature,
                        evidence=actor["released"], role="build", agent=actor.get("agent"),
                        model=actor.get("model"), effort=actor.get("effort"),
                        fingerprint=tree, outcome="partial_write"))
                    raise FlowError("HOLD: Hydrogen write during escalation preserved; continue via --continues and --continue-approval")
        actor["released"] = identifier(row["evidence"])
        if actor.get("execution") == "inline":
            actor["released"] = snapshot(state)[0]
            actor["wrote"] = True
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
        prev_writers = writers(state)
        if not prev_writers:
            raise FlowError("HOLD: original writer lost; cannot fix")
        state["fix_writers"] = [
            {"scope": list(w["scope"]), "agent": w.get("agent", "codex"), "model": w["model"],
             "effort": w["effort"], "dispatch": w["dispatch"], "session": w["session"],
             "execution": w.get("execution", "delegated"), "logical_task": w.get("logical_task")}
            for w in prev_writers
        ]
        state["rounds"] += 1
        state["epoch"] += 1
        state["fix_epoch"] = state["epoch"]
        state.pop("accepted_fingerprint", None)
    elif action == "recover":
        if active(state) or state.get("uncertain") or row.get("exited") is not True:
            raise FlowError("HOLD: verify exit first")
        task = identifier(row["task"])
        rec_counts = state.setdefault("recovery_counts", {})
        if task in state.setdefault("recovered", {}) or rec_counts.get(task, 0) >= load_workflow()["limits"]["recovery_per_task"]:
            raise FlowError("HOLD: recovery exhausted")
        state["recovered"][task] = identifier(row["evidence"])
        rec_counts[task] = rec_counts.get(task, 0) + 1
    elif action == "denied":
        wf = load_workflow()
        dec_id = identifier(row.get("decision_id"))
        dec = state.get("decisions", {}).get(dec_id)
        if not dec or dec.get("launch_state") not in ("pending", "started"):
            raise FlowError("HOLD: unknown or settled decision_id for denied")
        if row.get("exited") is not True:
            raise FlowError("HOLD: verify worker exit before recording denial")
        denied_disp = identifier(row.get("denied_dispatch"))
        ev = identifier(row.get("evidence"))
        reason = identifier(row.get("reason"))
        actor = next((a for a in active(state) if a.get("decision_id") == dec_id), None)
        if dec["role"] == "build":
            pre_tree = actor.get("pre_tree") if actor else dec.get("pre_tree")
            cur_tree = snapshot(state, transient=True)[0]
            if pre_tree and cur_tree != pre_tree:
                tree, files = snapshot(state)
                if actor:
                    actor["wrote"] = True
                    actor["released"] = ev
                    actor["partial"] = True
                else:
                    state["actors"].append({
                        "role": "build", "decision_id": dec_id, "logical_task": dec["logical_task"],
                        "agent": dec["selected"]["agent"], "model": dec["selected"]["model"],
                        "effort": dec["selected"]["effort"], "dispatch": denied_disp,
                        "session": row.get("session") or denied_disp, "approval": "partial",
                        "scope": dec.get("scope") or state["scope"], "epoch": state["epoch"],
                        "released": ev, "wrote": True, "partial": True,
                    })
                dec["launch_state"] = "denied"
                dec["denied_dispatch"] = denied_disp
                dec["outcome"] = "partial_write"
                state["partial_write"] = {"tree": tree, "files": files, "decision_id": dec_id,
                                          "denied_dispatch": denied_disp, "evidence": ev,
                                          "reason": reason, "at": _now()}
                state["preserved"] = True
                state["hold_reason"] = "partial_write"
                save_run(path, state, _event_fields(
                    state, event="denied", id=event_id, digest=signature, decision_id=dec_id,
                    launch_state="denied", task=dec["logical_task"], role=dec["role"],
                    agent=dec["selected"]["agent"], model=dec["selected"]["model"],
                    effort=dec["selected"]["effort"], denied_dispatch=denied_disp,
                    reason=reason, fingerprint=tree, outcome="partial_write", evidence=ev))
                raise FlowError("HOLD: partial write preserved; continue via --continues and --continue-approval")
            if actor:
                actor["wrote"] = False
                actor["released"] = ev
                actor["outcome"] = "denied"
        elif actor:
            actor["released"] = ev
            actor["outcome"] = "denied"
        dec["launch_state"] = "denied"
        dec["denied_dispatch"] = denied_disp
        dec["outcome"] = reason
        ltask = dec["logical_task"]
        sel_model = dec["selected"]["model"]
        state.setdefault("denied_tasks", {}).setdefault(ltask, []).append(
            {"decision_id": dec_id, "denied_dispatch": denied_disp, "reason": reason, "evidence": ev,
             "model": sel_model, "agent": dec["selected"]["agent"], "effort": dec["selected"]["effort"],
             "scope": dec.get("scope")})
        if reason == "policy_refusal":
            state["hold_reason"] = f"policy_refusal for {ltask}"
        elif reason in wf["quota_triggers"]:
            q_scope = row.get("quota_scope") or "model"
            models = wf["models"]
            pools = {m["pool"] for m in models.values()}
            providers = {m["provider"] for m in models.values()}
            q_entry = {"quota_scope": q_scope, "reason": reason, "evidence": ev,
                       "denied_dispatch": denied_disp, "at": _now(), "event_id": event_id, "cleared": False}
            if q_scope == "model":
                q_entry["model"] = sel_model
                q_entry["provider"] = models[sel_model]["provider"]
                q_entry["pool"] = models[sel_model]["pool"]
            elif q_scope == "pool":
                pool = row.get("pool") or models[sel_model]["pool"]
                if pool not in pools:
                    raise FlowError("unknown pool for denied quota")
                q_entry["pool"] = pool
            elif q_scope in ("provider", "unknown"):
                prov = row.get("provider") or models[sel_model]["provider"]
                if prov not in providers:
                    raise FlowError("unknown provider for denied quota")
                q_entry["provider"] = prov
            elif q_scope != "global":
                raise FlowError("invalid quota_scope")
            if "reset_at" in row and row["reset_at"] is not None:
                q_entry["reset_at"] = row["reset_at"]
            state.setdefault("quota", []).append(q_entry)
        if state.get("recovery_counts", {}).get(ltask, 0) >= wf["limits"]["recovery_per_task"]:
            state["hold_reason"] = f"recovery exhausted for {ltask}"
    elif action == "partial_write":
        actor = next((a for a in active(state) if a["dispatch"] == row.get("dispatch")
                      and a["session"] == row.get("session") and a["role"] == "build"), None)
        if not actor:
            raise FlowError("unknown active build worker for partial_write")
        ev = identifier(row.get("evidence"))
        tree, files = snapshot(state)
        actor["wrote"] = True
        actor["released"] = ev
        actor["partial"] = True
        state["partial_write"] = {"tree": tree, "files": files, "dispatch": actor["dispatch"],
                                  "session": actor["session"], "evidence": ev,
                                  "reason": row.get("reason"), "at": _now()}
        state["preserved"] = True
        state["hold_reason"] = "partial_write"
        save_run(path, state, _event_fields(
            state, event="partial_write", id=event_id, digest=signature,
            decision_id=actor.get("decision_id"), task=actor.get("logical_task"),
            role="build", agent=actor.get("agent"), model=actor.get("model"),
            effort=actor.get("effort"), reason=row.get("reason"),
            fingerprint=tree, outcome="partial_write", evidence=ev))
        raise FlowError("HOLD: partial write preserved; continue via --continues and --continue-approval")
    elif action == "discard":
        if active(state) or pending_intents(state) or state.get("uncertain"):
            raise FlowError("HOLD: settle active workers and pending intents before discard")
        appr = identifier(row.get("approval"))
        cur_tree = _snapshot_tree(state["repo"], state["evidence_dir"], transient=True)
        if cur_tree != state["origin_tree"]:
            raise FlowError("HOLD: restore origin tree before discarding preserved changes")
        state["preserved"] = False
        state["discarded"] = {"approval": appr, "at": _now()}
        if state.get("hold_reason") == "partial_write":
            state.pop("hold_reason", None)
    elif action == "support_report":
        disp = identifier(row.get("dispatch"))
        sess = identifier(row.get("session"))
        ev = identifier(row.get("evidence"))
        fid = identifier(row.get("finding_id"))
        state.setdefault("support_reports", []).append({
            "dispatch": disp, "session": sess, "fingerprint": row.get("fingerprint"),
            "finding_id": fid, "summary": row.get("summary", ""), "evidence": ev,
            "late": bool(row.get("late", False)), "at": _now(),
        })
    elif action == "confirm_finding":
        c = current(state)
        fp = row.get("fingerprint")
        if not c or fp != c["fingerprint"] or snapshot(state)[0] != c["fingerprint"]:
            raise FlowError("HOLD: confirm_finding requires the current frozen candidate")
        fid = identifier(row.get("finding_id"))
        src = identifier(row.get("source_dispatch"))
        ev = identifier(row.get("evidence"))
        reproduced = row.get("reproduced")
        if type(reproduced) is not bool:
            raise FlowError("expected boolean reproduced")
        item = {"candidate": c["n"], "fingerprint": fp, "finding_id": fid,
                "source_dispatch": src, "reproduced": reproduced, "evidence": ev, "at": _now()}
        state.setdefault("confirmed_findings", []).append(item)
        if reproduced:
            state.setdefault("open_findings", []).append(item)
            state.pop("accepted_fingerprint", None)
    elif action == "quota_block":
        wf = load_workflow()
        q_scope = row.get("quota_scope")
        if q_scope not in ("model", "pool", "provider", "unknown", "global"):
            raise FlowError("invalid quota_scope")
        reason = row.get("reason")
        if reason not in wf["quota_triggers"]:
            raise FlowError("HOLD: only confirmed quota triggers may block candidates")
        ev = identifier(row.get("evidence"))
        models = wf["models"]
        pools = {m["pool"] for m in models.values()}
        providers = {m["provider"] for m in models.values()}
        entry = {"quota_scope": q_scope, "reason": reason, "evidence": ev,
                 "at": _now(), "event_id": event_id, "cleared": False}
        if q_scope == "model":
            m = row.get("model")
            if m not in models:
                raise FlowError("unknown model for quota_block")
            entry["model"] = m
            entry["provider"] = models[m]["provider"]
            entry["pool"] = models[m]["pool"]
        elif q_scope == "pool":
            pool = row.get("pool")
            if pool not in pools:
                raise FlowError("unknown pool for quota_block")
            entry["pool"] = pool
        elif q_scope in ("provider", "unknown"):
            prov = row.get("provider")
            if prov not in providers:
                raise FlowError("unknown provider for quota_block")
            entry["provider"] = prov
        if "reset_at" in row and row["reset_at"] is not None:
            entry["reset_at"] = row["reset_at"]
        if "denied_dispatch" in row and row["denied_dispatch"] is not None:
            entry["denied_dispatch"] = identifier(row["denied_dispatch"])
        state.setdefault("quota", []).append(entry)
    elif action == "quota_clear":
        q_scope = row.get("quota_scope")
        if q_scope not in ("model", "pool", "provider", "unknown", "global"):
            raise FlowError("invalid quota_scope")
        ev = identifier(row.get("evidence"))
        matched = []
        for q in state.get("quota", []):
            if q.get("cleared") or q.get("quota_scope") != q_scope:
                continue
            if q_scope == "model" and q.get("model") != row.get("model"):
                continue
            if q_scope == "pool" and q.get("pool") != row.get("pool"):
                continue
            if q_scope in ("provider", "unknown") and q.get("provider") != row.get("provider"):
                continue
            matched.append(q)
        if not matched:
            raise FlowError("no matching active quota block to clear")
        if any(q.get("evidence") == ev for q in matched):
            raise FlowError("HOLD: clearing quota requires new availability evidence")
        for q in matched:
            q["cleared"] = True
            q["cleared_evidence"] = ev
            q["cleared_at"] = _now()
    elif action == "launch_request":
        dec_id = identifier(row.get("decision_id"))
        req_id = identifier(row.get("request"))
        dec = state.get("decisions", {}).get(dec_id)
        if not dec or dec.get("launch_state") != "pending":
            raise FlowError("HOLD: launch_request requires a pending decision_id")
        if dec.get("launch_request") and dec["launch_request"] != req_id:
            raise FlowError("HOLD: decision already bound to a different request ID")
        if any(other_id != dec_id and other.get("launch_request") == req_id
               for other_id, other in state.get("decisions", {}).items()):
            raise FlowError("HOLD: request ID already bound to another decision")
        dec["launch_request"] = req_id
    elif action == "settle_intent":
        dec_id = identifier(row.get("decision_id"))
        dec = state.get("decisions", {}).get(dec_id)
        if not dec or dec.get("launch_state") != "pending":
            raise FlowError("HOLD: unknown or already settled decision_id")
        if any(a.get("decision_id") == dec_id for a in state.get("actors", [])):
            raise FlowError("HOLD: worker already recorded for decision_id")
        if row.get("launch_state") != "not_launched":
            raise FlowError("HOLD: settle_intent expects launch_state=not_launched")
        if state.get("uncertain"):
            raise FlowError("HOLD: settle uncertain requests before settling launch intent")
        reconciled = row.get("reconciled_result")
        if reconciled not in ("no_dispatch_created", "not_sent_before_request"):
            raise FlowError("HOLD: settle_intent requires confirmed reconciled_result (no_dispatch_created or not_sent_before_request)")
        if row.get("worker_present") is not False:
            raise FlowError("HOLD: settle_intent requires worker_present=false after reconciliation")
        recorded_req = dec.get("launch_request")
        supplied_req = row.get("request")
        if recorded_req is not None:
            if reconciled != "no_dispatch_created":
                raise FlowError("HOLD: decision has a recorded launch_request; settle with reconciled_result=no_dispatch_created")
            if not supplied_req or identifier(supplied_req) != recorded_req:
                raise FlowError("HOLD: settle_intent request ID must match the decision's recorded launch_request")
            req_id = recorded_req
        else:
            if reconciled != "not_sent_before_request":
                raise FlowError("HOLD: no launch_request recorded for decision; only not_sent_before_request is valid")
            if supplied_req is not None:
                raise FlowError("HOLD: unexpected request ID when no launch_request was recorded")
            req_id = None
        ev = identifier(row.get("evidence"))
        dec["launch_state"] = "not_launched"
        dec["outcome"] = "not_launched"
        dec["request"] = req_id
        dec["reconciled_result"] = reconciled
        dec["worker_present"] = False
        dec["settle_evidence"] = ev
    elif action == "revoke_agy":
        ev = identifier(row.get("evidence"))
        state["agy_revoked"] = True
        state["agy_revoked_evidence"] = ev
        state.pop("accepted_fingerprint", None)
    save_run(path, state, _event_fields(
        state, event=action, id=event_id, digest=signature,
        evidence=row.get("evidence"), decision_id=row.get("decision_id"),
        launch_state=row.get("launch_state"), task=row.get("task"),
        role=row.get("role"), agent=row.get("agent"), model=row.get("model"),
        effort=row.get("effort"), quota_scope=row.get("quota_scope"),
        reason=row.get("reason"), reset_at=row.get("reset_at"),
        denied_dispatch=row.get("denied_dispatch"), fingerprint=row.get("fingerprint"),
        outcome=row.get("result") or row.get("launch_state"),
    ))
    return {"recorded": action, "rounds": state["rounds"]}


def cmd_verdict(args):
    path, state = args.loaded
    c = current(state)
    role = REVIEW[args.reviewer]
    actor = next((a for a in active(state) if a["role"] == role and a["session"] == args.session
                  and a["dispatch"] == args.dispatch), None)
    if (not actor or not c or args.fingerprint != c["fingerprint"] or actor.get("fingerprint") != args.fingerprint
            or actor["candidate"] != c["n"]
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
    if args.verdict == "FAIL":
        state.setdefault("open_findings", []).append(
            {"candidate": c["n"], "fingerprint": args.fingerprint, "reviewer": args.reviewer, "evidence": actor["released"]})
    _sync_accepted_marker(state)
    save_run(path, state, _event_fields(
        state, event="verdict", decision_id=actor.get("decision_id"), task=actor.get("logical_task"),
        role=role, agent=actor.get("agent"), model=actor.get("model"), effort=actor.get("effort"),
        fingerprint=args.fingerprint, outcome=args.verdict, reviewer=args.reviewer))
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

    for reason in ("invalid_flags", "reconfirm", "uncertain", "hold_reason"):
        if state.get(reason):
            return result("HOLD", missing=[str(state[reason]) if reason == "hold_reason" else reason])
    pending = pending_intents(state)
    if pending:
        return result("HOLD", missing=[f"unresolved launch intent: {d['decision_id']}" for d in pending])
    c_blocks = conductor_quota_blocks(state, workflow)
    if c_blocks:
        return result("HOLD", missing=c_blocks)
    if not state["tier"]:
        return result("INIT", {"command": "triage"})
    try:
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
        if snapshot(state, transient=True)[0] != c["fingerprint"]:
            return result("HOLD", missing=["workspace changed after the last candidate"])
        if digest(Path(c["candidate_diff"]).read_text()) != c["diff_digest"]:
            return result("HOLD", missing=["diff changed"])
        local_writers = [a for a in state["actors"] if a["role"] == "build" and a.get("wrote") is not False]
        if not local_writers and not state.get("inherited_writers"):
            return result("HOLD", missing=["missing writer"])
        for actor in local_writers:
            observed(state, actor, "build")
            if (actor.get("execution") == "inline" and actor["epoch"] == state["epoch"]
                    and actor["released"] != c["fingerprint"]):
                return result("HOLD", missing=["inline freeze mismatch"])
        status = check_status(state, c)
        if status == "CANDIDATE":
            return result(status, {"command": "checks"})
        reviews = votes(state, c)
        confirmed_fails = [f for f in state.get("confirmed_findings", [])
                           if f["candidate"] == c["n"] and f["fingerprint"] == c["fingerprint"]
                           and f.get("reproduced") is True]
        if status == "BLOCKED" and not any(v["verdict"] == "FAIL" for v in reviews.values()) and not confirmed_fails:
            return result(status, missing=["check receipt invalid or unavailable"])
        if any(a["role"] in REVIEW.values() for a in active(state)):
            return result("REVIEWING")
        for vote in reviews.values():
            if (vote["fingerprint"] != c["fingerprint"] or vote["role"] != REVIEW[vote["reviewer"]]
                    or not vote.get("released") or vote["actor"] >= len(state["actors"])
                    or any(vote.get(k) != v for k, v in state["actors"][vote["actor"]].items())):
                return result("HOLD", missing=["unbound verdict"])
            observed(state, vote, REVIEW[vote["reviewer"]])
        if status == "FAIL" or any(v["verdict"] == "FAIL" for v in reviews.values()) or confirmed_fails:
            if state["rounds"] >= workflow["limits"]["fix_rounds"]:
                return result("HOLD", missing=["fix budget exhausted"])
            reason_msg = "confirmed optional support finding" if confirmed_fails else "check or review failed"
            return result("FAIL", missing=[reason_msg])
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
        if result["state"] == "ACCEPTED":
            try:
                other_unresolved = _same_workspace_unresolved(state)
            except FlowError as exc:
                return {"run": state["run"], "tier": state["tier"], "fingerprint": result["candidate"],
                        "accepted": False, "missing": [str(exc)]}
            if other_unresolved:
                return {"run": state["run"], "tier": state["tier"], "fingerprint": result["candidate"],
                        "accepted": False,
                        "missing": [f"HOLD: unresolved writes from {other_unresolved[0]} in this workspace"]}
        return {"run": state["run"], "tier": state["tier"], "fingerprint": result["candidate"],
                    "accepted": result["state"] == "ACCEPTED", "missing": result["blocked_reasons"] or
                    ([] if result["state"] == "ACCEPTED" else [result["state"]])}
    if args.command == "status":
        result.update({k: state[k] for k in ("run", "origin_run", "parent_run", "policy", "package_version",
                                             "profile", "agy_approval", "owner", "tier", "records",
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
    "explore": """Read first: {context}
Task: {task}
Locate the likely root cause and minimal candidate files within the approved scope only.
Report once with worker_done:
- suspected files and line ranges
- observed evidence and open hypotheses
Read-only: do not edit files, do not commit, and do not share with reviewers.
No acceptance authority.
""",
    "capture": """Read first: {context}
Task: {task}
Browser target: {browser}
Capture approved UI states and screenshots for visual inspection only.
Report once with worker_done:
- captured paths and observed visual notes
Read-only: do not edit files. No acceptance authority.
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
    if args.role == "capture" and not args.browser:
        raise FlowError("browser target required")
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
    p.add_argument("--profile", choices=("standard", "economy"), default="standard")
    p.add_argument("--agy-approval", help="opaque user approval ID authorizing AGY transfer for this Run")
    p.add_argument("--continues", help="parent Run ID to continue preserved changes from")
    p.add_argument("--continue-approval", help="opaque user approval ID authorizing continuation")
    p.add_argument("--experiment", action="append", default=[])
    p.add_argument("--trusted-local", action="store_true")
    p.add_argument("--inline-context", choices=("reusable", "long", "unknown"), default="unknown")
    p.add_argument("--conductor-model")
    p.add_argument("--conductor-effort", choices=("medium", "high", "xhigh"))
    p.add_argument("--source-file", action="append", default=[], help="exact production file eligible for S inline")
    p = sub.add_parser("observe")
    p.add_argument("--run", required=True)
    p.add_argument("--event", required=True)
    p.add_argument("--action", choices=("inline", "start", "integrated", "release", "fix", "confirm",
                                        "uncertain", "settle", "recover", "quota_block", "quota_clear",
                                        "launch_request", "settle_intent", "revoke_agy", "denied",
                                        "partial_write", "discard", "support_report", "confirm_finding"), required=True)
    p.add_argument("--data", default="{}")
    p = sub.add_parser("decide")
    p.add_argument("--run", required=True)
    p.add_argument("--role", required=True, choices=(*ROLES, "support"))
    p.add_argument("--scope", nargs="*")
    p.add_argument("--scope-id")
    p.add_argument("--task-type")
    p.add_argument("--writer")
    p.add_argument("--fallback", action="store_true")
    p.add_argument("--fingerprint")
    p.add_argument("--expected-file", action="append", default=[])
    p.add_argument("--event")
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
    p.add_argument("--role", required=True, choices=(*ROLES, "support"))
    p.add_argument("--task-type")
    p.add_argument("--writer", help="observed writer model, for second_review")
    p.add_argument("--fallback", action="store_true", help="confirmed scoped provider denial")
    p.add_argument("--expected-file", action="append", default=[], help="expected changed files for Hydrogen S pre-check")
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
    p = sub.add_parser("index-unlock")
    p.add_argument("--approval", help="opaque user approval ID authorizing stale run-index lock removal")
    p = sub.add_parser("index-resolve")
    p.add_argument("--run", required=True, help="indexed Run ID to mark resolved")
    p.add_argument("--resolve-approval", help="opaque user approval ID authorizing index resolution")
    p.add_argument("--reason", help="short explanation recorded on the resolved index entry")
    return parser


COMMANDS = {"init": cmd_init, "preflight": cmd_preflight, "triage": cmd_triage, "route": cmd_route,
            "decide": cmd_decide, "context": cmd_context,
            "candidate": cmd_candidate, "checks": cmd_checks, "packet": cmd_packet,
            "verdict": cmd_verdict, "accept": cmd_status, "next": cmd_status, "observe": cmd_observe,
            "record": cmd_record, "status": cmd_status,
            "index-unlock": cmd_index_unlock, "index-resolve": cmd_index_resolve}


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        if args.command not in ("init", "preflight", "index-unlock", "index-resolve"):
            args.loaded = path, state = load_run(args.run, args.repo)
            if args.coordinator != state["owner"]:
                raise FlowError("HOLD: verify --coordinator against the recorded owner")
        if args.command in ("init", "preflight", "index-unlock", "index-resolve", "next", "status", "accept", "route"):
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
