"""Capture a scoped Git candidate and compare coordinator-supplied check receipts."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import stat
import subprocess
import sys


def _git(repo, *args):
    result = subprocess.run(
        ["git", "--no-optional-locks", "--literal-pathspecs", "-c", "core.fsmonitor=false",
         "-c", "core.untrackedCache=false", "-C", str(repo), *args],
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=True, timeout=30,
    )
    return result.stdout


def _path(value):
    if not isinstance(value, str) or not value or chr(0) in value:
        raise ValueError("invalid path")
    path = PurePosixPath(value)
    if (path.is_absolute() or path.as_posix() != value
            or any(part.casefold() in (".", "..", ".git") for part in value.split("/"))):
        raise ValueError("path must be an exact repository-relative file")
    return value


def _status(repo):
    entries = iter(_git(repo, "status", "--porcelain=v1", "-z", "--untracked-files=all",
                        "--ignore-submodules=none", "--renames").split(b"\0"))
    for item in entries:
        if not item:
            continue
        code, name = os.fsdecode(item[:2]), os.fsdecode(item[3:])
        change = {"path": name, "index_status": code[0], "worktree_status": code[1]}
        if any(c in code for c in "RC"):
            change["previous_path"] = os.fsdecode(next(entries))
        yield change


def _index(repo, paths):
    entries = {}
    for item in _git(repo, "ls-files", "--stage", "-z", "--", *paths).split(b"\0"):
        if not item:
            continue
        fields, raw_path = item.split(b"\t", 1)
        mode, oid, stage = fields.decode("ascii").split()
        path = os.fsdecode(raw_path)
        if path not in paths or stage != "0" or mode not in ("100644", "100755"):
            raise ValueError("candidate requires exact regular files and a resolved index")
        entries[path] = {"mode": mode, "oid": oid}
    return entries


def _head_files(repo, head, paths):
    entries = {}
    for item in _git(repo, "ls-tree", "-z", head, "--", *paths).split(b"\0"):
        if not item:
            continue
        fields, raw_path = item.split(b"\t", 1)
        mode, kind, oid = fields.decode("ascii").split()
        path = os.fsdecode(raw_path)
        if path not in paths or kind != "blob" or mode not in ("100644", "100755"):
            raise ValueError("candidate requires exact regular files in HEAD")
        entries[path] = {"mode": mode, "oid": oid}
    return entries


def _worktree_file(repo, relative, object_format):
    path = repo / relative
    if path.resolve() != path:
        raise ValueError("symbolic links are outside the regular-file contract")
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except FileNotFoundError:
        return None
    with os.fdopen(fd, "rb") as handle:
        before = os.fstat(handle.fileno())
        if not stat.S_ISREG(before.st_mode):
            raise ValueError("candidate requires exact regular files")
        digest = hashlib.sha256()
        git_blob = hashlib.new(object_format)
        git_blob.update(f"blob {before.st_size}\0".encode("ascii"))
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
            git_blob.update(chunk)
        after = os.fstat(handle.fileno())
        if (before.st_mtime_ns, before.st_ctime_ns, before.st_size) != (
            after.st_mtime_ns, after.st_ctime_ns, after.st_size
        ):
            raise ValueError("candidate changed during capture")
    return {"sha256": digest.hexdigest(), "oid": git_blob.hexdigest(),
            "mode": "100755" if before.st_mode & stat.S_IXUSR else "100644"}


def capture(repo, approved_paths):
    """Return normalized status, index objects, and worktree content hashes."""
    if not isinstance(approved_paths, list) or not approved_paths:
        raise ValueError("approved files required")
    paths = sorted({_path(p) for p in approved_paths})
    repo = Path(repo).resolve(strict=True)
    if not os.path.samefile(repo, os.fsdecode(_git(repo, "rev-parse", "--show-toplevel").rstrip(b"\n"))):
        raise ValueError("repository root required")

    head = _git(repo, "rev-parse", "--verify", "HEAD").decode("ascii").strip()
    object_format = _git(repo, "rev-parse", "--show-object-format").decode("ascii").strip()
    index = _index(repo, paths)
    head_files = _head_files(repo, head, paths)
    path_set = set(paths)
    dirty = False
    changes = []
    for change in _status(repo):
        dirty = True
        affected = {change["path"]}
        if "previous_path" in change:
            affected.add(change["previous_path"])
        if affected & path_set:
            if not affected <= path_set:
                raise ValueError("a scoped rename needs both paths approved")
            changes.append(change)

    files = {}
    changed_paths = {p for change in changes for p in (change["path"], change.get("previous_path"))}
    for path in paths:
        worktree = _worktree_file(repo, path, object_format)
        if not (worktree or path in index or path in changed_paths):
            raise ValueError("approved path not found in candidate")
        files[path] = {"index": index.get(path), "worktree": worktree}
        # Git status can hide ignored files and assume-unchanged worktree edits.
        if (worktree is None or head_files.get(path) !=
                {"mode": worktree["mode"], "oid": worktree["oid"]}):
            dirty = True
    if _git(repo, "rev-parse", "--verify", "HEAD").decode("ascii").strip() != head or _index(repo, paths) != index:
        raise ValueError("candidate changed during capture")
    scope = {"head": head, "files": files, "changes": sorted(changes, key=lambda row: row["path"])}
    encoded = json.dumps(scope, sort_keys=True, separators=(",", ":")).encode("ascii")
    return {**scope, "schema_version": 1, "workspace": hashlib.sha256(os.fsencode(repo)).hexdigest(),
            "clean": not dirty and index == head_files,
            "fingerprint": hashlib.sha256(encoded).hexdigest()}


def _verdict(receipt, candidate):
    source = receipt.get("source")
    fingerprint = receipt.get("fingerprint")
    head = receipt.get("commit")
    if source not in ("cli", "ci") or (head is not None and head != candidate["head"]):
        return "unverified"
    if source == "cli":
        bound = (receipt.get("workspace") == candidate["workspace"]
                 and fingerprint == candidate["fingerprint"])
    elif candidate["clean"]:
        bound = head == candidate["head"] and fingerprint in (None, candidate["fingerprint"])
    else:
        bound = fingerprint == candidate["fingerprint"]
    if not bound:
        return "unverified"
    status = receipt.get("status")
    return status if status in ("passed", "failed") else "unverified"


def assess(repo, frozen, checks):
    """Check receipt identity and prior scope without executing project commands."""
    if (not isinstance(frozen, dict) or frozen.get("schema_version") != 1
            or not isinstance(frozen.get("files"), dict)
            or not isinstance(checks, dict)):
        raise ValueError("invalid evidence inputs")
    current = capture(repo, list(frozen["files"]))
    if current["workspace"] != frozen.get("workspace"):
        return {"status": "pending", "reason": "workspace_changed", "checks": {}}
    if current["fingerprint"] != frozen.get("fingerprint") or current["clean"] != frozen.get("clean"):
        return {"status": "pending", "reason": "candidate_changed", "checks": {}}
    required, optional, receipts = (checks.get(key) for key in ("required", "optional", "receipts"))
    if not all(isinstance(value, list) for value in (required, optional, receipts)):
        raise ValueError("invalid check lists")
    ids = required + optional
    if (not required or not all(isinstance(name, str) and name.strip() for name in ids)
            or len(set(ids)) != len(ids)):
        raise ValueError("unique check IDs and at least one required check are needed")
    by_id = {}
    for receipt in receipts:
        if not isinstance(receipt, dict) or receipt.get("id") not in ids:
            raise ValueError("receipt outside the check plan")
        key = receipt["id"]
        by_id[key] = "unverified" if key in by_id else _verdict(receipt, current)
    results = {name: by_id.get(name, "missing") for name in ids}
    ready = all(results[name] == "passed" for name in required)
    return {"status": "ready" if ready else "pending",
            "reason": "required_checks_passed" if ready else "required_checks_incomplete",
            "fingerprint": current["fingerprint"], "checks": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    group = parser.add_subparsers(dest="operation", required=True)
    snapshot = group.add_parser("capture")
    snapshot.add_argument("--path", action="append", required=True)
    verify = group.add_parser("verify")
    verify.add_argument("--frozen", type=Path, required=True)
    verify.add_argument("--checks", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.operation == "capture":
            result = capture(args.repo, args.path)
        else:
            frozen = json.loads(args.frozen.read_text())
            checks = json.loads(args.checks.read_text())
            result = assess(args.repo, frozen, checks)
    except (OSError, ValueError, TypeError, subprocess.SubprocessError):
        print(json.dumps({"status": "pending", "reason": "evidence_unavailable", "checks": {}}))
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
