"""Exercise scoped evidence in a disposable real Git repository."""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "skills/coding-flow/scripts/candidate_evidence.py"
SPEC = importlib.util.spec_from_file_location("candidate_evidence", SCRIPT)
evidence = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(evidence)


class CandidateEvidenceTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.repo = self.root / "repo"
        self.repo.mkdir()
        self.git("init", "-q")
        for path in ("app.py", "old.txt", "gone.txt"):
            (self.repo / path).write_text(f"original {path}\n")
        self.git("add", ".")
        self.git("commit", "-qm", "fixture baseline")

    def git(self, *args):
        return subprocess.check_output(
            ["git", "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
             "-c", "core.hooksPath=/dev/null", "-c", "commit.gpgsign=false", "-C", str(self.repo), *args])

    def test_rename_delete_index_worktree_and_untracked(self):
        self.git("mv", "old.txt", "new.txt")
        self.git("rm", "gone.txt")
        (self.repo / "app.py").write_text("staged\n")
        self.git("add", "app.py")
        (self.repo / "app.py").write_text("unstaged\n")
        (self.repo / "untracked.txt").write_text("approved evidence only\n")
        (self.repo / "unrelated.txt").write_text("unrelated\n")
        paths = ["untracked.txt", "new.txt", "gone.txt", "old.txt", "app.py"]
        frozen = evidence.capture(self.repo, paths)
        self.assertFalse(frozen["clean"])
        changed = {item["path"]: item for item in frozen["changes"]}
        self.assertEqual(changed["new.txt"]["previous_path"], "old.txt")
        self.assertEqual(changed["app.py"]["index_status"] + changed["app.py"]["worktree_status"], "MM")
        self.assertIn("untracked.txt", changed)
        self.assertNotIn("unrelated.txt", changed)
        self.assertIsNone(frozen["files"]["old.txt"]["worktree"])
        self.assertIsNone(frozen["files"]["gone.txt"]["index"])
        self.assertEqual(frozen, evidence.capture(self.repo, list(reversed(paths))))
        with self.assertRaises(ValueError):
            evidence.capture(self.repo, ["new.txt"])
        self.git("add", "app.py")
        self.assertNotEqual(frozen["fingerprint"], evidence.capture(self.repo, paths)["fingerprint"])

    def test_clean_ci_commit_and_stale_cli(self):
        frozen = evidence.capture(self.repo, ["app.py"])
        passing = {"id": "test", "source": "ci", "status": "passed", "commit": frozen["head"]}
        checks = {"required": ["test"], "optional": ["lint"], "receipts": [passing]}
        self.assertEqual(evidence.assess(self.repo, frozen, checks)["status"], "ready")
        checks["receipts"] = [{**passing, "commit": None, "fingerprint": frozen["fingerprint"]}]
        self.assertEqual(evidence.assess(self.repo, frozen, checks)["checks"]["test"], "unverified")
        checks["receipts"] = [{**passing, "commit": "stale"}]
        self.assertEqual(evidence.assess(self.repo, frozen, checks)["checks"]["test"], "unverified")
        checks["receipts"] = [passing]
        (self.repo / "app.py").write_text("new worktree\n")
        self.assertEqual(evidence.assess(self.repo, frozen, checks)["reason"], "candidate_changed")

    def test_dirty_candidate_needs_matching_fingerprint_and_required_pass(self):
        (self.repo / "app.py").write_text("new worktree\n")
        frozen = evidence.capture(self.repo, ["app.py"])
        receipt = {"id": "test", "source": "ci", "status": "passed", "commit": frozen["head"]}
        plan = {"required": ["test", "typecheck"], "optional": [], "receipts": [receipt]}
        result = evidence.assess(self.repo, frozen, plan)
        self.assertEqual(result["checks"], {"test": "unverified", "typecheck": "missing"})
        self.assertEqual(result["status"], "pending")

        plan["receipts"] = [
            {**receipt, "fingerprint": frozen["fingerprint"]},
            {"id": "typecheck", "source": "cli", "status": "failed",
             "workspace": frozen["workspace"], "fingerprint": frozen["fingerprint"]},
        ]
        self.assertEqual(evidence.assess(self.repo, frozen, plan)["checks"]["typecheck"], "failed")
        plan["receipts"][1]["status"] = "passed"
        self.assertEqual(evidence.assess(self.repo, frozen, plan)["status"], "ready")
        plan["receipts"].append(plan["receipts"][0])
        self.assertEqual(evidence.assess(self.repo, frozen, plan)["checks"]["test"], "unverified")

    def test_cli_receipts_are_bound_to_the_captured_worktree(self):
        frozen = evidence.capture(self.repo, ["app.py"])
        other = self.root / "other"
        self.git("worktree", "add", "-q", "--detach", str(other), "HEAD")
        sibling = evidence.capture(other, ["app.py"])
        self.assertEqual(sibling["fingerprint"], frozen["fingerprint"])
        receipt = {"id": "test", "source": "cli", "status": "passed",
                   "workspace": frozen["workspace"], "fingerprint": frozen["fingerprint"]}
        plan = {"required": ["test"], "optional": [], "receipts": [receipt]}
        self.assertEqual(evidence.assess(self.repo, frozen, plan)["status"], "ready")
        self.assertEqual(evidence.assess(other, frozen, plan)["reason"], "workspace_changed")
        self.assertEqual(evidence.assess(other, sibling, plan)["checks"]["test"], "unverified")

    def test_commit_only_ci_cannot_cover_hashes_hidden_from_git_status(self):
        for path in ("app.py", "ignored.txt"):
            with self.subTest(path=path):
                self.git("update-index", "--assume-unchanged", "app.py")
                (self.repo / ".git/info/exclude").write_text("ignored.txt\n")
                (self.repo / path).write_text("different candidate\n")
                self.assertEqual(self.git("status", "--porcelain"), b"")
                frozen = evidence.capture(self.repo, [path])
                self.assertFalse(frozen["clean"])
                receipt = {"id": "ci", "source": "ci", "status": "passed", "commit": frozen["head"]}
                plan = {"required": ["ci"], "optional": [], "receipts": [receipt]}
                self.assertEqual(evidence.assess(self.repo, frozen, plan)["checks"]["ci"], "unverified")

    def test_cli_rejects_out_of_scope_and_uses_exit_two(self):
        for path in ("../outside", ".", ".git/config"):
            with self.subTest(path=path):
                process = subprocess.run(
                    [sys.executable, "-B", str(SCRIPT), "--repo", str(self.repo), "capture", "--path", path],
                    capture_output=True)
                self.assertEqual(process.returncode, 2)
                self.assertEqual(json.loads(process.stdout)["reason"], "evidence_unavailable")

    def test_symlink_and_nested_repository_do_not_expose_content(self):
        (self.repo / "alias").symlink_to(self.root / "outside")
        (self.root / "outside").write_text("outside\n")
        with self.assertRaises(ValueError):
            evidence.capture(self.repo, ["alias"])
        (self.repo / "nested").mkdir()
        with self.assertRaises(ValueError):
            evidence.capture(self.repo / "nested", ["app.py"])


if __name__ == "__main__":
    unittest.main()
