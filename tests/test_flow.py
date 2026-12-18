"""Checks for the policy 8 Run helper."""
import io
import json
import os
import shutil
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
            code = FLOW.main(["--coordinator", "owner", "--repo", str(self.repo), *args])
        self.assertEqual(code, expect, err.getvalue())
        return json.loads(out.getvalue() if expect == 0 else err.getvalue())

    def init(self, *options, check="test -f src/app.py"):
        run = self.run_flow("init", "--objective", "fix label", "--owner", "owner",
                            "--scope", "src", "--check", check, *options)["run"]
        self.record(run, "coverage", [1])
        self.record(run, "environment", "test-env")
        self.record(run, "orca_run", "native-run")
        return run

    def record(self, run, key, value):
        self.run_flow("record", "--run", run, "--key", key, "--value", json.dumps(value))

    def triage(self, run, **flags):
        return self.run_flow("triage", "--run", run, "--flags", json.dumps(flags))

    def small(self, run):
        return self.triage(run, known_fix=True, deterministic_check=True, files=1, write_scopes=1)

    def action(self, run):
        return self.run_flow("next", "--run", run)

    def accept(self, run):
        return self.run_flow("accept", "--run", run)

    def observe(self, run, action, event=None, expect=0, **data):
        return self.run_flow("observe", "--run", run, "--action", action, "--event",
                             event or FLOW.secrets.token_hex(6), "--data", json.dumps(data), expect=expect)

    def writer(self, run, session="writer", scope="src", release=True, expect=0,
               fail_at="start", error_contains=None, **extra):
        if expect:
            self.assertIn(fail_at, ("decide", "start"))
            self.assertTrue(error_contains, "expected error_contains when expect != 0")
            if fail_at == "decide":
                err = self.run_flow("decide", "--run", run, "--role", "build", "--scope", scope, expect=expect)
                self.assertIn(error_contains, err["error"])
                return
            dec = self.run_flow("decide", "--run", run, "--role", "build", "--scope", scope, expect=0)
            err = self.observe(run, "start", role="build", decision_id=dec["decision_id"],
                               dispatch="d-" + session, session=session,
                               scope=[scope], model=dec["selected"]["model"], effort=dec["selected"]["effort"],
                               approval="ok", expect=expect, **extra)
            self.assertIn(error_contains, err["error"])
            return
        dec = self.run_flow("decide", "--run", run, "--role", "build", "--scope", scope)
        self.observe(run, "start", role="build", decision_id=dec["decision_id"],
                     dispatch="d-" + session, session=session,
                     scope=[scope], model=dec["selected"]["model"], effort=dec["selected"]["effort"],
                     approval="ok", expect=0, **extra)
        if release:
            self.release(run, session)

    def release(self, run, session):
        self.observe(run, "release", result="PASS", session=session, dispatch="d-" + session, evidence="done")

    def freeze(self, run):
        if not (self.repo / "src/new.py").exists():
            (self.repo / "src/new.py").write_text("new")
        fp = self.run_flow("candidate", "--run", run)["fingerprint"]
        self.run_flow("checks", "--run", run)
        return fp

    def vote(self, run, fp, reviewer="primary", session=None, expect=0, verdict="PASS",
             start=True, qa=(), vote_error=0, fail_at="start", error_contains=None, **extra):
        session = session or reviewer
        role = FLOW.REVIEW[reviewer]
        if start:
            if expect:
                self.assertIn(fail_at, ("decide", "start"))
                self.assertTrue(error_contains, "expected error_contains when expect != 0")
            _, st = FLOW.load_run(run, self.repo)
            pending = next((d for d in st.get("decisions", {}).values()
                            if d.get("launch_state") == "pending" and d.get("role") == role
                            and d.get("fingerprint") == fp), None)
            if pending is None:
                d_args = ["decide", "--run", run, "--role", role, "--fingerprint", fp]
                if role == "second_review":
                    d_args += ["--writer", "gpt-6.3-astra"]
                if expect and fail_at == "decide":
                    err = self.run_flow(*d_args, expect=expect)
                    self.assertIn(error_contains, err["error"])
                    return
                dec = self.run_flow(*d_args, expect=0)
            else:
                self.assertFalse(expect and fail_at == "decide", "unexpected pending intent when expecting decide failure")
                dec = pending
            res = self.observe(run, "start", role=role, decision_id=dec["decision_id"],
                               session=session, dispatch="d-" + session,
                               model=dec["selected"]["model"], effort=dec["selected"]["effort"],
                               approval="approved", fingerprint=fp, expect=expect, **extra)
            if expect:
                self.assertIn(error_contains, res["error"])
                return
        if not expect:
            self.run_flow("verdict", "--run", run, "--reviewer", reviewer, "--verdict", verdict,
                          "--fingerprint", fp, "--dispatch", "d-" + session, "--session", session,
                          "--evidence", "done", *qa, expect=vote_error)

    def test_init_keeps_evidence_outside_the_worktree(self):
        run = self.init()
        path, state = FLOW.load_run(run, self.repo)
        self.assertIn(".git", path.parts)
        self.assertEqual((state["policy"], state["package_version"]), (8, "4.2.0"))
        self.assertEqual(FLOW._git(self.repo, "status", "--porcelain"), "")
        self.assertEqual(self.action(run)["state"], "INIT")

    def test_external_run_and_snapshot_isolation(self):
        root = Path(self.tmp.name).resolve() / "private"
        root.mkdir(mode=0o700)
        run_index = self.repo / ".git" / "coding-flow" / "run-index.json"
        def metadata():
            return {
                p: p.read_bytes()
                for p in (self.repo / ".git").rglob("*")
                if p.is_file() and p != run_index
            }
        initial = metadata()
        with patch.dict(os.environ, CODING_FLOW_EVIDENCE_ROOT=str(root)):
            self.assertEqual(self.run_flow("preflight", "--source-file", "src/app.py")["storage"], "external")
            self.assertFalse(list(root.rglob("run.json")))
            run = self.init()
            self.small(run)
            self.writer(run)
            self.freeze(run)
            self.assertTrue(self.accept(run)["accepted"])
            path, state = FLOW.load_run(run, self.repo)
            self.assertEqual(path.parents[2], root)
            self.assertTrue((path.parent / "objects").is_dir())
            self.assertTrue(run_index.is_file())
            self.assertEqual(metadata(), initial)
            (self.repo / "src/new.py").write_text("drift")
            self.assertEqual(self.action(run)["state"], "HOLD")
            self.assertEqual(metadata(), initial)
            other = root / "other"
            other.mkdir(mode=0o700)
            with patch.dict(os.environ, CODING_FLOW_EVIDENCE_ROOT=str(other)):
                shutil.copytree(path.parent, FLOW._runs_root(self.repo) / run)
                self.run_flow("status", "--run", run, expect=2)
        self.run_flow("status", "--run", str(path), expect=2)

    def test_reject_unsafe_external_storage(self):
        folder = Path(self.tmp.name).resolve()
        private = folder / "private"
        private.mkdir(mode=0o700)
        link = folder / "linked"
        link.symlink_to(private, target_is_directory=True)
        public = folder / "public"
        public.mkdir()
        public.chmod(0o755)
        for bad in ("", "relative", self.repo, self.repo / ".git", public, link, folder / "missing"):
            with self.subTest(bad=bad), patch.dict(os.environ, CODING_FLOW_EVIDENCE_ROOT=str(bad)):
                self.run_flow("preflight", expect=2)
        with patch.dict(os.environ, CODING_FLOW_EVIDENCE_ROOT=str(private)):
            FLOW._runs_root(self.repo).symlink_to(self.repo, target_is_directory=True)
            self.run_flow("preflight", expect=2)

    def test_triage_tiers(self):
        run = self.init()
        self.assertEqual(self.small(run)["tier"], "S")
        self.assertEqual(self.triage(run, new_tests=True)["tier"], "M")
        self.assertEqual(self.triage(run, write_scopes=2)["tier"], "L")
        self.assertTrue(self.run_flow("route", "--run", run, "--role", "design")["skip"])
        self.triage(run, design_unclear=True)
        self.assertEqual(self.action(run)["next_actions"][0]["model"], "claude-opus-5-5")

    def test_triage_override_rules(self):
        run = self.init()
        self.assertEqual(self.triage(run)["tier"], "M")
        self.run_flow("triage", "--run", run, "--flags", "{}", "--tier", "S", expect=2)
        self.assertEqual(self.small(run)["tier"], "M")

    def test_routes_use_astra_63_and_never_forbidden_efforts(self):
        run = self.init()
        self.small(run)
        self.assertTrue(self.run_flow("route", "--run", run, "--role", "review")["skip"])
        self.triage(run, feature=True)
        fallback = self.run_flow("route", "--run", run, "--role", "review", "--fallback")
        self.assertEqual(fallback["model"], "gpt-6.3-astra")
        for effort in FLOW.load_workflow()["forbidden_efforts"]:
            self.assertNotIn(f'"effort": "{effort}"', FLOW.WORKFLOW.read_text())

    def test_context_pack_lists_instructions_and_skips_secrets(self):
        run = self.init()
        result = self.run_flow("context", "--run", run, "--paths", "src/app.py", ".env", "missing.py")
        text = Path(result["context"]).read_text()
        for value in ("AGENTS.md", "src/app.py (1 lines)", "missing.py (missing)", "test -f src/app.py"):
            self.assertIn(value, text)
        self.assertNotIn("- .env (", text)

    def test_record_and_status(self):
        run = self.init()
        self.record(run, "dispatch.build", "d-1")
        self.assertEqual(self.run_flow("status", "--run", run)["records"]["dispatch"]["build"], "d-1")
        self.run_flow("status", "--run", "cf-unknown", expect=2)

    def test_packets_checks_and_acceptance_gate(self):
        run = self.init()
        self.triage(run, browser_change=True)
        self.run_flow("context", "--run", run)
        self.run_flow("packet", "--run", run, "--role", "build", expect=2)
        packet = self.run_flow("packet", "--run", run, "--role", "build", "--scope", "src")
        self.assertIn("context.md", Path(packet["packet"]).read_text())
        self.writer(run)
        fp = self.freeze(run)
        self.run_flow("packet", "--run", run, "--role", "review", expect=2)
        packet = self.run_flow("packet", "--run", run, "--role", "review", "--browser", "localhost")
        self.assertIn(fp, Path(packet["packet"]).read_text())
        self.vote(run, fp, vote_error=2)
        self.assertFalse(self.accept(run)["accepted"])
        with patch.object(FLOW.time, "time", return_value=100):
            self.vote(run, fp, start=False, qa=("--qa", "qa-1", "--qa-until", "101"))
            self.assertTrue(self.accept(run)["accepted"])
        self.assertEqual(self.action(run)["state"], "BLOCKED")

    def test_failing_checks_block_acceptance(self):
        run = self.init(check="exit 3")
        self.small(run)
        self.writer(run)
        self.freeze(run)
        self.assertEqual(self.action(run)["state"], "FAIL")
        self.assertFalse(self.accept(run)["accepted"])

    def test_control_next(self):
        run = self.init()
        self.small(run)
        self.assertEqual(self.action(run)["next_actions"][0]["model"], "gpt-6.2-sol")
        run = self.init("--experiment", "astra_build")
        self.small(run)
        action = self.action(run)["next_actions"][0]
        self.assertEqual((action["model"], action["effort"]), ("gpt-6.3-astra", "medium"))
        self.assertEqual(action["execution"], "delegated")
        self.run_flow("triage", "--run", run, "--flags", '{"task_types":["unknown"]}', expect=2)
        self.assertEqual(self.action(run)["state"], "HOLD")

    def test_policy_binding(self):
        run = self.init()
        path, state = FLOW.load_run(run, self.repo)
        state["policy"] = 6
        FLOW.save_run(path, state)
        self.assertIn("4.0.1", self.run_flow("status", "--run", run, expect=2)["error"])
        state["policy"] = 7
        FLOW.save_run(path, state)
        self.assertIn("4.1.0", self.run_flow("status", "--run", run, expect=2)["error"])
        state["policy"] = 8
        state["workflow_sha256"] = "wrong"
        FLOW.save_run(path, state)
        self.assertIn("HOLD", self.run_flow("status", "--run", run, expect=2)["error"])

    def test_dirty_scope(self):
        app = self.repo / "src/app.py"
        app.write_text("staged")
        git(self.repo, "add", "src/app.py")
        app.write_text("unstaged")
        (self.repo / "notes").write_text("mine")
        run = self.init()
        self.small(run)
        self.writer(run)
        (self.repo / "src/new.py").write_text("new")
        self.freeze(run)
        self.assertEqual(self.action(run)["state"], "ACCEPTED")
        self.assertEqual(self.run_flow("status", "--run", run)["latest_candidate"]["files"], ["src/new.py"])
        self.assertEqual(app.read_text(), "unstaged")
        self.assertEqual(FLOW._git(self.repo, "show", ":src/app.py"), "staged")
        app.write_text("changed")
        self.assertEqual(self.action(run)["state"], "HOLD")
        self.run_flow("candidate", "--run", run, expect=2)
        app.write_text("unstaged")
        (self.repo / "notes").write_text("other")
        self.run_flow("candidate", "--run", run, expect=2)

    def test_critical(self):
        run = self.init("--experiment", "parallel_review")
        self.small(run)
        self.triage(run, task_types=["auth_billing_permissions"])
        self.assertEqual(self.small(run)["tier"], "L")
        build = self.run_flow("route", "--run", run, "--role", "build", "--task-type", "ordinary")
        self.assertEqual((build["model"], build["effort"]), ("gpt-6.3-astra", "xhigh"))
        self.run_flow("route", "--run", run, "--role", "second_review", expect=2)
        for role in ("review", "second_review"):
            self.run_flow("route", "--run", run, "--role", role, "--fallback", expect=2)
        self.writer(run)
        fp = self.freeze(run)
        self.assertTrue(self.action(run)["parallel_allowed"])
        self.vote(run, "invalid", expect=2, fail_at="decide", error_contains="fingerprint mismatch")
        self.vote(run, fp, session="writer", expect=2, fail_at="start", error_contains="reused across roles")
        self.vote(run, fp, "second")
        self.assertFalse(self.accept(run)["accepted"])
        self.vote(run, fp, session="second", expect=2, fail_at="start", error_contains="reused across roles")
        self.vote(run, fp)
        self.assertTrue(self.accept(run)["accepted"])

    def test_candidate_fingerprint_and_delta(self):
        run = self.init("--experiment", "delta_review")
        self.triage(run, new_tests=True)
        self.run_flow("context", "--run", run)
        self.writer(run)
        fp = self.freeze(run)
        self.vote(run, fp, verdict="FAIL")
        self.run_flow("checks", "--run", run, expect=2)
        self.observe(run, "fix", event="fix-1")
        self.assertTrue(self.observe(run, "fix", event="fix-1")["duplicate"])
        self.writer(run)
        (self.repo / "src/app.py").write_text("print('b')")
        second = self.freeze(run)
        self.assertNotEqual(fp, second)
        findings = Path(self.tmp.name) / "findings.md"
        findings.write_text("wrong output")
        for session in ("primary", "replacement"):
            packet = self.run_flow("packet", "--run", run, "--role", "review", "--session", session,
                                   "--findings", str(findings))
            text = Path(packet["packet"]).read_text()
            self.assertEqual("delta.diff" in text, session == "primary")
            self.assertIn("wrong output", text)
        self.vote(run, fp, expect=2, fail_at="decide", error_contains="fingerprint mismatch")
        self.vote(run, second)
        path, _ = FLOW.load_run(run, self.repo)
        before = path.read_bytes()
        for _ in range(2):
            self.assertEqual(self.action(run)["next_actions"], [])
        self.assertEqual(path.read_bytes(), before)
        self.assertTrue(self.accept(run)["accepted"])

    def test_drift_and_guard(self):
        run = self.init(check="echo changed >src/app.py")
        self.small(run)
        self.writer(run)
        app = self.repo / "src/app.py"
        for value in ("SENSITIVE_MARKER", "binary\0data"):
            app.write_text(value)
            self.run_flow("candidate", "--run", run, expect=2)
        app.write_text("safe")
        self.freeze(run)
        self.assertFalse(self.accept(run)["accepted"])
        path, state = FLOW.load_run(run, self.repo)
        self.assertFalse(state["check_runs"][-1]["passed"])
        for item in path.parent.rglob("*"):
            if item.is_file():
                self.assertNotIn(b"SENSITIVE_MARKER", item.read_bytes())

    def test_recovery_and_scope(self):
        run = self.init()
        self.triage(run, write_scopes=2)
        self.writer(run, scope="src/a", release=False, child="one")
        self.writer(run, "other", "src/a/b", release=False, expect=2, fail_at="decide",
                    error_contains="overlapping", child="two")
        self.observe(run, "recover", task="t", evidence="r", exited=True, expect=2)
        self.release(run, "writer")
        self.observe(run, "uncertain", request="x")
        self.assertEqual(self.action(run)["state"], "HOLD")
        self.run_flow("route", "--run", run, "--role", "build", expect=2)
        self.observe(run, "start", role="build", expect=2)
        self.observe(run, "settle", request="x", evidence="receipt")
        self.observe(run, "recover", task="t", evidence="r", exited=True)
        self.observe(run, "recover", task="t", evidence="r2", exited=True, expect=2)

    def test_parallel_review_barrier(self):
        run = self.init("--experiment", "parallel_review")
        self.triage(run, task_types=["data_loss"])
        self.writer(run)
        fp = self.freeze(run)
        dec2 = self.run_flow("decide", "--run", run, "--role", "second_review",
                             "--writer", "gpt-6.3-astra", "--fingerprint", fp)
        self.observe(run, "start", role="second_review", decision_id=dec2["decision_id"],
                     session="second", dispatch="d-second",
                     model="claude-opus-5-5", effort="high", approval="approved", fingerprint=fp)
        self.vote(run, fp, verdict="FAIL")
        self.observe(run, "fix", expect=2)
        self.vote(run, fp, "second", start=False)
        self.observe(run, "fix")
        self.assertEqual(self.action(run)["state"], "TRIAGED")

    def test_receipt_and_coverage(self):
        run = self.init()
        self.small(run)
        self.writer(run)
        self.freeze(run)
        self.run_flow("record", "--run", run, "--key", "coverage", "--value", "[]", expect=2)
        self.assertTrue(self.accept(run)["accepted"])
        self.record(run, "coverage", [1])
        self.record(run, "environment", "changed")
        self.assertEqual(self.action(run)["state"], "BLOCKED")

    def test_reclassify_active_writer(self):
        run = self.init()
        self.small(run)
        self.writer(run, release=False)
        self.triage(run, task_types=["auth_billing_permissions"])
        self.assertEqual(self.action(run)["state"], "HOLD")
        self.observe(run, "confirm", approval="new", expect=2)
        self.release(run, "writer")
        self.observe(run, "confirm", approval="new")
        self.assertEqual(self.action(run)["next_actions"][0]["effort"], "xhigh")

    def test_integration_preimage(self):
        run = self.init()
        self.triage(run, write_scopes=2)
        self.writer(run, "a", "src/app.py", child="child-a")
        self.writer(run, "b", "src/new.py", child="child-b")
        (self.repo / "src/app.py").write_text("updated")
        (self.repo / "src/new.py").write_text("added")
        self.run_flow("candidate", "--run", run, expect=2)
        self.observe(run, "integrated", fingerprint="wrong", evidence="receipt", expect=2)
        _, state = FLOW.load_run(run, self.repo)
        tree = FLOW.snapshot(state)[0]
        self.observe(run, "integrated", fingerprint=tree, evidence="receipt")
        (self.repo / "src/new.py").write_text("drift")
        self.run_flow("candidate", "--run", run, expect=2)
        self.assertEqual((self.repo / "src/new.py").read_text(), "drift")
        (self.repo / "src/new.py").write_text("added")
        self.assertEqual(self.freeze(run), tree)

    def test_fallback_and_identity(self):
        # Standard profile: when Sonnet is unavailable before build, paired planning routes build to Sol
        # so fresh Astra high can serve as fallback reviewer without self-reviewing.
        run = self.init()
        self.triage(run, feature=True)
        self.observe(run, "quota_block", quota_scope="model", model="claude-sonnet-5-5",
                     reason="usage_limit_reached", evidence="q-sonnet-std")
        self.writer(run)
        fp = self.freeze(run)
        dec = self.run_flow("decide", "--run", run, "--role", "review", "--fallback", "--fingerprint", fp)
        args = {"role": "review", "decision_id": dec["decision_id"], "session": "fresh",
                "dispatch": "d-fresh", "approval": "ok",
                "fingerprint": fp, "model": "gpt-6.3-astra", "effort": "high"}
        self.observe(run, "start", **args, fallback="429", expect=2)
        self.observe(run, "start", **args, fallback="transfer_denied")
        self.vote(run, fp, session="fresh", start=False)
        self.assertTrue(self.accept(run)["accepted"])

    def test_economy_fallback_and_identity(self):
        run = self.init("--profile", "economy")
        self.triage(run, feature=True)
        self.writer(run)
        fp = self.freeze(run)
        dec = self.run_flow("decide", "--run", run, "--role", "review", "--fallback", "--fingerprint", fp)
        args = {"role": "review", "decision_id": dec["decision_id"], "session": "fresh",
                "dispatch": "d-fresh", "approval": "ok",
                "fingerprint": fp, "model": "gpt-6.3-astra", "effort": "high"}
        self.observe(run, "start", **args, fallback="429", expect=2)
        self.observe(run, "start", **args, fallback="transfer_denied")
        self.vote(run, fp, session="fresh", start=False)
        self.assertTrue(self.accept(run)["accepted"])

    def test_begin_rejects_bad_fingerprint_and_overlapping_child_scope_directly(self):
        # 1. Direct begin() rejection of bad fingerprint using an already created review decision
        run = self.init()
        self.triage(run, feature=True)
        self.writer(run)
        fp = self.freeze(run)
        dec_r = self.run_flow("decide", "--run", run, "--role", "review", "--fingerprint", fp)
        err_fp = self.observe(run, "start", role="review", decision_id=dec_r["decision_id"],
                              session="s-rev", dispatch="d-rev",
                              model=dec_r["selected"]["model"], effort=dec_r["selected"]["effort"],
                              approval="approved", fingerprint="wrong-fp", expect=2)["error"]
        self.assertIn("require current passing checks", err_fp)
        # Complete run cleanly so repo has no unresolved writes
        self.observe(run, "start", role="review", decision_id=dec_r["decision_id"],
                     session="s-rev", dispatch="d-s-rev",
                     model=dec_r["selected"]["model"], effort=dec_r["selected"]["effort"],
                     approval="approved", fingerprint=fp)
        self.vote(run, fp, session="s-rev", start=False)
        self.assertTrue(self.accept(run)["accepted"])

        # 2. Direct begin() rejection of overlapping child scope / duplicate child ID using valid decisions
        git(self.repo, "add", ".")
        git(self.repo, "commit", "-qm", "after-part1")
        run2 = self.init()
        self.triage(run2, write_scopes=2)
        dec_a = self.run_flow("decide", "--run", run2, "--role", "build", "--scope", "src/a")
        dec_b = self.run_flow("decide", "--run", run2, "--role", "build", "--scope", "src/b")
        self.observe(run2, "start", role="build", decision_id=dec_a["decision_id"],
                     session="s-a", dispatch="d-a", scope=["src/a"], child="child-a",
                     model=dec_a["selected"]["model"], effort=dec_a["selected"]["effort"], approval="ok")
        err_ov = self.observe(run2, "start", role="build", decision_id=dec_b["decision_id"],
                              session="s-b", dispatch="d-b", scope=["src/a/sub"], child="child-b",
                              model=dec_b["selected"]["model"], effort=dec_b["selected"]["effort"],
                              approval="ok", expect=2)["error"]
        self.assertIn("overlapping", err_ov)
        err_dup_child = self.observe(run2, "start", role="build", decision_id=dec_b["decision_id"],
                                     session="s-b", dispatch="d-b", scope=["src/b"], child="child-a",
                                     model=dec_b["selected"]["model"], effort=dec_b["selected"]["effort"],
                                     approval="ok", expect=2)["error"]
        self.assertIn("overlapping", err_dup_child)

    def test_owner_and_inline(self):
        self.run_flow("init", "--owner", "test", "--objective", "x", "--check", "true",
                      "--scope", "src", "--experiment", "inline", expect=2)
        run = self.init()
        with redirect_stderr(io.StringIO()):
            self.assertEqual(FLOW.main(["--repo", str(self.repo), "--coordinator", "other",
                                        "next", "--run", run]), 2)

    def test_fix_budget(self):
        run = self.init(check="exit 1")
        self.small(run)
        for i in range(3):
            self.writer(run)
            (self.repo / "src/new.py").write_text(str(i))
            self.freeze(run)
            self.observe(run, "fix", expect=2 if i == 2 else 0)
        self.assertEqual(self.action(run)["state"], "HOLD")

    def test_unattributed_verdict(self):
        run = self.init()
        self.triage(run, feature=True)
        self.writer(run)
        fp = self.freeze(run)
        self.vote(run, fp, start=False, vote_error=2)
        self.assertFalse(self.accept(run)["accepted"])
        self.vote(run, fp)
        path, state = FLOW.load_run(run, self.repo)
        state["verdicts"][0]["session"] = "writer"
        FLOW.save_run(path, state)
        self.assertFalse(self.accept(run)["accepted"])

    def test_failed_handoff(self):
        run = self.init()
        self.small(run)
        self.writer(run, release=False)
        self.observe(run, "release", result="FAIL", session="writer", dispatch="d-writer",
                     evidence="failed", expect=2)
        self.run_flow("candidate", "--run", run, expect=2)
        self.assertFalse(self.accept(run)["accepted"])

    def test_review_specific_deltas(self):
        run = self.init("--experiment", "delta_review")
        self.triage(run, task_types=["concurrency"])
        self.run_flow("context", "--run", run)
        for i, reviewer in enumerate(("primary", "second", None)):
            self.writer(run)
            (self.repo / "src/new.py").write_text(f"revision{i}\n")
            fp = self.freeze(run)
            if reviewer:
                self.vote(run, fp, reviewer, verdict="FAIL")
                self.observe(run, "fix")
        findings = Path(self.tmp.name) / "findings.md"
        findings.write_text("check regression")
        for i, reviewer in enumerate(("primary", "second")):
            packet = self.run_flow("packet", "--run", run, "--role", "review", "--reviewer", reviewer,
                                   "--session", reviewer, "--findings", str(findings))
            diff = Path(Path(packet["packet"]).read_text().split("Review: ")[1].split(" (fingerprint")[0])
            self.assertIn(f"-revision{i}", diff.read_text())
            self.assertIn("+revision2", diff.read_text())

    def inline_run(self, tier="s", *, context="reusable", model="gpt-6.3-astra", effort="high",
                   check="test -f src/app.py"):
        return self.init("--experiment", "astra_build", "--experiment", "inline_" + tier,
                         "--trusted-local", "--inline-context", context,
                         "--conductor-model", model, "--conductor-effort", effort,
                         "--source-file", "src/app.py", check=check)

    def start_inline(self, run, expect=0, **changes):
        data = {"session": "owner", "approval": "approved", "model": "gpt-6.3-astra", "effort": "high"}
        self.observe(run, "inline", expect=expect, **{**data, **changes})

    def test_inline_s_freeze_and_drift(self):
        run = self.inline_run()
        self.small(run)
        spec = self.run_flow("route", "--run", run, "--role", "build")
        self.assertEqual((spec["execution"], spec["effort"]), ("inline", "high"))
        self.assertNotIn("worker_start_flags", spec)
        self.start_inline(run, session="other", expect=2)
        self.start_inline(run)
        self.start_inline(run, expect=2)
        self.run_flow("checks", "--run", run, expect=2)
        self.run_flow("record", "--run", run, "--key", "coverage", "--value", "[]", expect=2)
        app = self.repo / "src/app.py"
        app.write_text("fixed")
        fp = self.run_flow("candidate", "--run", run)["fingerprint"]
        _, state = FLOW.load_run(run, self.repo)
        self.assertEqual(state["actors"][0]["released"], fp)
        self.assertIsNone(state["actors"][0]["dispatch"])
        self.assertFalse(self.accept(run)["accepted"])
        self.run_flow("checks", "--run", run)
        self.assertTrue(self.accept(run)["accepted"])
        app.write_text("stale")
        self.assertEqual(self.action(run)["state"], "HOLD")

    def test_inline_m_requires_independent_qa(self):
        run = self.inline_run("m")
        self.triage(run, write_scopes=1, browser_change=True)
        self.start_inline(run)
        fp = self.freeze(run)
        self.assertFalse(self.accept(run)["accepted"])
        self.vote(run, fp, session="owner", expect=2, fail_at="start",
                  error_contains="conductor cannot act as a worker")
        self.vote(run, fp, vote_error=2)
        self.vote(run, fp, start=False, qa=("--qa", "browser", "--qa-until", "4102444800"))
        self.assertTrue(self.accept(run)["accepted"])

    def test_inline_eligibility(self):
        for run in (self.inline_run(context="long"), self.inline_run(model="gpt-6.2-sol"),
                    self.inline_run(effort="medium"), self.inline_run("m"),
                    self.init("--experiment", "inline_s"),
                    self.init("--experiment", "astra_build", "--experiment", "inline_s")):
            self.small(run)
            self.assertEqual(self.action(run)["next_actions"][0]["execution"], "delegated")
            self.start_inline(run, expect=2)

    def test_inline_reclassification(self):
        run = self.inline_run()
        self.small(run)
        self.start_inline(run)
        (self.repo / "src/app.py").write_text("preserved")
        self.triage(run, task_types=["auth_billing_permissions"])
        self.assertEqual(self.action(run)["state"], "HOLD")
        self.observe(run, "confirm", approval="new", expect=2)
        self.observe(run, "release", dispatch=None, session="owner", result="STOPPED", evidence="stopped")
        self.observe(run, "confirm", approval="new")
        self.start_inline(run, expect=2)
        self.assertEqual(self.action(run)["next_actions"][0]["effort"], "xhigh")
        self.writer(run)
        fp = self.freeze(run)
        self.vote(run, fp)
        self.assertFalse(self.accept(run)["accepted"])
        self.vote(run, fp, "second")
        self.assertTrue(self.accept(run)["accepted"])

    def test_inline_protects_check_expectation(self):
        check = self.repo / "src/check.py"
        check.write_text("from app import label\nassert label == 'OK'\n")
        git(self.repo, "add", "src/check.py")
        git(self.repo, "commit", "-qm", "original expectation")
        run = self.inline_run(check="python3 -B src/check.py")
        self.small(run)
        self.start_inline(run)
        (self.repo / "src/app.py").write_text("label = 'NO'\n")
        check.write_text("from app import label\nassert label == 'NO'\n")
        self.run_flow("candidate", "--run", run, expect=2)
        self.assertEqual(self.action(run)["state"], "HOLD")
        self.assertEqual(self.run_flow("status", "--run", run)["tier"], "M")
        self.run_flow("checks", "--run", run, expect=2)
        self.observe(run, "confirm", approval="expanded")
        self.writer(run)
        fp = self.freeze(run)
        self.assertFalse(self.accept(run)["accepted"])
        self.vote(run, fp, verdict="FAIL")
        self.assertEqual(self.action(run)["state"], "FAIL")

    def test_inline_m_fix_rechecks_and_reuses_owner(self):
        run = self.inline_run("m")
        self.triage(run, feature=True, write_scopes=1)
        self.start_inline(run)
        fp = self.freeze(run)
        self.vote(run, fp, verdict="FAIL")
        self.observe(run, "fix")
        self.start_inline(run)
        (self.repo / "src/new.py").write_text("fixed")
        next_fp = self.freeze(run)
        self.assertNotEqual(fp, next_fp)
        self.vote(run, fp, expect=2, fail_at="decide", error_contains="fingerprint mismatch")
        self.assertFalse(self.accept(run)["accepted"])
        self.vote(run, next_fp)
        self.assertTrue(self.accept(run)["accepted"])

    def test_inline_uncertainty_and_foreign_changes(self):
        run = self.inline_run()
        self.small(run)
        self.observe(run, "uncertain", request="pending")
        self.start_inline(run, expect=2)
        self.observe(run, "settle", request="pending", evidence="settled")
        (self.repo / "src/app.py").write_text("foreign change")
        self.start_inline(run, expect=2)

    def test_inline_body_with_embedded_test(self):
        run = self.inline_run()
        self.small(run)
        self.start_inline(run)
        (self.repo / "src/app.py").write_text("def test_example():\n    assert True\n")
        self.run_flow("candidate", "--run", run, expect=2)
        self.assertEqual(self.run_flow("status", "--run", run)["tier"], "M")

    def test_inline_approval_and_release(self):
        run = self.inline_run()
        self.small(run)
        self.start_inline(run, approval="", expect=2)
        self.start_inline(run, effort="medium", expect=2)
        self.start_inline(run)
        self.observe(run, "release", session="owner", dispatch=None, evidence="self", result="PASS", expect=2)
        self.observe(run, "start", role="build", dispatch="b", session="worker", model="gpt-6.3-astra",
                     approval="ok", scope=["src"], effort="high", expect=2)
        self.assertEqual(self.action(run)["state"], "BUILDING")
