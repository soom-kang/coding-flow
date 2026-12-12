"""Checks for the policy 6 Run helper."""
import io
import json
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "skills" / "coding-flow" / "scripts" / "flow.py"
SPEC = spec_from_file_location("coding_flow_flow", SCRIPT)
FLOW = module_from_spec(SPEC)
SPEC.loader.exec_module(FLOW)


def git(repo, *args):
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


class FlowTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name) / "repo"
        self.repo.mkdir()
        git(self.repo, "init", "-q")
        git(self.repo, "config", "user.email", "test@example.invalid")
        git(self.repo, "config", "user.name", "Test")
        (self.repo / "AGENTS.md").write_text("rules\n")
        (self.repo / "src").mkdir()
        (self.repo / "src" / "app.py").write_text("print('a')\n")
        (self.repo / ".gitignore").write_text(".env\n")
        git(self.repo, "add", ".")
        git(self.repo, "commit", "-qm", "base")
        self.home = Path(self.tmp.name) / "home"
        self.home.mkdir()
        self.patch = patch.object(FLOW.Path, "home", return_value=self.home)
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        self.tmp.cleanup()

    def run_flow(self, *args, expect=0):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = FLOW.main(["--repo", str(self.repo), *args])
        self.assertEqual(code, expect, err.getvalue())
        return json.loads(out.getvalue() if expect == 0 else err.getvalue())

    def init(self):
        return self.run_flow("init", "--objective", "fix label", "--check", "python -m pytest")["run"]

    def test_init_keeps_evidence_outside_the_worktree(self):
        result = self.run_flow("init", "--objective", "x")
        evidence = Path(result["evidence_dir"])
        self.assertTrue((evidence / "run.json").is_file())
        self.assertIn(".git", evidence.parts)
        status = subprocess.run(["git", "-C", str(self.repo), "status", "--porcelain"],
                                capture_output=True, text=True, check=True).stdout
        self.assertEqual(status, "")
        state = json.loads((evidence / "run.json").read_text())
        self.assertEqual(state["policy"], 6)
        self.assertEqual(state["package_version"], "4.0.0")

    def test_triage_tiers(self):
        run = self.init()
        s = self.run_flow("triage", "--run", run, "--flags",
                          '{"known_fix": true, "deterministic_check": true, "files": 1}')
        self.assertEqual(s["tier"], "S")
        m = self.run_flow("triage", "--run", run, "--flags",
                          '{"known_fix": true, "deterministic_check": true, "browser_change": true}')
        self.assertEqual(m["tier"], "M")
        self.assertIn("browser_change", m["reasons"])
        l = self.run_flow("triage", "--run", run, "--flags", '{"task_types": ["data_migration"]}')
        self.assertEqual(l["tier"], "L")

    def test_triage_override_rules(self):
        run = self.init()
        flags = '{"task_types": ["auth_billing_permissions"]}'
        err = self.run_flow("triage", "--run", run, "--flags", flags, "--tier", "M", "--reason", "x", expect=2)
        self.assertIn("critical", err["error"])
        err = self.run_flow("triage", "--run", run, "--flags", '{}', "--tier", "S", expect=2)
        self.assertIn("--reason", err["error"])
        ok = self.run_flow("triage", "--run", run, "--flags", '{}', "--tier", "S", "--reason", "one-line typo")
        self.assertEqual((ok["minimum_tier"], ok["tier"]), ("M", "S"))
        up = self.run_flow("triage", "--run", run, "--flags",
                           '{"known_fix": true, "deterministic_check": true}', "--tier", "L")
        self.assertEqual(up["tier"], "L")

    def test_routes_use_astra_63_and_never_forbidden_efforts(self):
        run = self.init()
        self.run_flow("triage", "--run", run, "--flags", '{"known_fix": true, "deterministic_check": true}')
        self.assertEqual(self.run_flow("route", "--run", run, "--role", "build")["effort"], "medium")
        self.assertTrue(self.run_flow("route", "--run", run, "--role", "review")["skip"])
        self.run_flow("triage", "--run", run, "--flags", '{"new_tests": true}')
        review = self.run_flow("route", "--run", run, "--role", "review")
        self.assertEqual((review["agent"], review["model"], review["effort"]), ("claude", "claude-sonnet-5-5", "high"))
        fallback = self.run_flow("route", "--run", run, "--role", "review", "--fallback")
        self.assertEqual(fallback["model"], "gpt-6.3-astra")
        self.run_flow("route", "--run", run, "--role", "design", expect=2)
        self.run_flow("triage", "--run", run, "--flags", '{"task_types": ["structural_refactor"]}')
        self.assertTrue(self.run_flow("route", "--run", run, "--role", "design")["skip"])
        self.run_flow("triage", "--run", run, "--flags",
                      '{"task_types": ["structural_refactor"], "design_unclear": true}')
        self.assertEqual(self.run_flow("route", "--run", run, "--role", "design")["model"], "claude-opus-5-5")
        build = self.run_flow("route", "--run", run, "--role", "build")
        self.assertEqual((build["model"], build["effort"]), ("gpt-6.3-astra", "xhigh"))
        second = self.run_flow("route", "--run", run, "--role", "second_review", "--writer", "gpt-6.3-astra")
        self.assertEqual(second["model"], "claude-opus-5-5")
        second = self.run_flow("route", "--run", run, "--role", "second_review", "--writer", "gpt-6.2-sol")
        self.assertEqual(second["model"], "gpt-6.3-astra")
        workflow = FLOW.load_workflow()
        text = json.dumps(workflow["tiers"]) + json.dumps(workflow["critical"]) + json.dumps(workflow["reviewers"])
        for effort in workflow["forbidden_efforts"]:
            self.assertNotIn(f'"effort": "{effort}"', text)
        self.assertNotIn("gpt-6.2-astra", WORKFLOW_TEXT())

    def test_context_pack_lists_instructions_and_skips_secrets(self):
        run = self.init()
        (self.repo / ".env").write_text("TOKEN=do-not-read\n")
        result = self.run_flow("context", "--run", run, "--paths", "src/app.py", ".env", "missing.py")
        text = Path(result["context"]).read_text()
        self.assertIn("- AGENTS.md", text)
        self.assertIn("src/app.py (1 lines)", text)
        self.assertIn("missing.py (missing)", text)
        self.assertNotIn(".env (", text)
        self.assertNotIn("do-not-read", text)
        self.assertIn("python -m pytest", text)

    def test_candidate_fingerprint_and_delta(self):
        run = self.init()
        empty = self.run_flow("candidate", "--run", run)
        self.assertEqual(empty["files"], [])
        (self.repo / "src" / "app.py").write_text("print('b')\n")
        (self.repo / "src" / "new.py").write_text("x = 1\n")
        first = self.run_flow("candidate", "--run", run)
        self.assertEqual(sorted(first["files"]), ["src/app.py", "src/new.py"])
        self.assertIn("print('b')", Path(first["candidate_diff"]).read_text())
        again = self.run_flow("candidate", "--run", run)
        self.assertTrue(again["unchanged_since_last"])
        self.assertEqual(again["fingerprint"], first["fingerprint"])
        (self.repo / "src" / "new.py").write_text("x = 2\n")
        second = self.run_flow("candidate", "--run", run)
        delta = Path(second["delta_diff"]).read_text()
        self.assertIn("+x = 2", delta)
        self.assertNotIn("print('b')", delta)
        status = subprocess.run(["git", "-C", str(self.repo), "diff", "--cached", "--name-only"],
                                capture_output=True, text=True, check=True).stdout
        self.assertEqual(status, "", "the real index must stay untouched")

    def test_record_and_status(self):
        run = self.init()
        self.run_flow("record", "--run", run, "--key", "dispatch.build", "--value", "d-1")
        self.run_flow("record", "--run", run, "--key", "fix_round", "--value", "1")
        status = self.run_flow("status", "--run", run)
        self.assertEqual(status["records"], {"dispatch": {"build": "d-1"}, "fix_round": 1})
        self.run_flow("status", "--run", "cf-unknown", expect=2)

    def test_packets_checks_and_acceptance_gate(self):
        result = self.run_flow("init", "--objective", "fix label", "--check", "test -f src/app.py")
        run = result["run"]
        self.run_flow("triage", "--run", run, "--flags", '{"new_tests": true}')
        self.run_flow("packet", "--run", run, "--role", "build", "--scope", "src/", expect=2)
        self.run_flow("context", "--run", run)
        self.run_flow("packet", "--run", run, "--role", "build", expect=2)
        build = Path(self.run_flow("packet", "--run", run, "--role", "build", "--scope", "src/")["packet"]).read_text()
        self.assertIn("context.md", build)
        self.assertIn("`test -f src/app.py`", build)
        self.run_flow("packet", "--run", run, "--role", "review", expect=2)
        (self.repo / "src" / "app.py").write_text("print('b')\n")
        checks = self.run_flow("checks", "--run", run)
        self.assertTrue(checks["passed"])
        self.assertIn("exit: 0", Path(checks["log"]).read_text())
        fp = self.run_flow("candidate", "--run", run)["fingerprint"]
        self.assertEqual(checks["fingerprint"], fp)
        review = Path(self.run_flow("packet", "--run", run, "--role", "review")["packet"]).read_text()
        self.assertIn(fp, review)
        gate = self.run_flow("accept", "--run", run)
        self.assertFalse(gate["accepted"])
        self.assertEqual(len(gate["missing"]), 1)
        self.run_flow("verdict", "--run", run, "--reviewer", "primary", "--verdict", "PASS", "--fingerprint", fp)
        self.assertTrue(self.run_flow("accept", "--run", run)["accepted"])
        (self.repo / "src" / "app.py").write_text("print('c')\n")
        late = self.run_flow("accept", "--run", run)
        self.assertFalse(late["accepted"])
        self.assertIn("workspace changed after the last candidate", late["missing"])
        findings = Path(self.tmp.name) / "findings.md"
        findings.write_text("- high src/app.py:1 wrong output")
        self.run_flow("candidate", "--run", run)
        rereview = Path(self.run_flow("packet", "--run", run, "--role", "review",
                                      "--findings", str(findings))["packet"]).read_text()
        self.assertIn("delta.diff", rereview)
        self.assertIn("wrong output", rereview)

    def test_failing_checks_block_acceptance(self):
        run = self.run_flow("init", "--objective", "x", "--check", "exit 3")["run"]
        self.run_flow("triage", "--run", run, "--flags", '{"known_fix": true, "deterministic_check": true}')
        self.assertFalse(self.run_flow("checks", "--run", run)["passed"])
        self.run_flow("candidate", "--run", run)
        gate = self.run_flow("accept", "--run", run)
        self.assertEqual(gate["missing"], ["passing checks on the frozen candidate"])


def WORKFLOW_TEXT():
    return FLOW.WORKFLOW.read_text()


if __name__ == "__main__":
    unittest.main()
