"""Policy 8 (Adaptive Balanced Routing) tests and regression suite."""
import io
import json
import os
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "skills" / "coding-flow" / "scripts" / "flow.py"
SPEC = spec_from_file_location("coding_flow_policy8", SCRIPT)
FLOW = module_from_spec(SPEC)
SPEC.loader.exec_module(FLOW)


def git(repo, *args):
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


class Policy8Base(unittest.TestCase):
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
        (self.repo / "src" / "other.py").write_text("print('other')\n")
        (self.repo / "tests").mkdir()
        (self.repo / "tests" / "test_app.py").write_text("assert True\n")
        (self.repo / ".gitignore").write_text(".env\n")
        git(self.repo, "add", ".")
        git(self.repo, "commit", "-qm", "base")
        self.home = Path(self.tmp.name) / "home"
        self.home.mkdir()
        self._extra_repos = []
        self.patch = patch.object(FLOW.Path, "home", return_value=self.home)
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        self.tmp.cleanup()

    def _new_repo(self, name):
        repo = Path(self.tmp.name) / name
        repo.mkdir()
        git(repo, "init", "-q")
        git(repo, "config", "user.email", "test@example.invalid")
        git(repo, "config", "user.name", "Test")
        (repo / "AGENTS.md").write_text("rules\n")
        (repo / "src").mkdir()
        (repo / "src" / "app.py").write_text("print('a')\n")
        (repo / "src" / "other.py").write_text("print('other')\n")
        (repo / "tests").mkdir()
        (repo / "tests" / "test_app.py").write_text("assert True\n")
        git(repo, "add", ".")
        git(repo, "commit", "-qm", "base")
        self._extra_repos.append(repo)
        return repo

    def run_flow(self, *args, expect=0, repo=None):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = FLOW.main(["--coordinator", "owner", "--repo", str(repo or self.repo), *args])
        self.assertEqual(code, expect, f"stdout={out.getvalue()} stderr={err.getvalue()}")
        return json.loads(out.getvalue() if expect == 0 else err.getvalue())

    def init(self, *options, scope=("src",), check="test -f src/app.py", expect=0, repo=None):
        res = self.run_flow(
            "init", "--objective", "fix label", "--owner", "owner",
            "--scope", *scope, "--check", check, *options, expect=expect, repo=repo,
        )
        if expect != 0:
            return res
        run = res["run"]
        self.record(run, "coverage", [1], repo=repo)
        self.record(run, "environment", "test-env", repo=repo)
        self.record(run, "orca_run", "native-run", repo=repo)
        return run

    def record(self, run, key, value, repo=None):
        return self.run_flow("record", "--run", run, "--key", key, "--value", json.dumps(value), repo=repo)

    def triage(self, run, expect=0, repo=None, **flags):
        return self.run_flow("triage", "--run", run, "--flags", json.dumps(flags), expect=expect, repo=repo)

    def small(self, run, **extra):
        flags = dict(known_fix=True, deterministic_check=True, files=1, write_scopes=1)
        flags.update(extra)
        return self.triage(run, **flags)

    def route(self, run, role, *extra, expect=0, repo=None):
        return self.run_flow("route", "--run", run, "--role", role, *extra, expect=expect, repo=repo)

    def observe(self, run, action, event=None, expect=0, repo=None, **data):
        return self.run_flow(
            "observe", "--run", run, "--action", action,
            "--event", event or FLOW.secrets.token_hex(6),
            "--data", json.dumps(data), expect=expect, repo=repo,
        )

    def decide(self, run, role, *extra, expect=0, repo=None):
        return self.run_flow("decide", "--run", run, "--role", role, *extra, expect=expect, repo=repo)

    def start_worker(self, run, dec, session, dispatch=None, scope=None, fingerprint=None,
                     model_verified_evidence=None, expect=0, repo=None, **extra):
        dispatch = dispatch or f"d-{session}"
        data = {
            "role": dec["role"],
            "decision_id": dec["decision_id"],
            "dispatch": dispatch,
            "session": session,
            "agent": dec["selected"]["agent"],
            "model": dec["selected"]["model"],
            "effort": dec["selected"]["effort"],
            "approval": "ok",
        }
        if scope is not None:
            data["scope"] = scope
        if fingerprint is not None:
            data["fingerprint"] = fingerprint
        if model_verified_evidence is not None:
            data["model_verified_evidence"] = model_verified_evidence
        data.update(extra)
        return self.observe(run, "start", expect=expect, repo=repo, **data)


class Stage1PolicyConfigTests(Policy8Base):
    def test_stage1_policy8_version_and_init_defaults(self):
        run = self.init()
        _, state = FLOW.load_run(run, self.repo)
        self.assertEqual((state["policy"], state["package_version"]), (8, "4.2.0"))
        self.assertEqual(state["profile"], "standard")
        self.assertIsNone(state["agy_approval"])
        self.assertEqual(state["origin_run"], run)
        self.assertEqual(state["origin_tree"], state["baseline"]["tree"])
        wf = FLOW.load_workflow()
        self.assertEqual(wf["version"], 8)
        self.assertEqual(wf["mode"], "adaptive-balanced-routing")

    def test_stage1_policy7_run_rejected_with_v410_hold(self):
        run = self.init()
        path, state = FLOW.load_run(run, self.repo)
        state["policy"] = 7
        FLOW.save_run(path, state)
        err = self.run_flow("status", "--run", run, expect=2)["error"]
        self.assertIn("HOLD", err)
        self.assertIn("4.1.0", err)
        state["policy"] = 6
        FLOW.save_run(path, state)
        err6 = self.run_flow("status", "--run", run, expect=2)["error"]
        self.assertIn("HOLD", err6)
        self.assertIn("4.0.1", err6)

    def test_stage1_profile_and_agy_approval_pinned_in_binding(self):
        run = self.init("--profile", "economy", "--agy-approval", "agy-appr-1")
        path, state = FLOW.load_run(run, self.repo)
        self.assertEqual(state["profile"], "economy")
        self.assertEqual(state["agy_approval"], "agy-appr-1")
        # Tampering profile breaks binding
        state["profile"] = "standard"
        FLOW.save_run(path, state)
        self.assertIn("HOLD", self.run_flow("status", "--run", run, expect=2)["error"])
        # Restore profile, tamper agy_approval -> breaks binding
        state["profile"] = "economy"
        state["agy_approval"] = "agy-appr-2"
        FLOW.save_run(path, state)
        self.assertIn("HOLD", self.run_flow("status", "--run", run, expect=2)["error"])
        # Invalid agy approval value rejected at init
        self.init("--agy-approval", "none", expect=2)

    def test_stage1_reject_experiments_with_economy_profile(self):
        for exp in ("inline_s", "inline_m", "parallel_review", "delta_review", "astra_build"):
            with self.subTest(experiment=exp):
                self.init("--profile", "economy", "--experiment", exp, expect=2)

    def test_stage1_agy_excluded_without_approval(self):
        run = self.init()
        self.triage(run, feature=True)
        rev = self.route(run, "review")
        self.assertEqual((rev["agent"], rev["model"], rev["effort"]), ("claude", "claude-sonnet-5-5", "high"))
        econ = self.init("--profile", "economy", scope=("src/app.py",))
        self.small(econ)
        bld = self.route(econ, "build")
        self.assertEqual((bld["agent"], bld["model"], bld["effort"]), ("codex", "gpt-6.2-sol", "medium"))


class Stage2RoutingTests(Policy8Base):
    def test_stage2_routing_matrix_all_tiers_profiles_ui_and_agy(self):
        cases = [
            # (profile, agy, scope, flags, expected_build, expected_review, expected_second)
            ("standard", False, ("src",), dict(known_fix=True, deterministic_check=True, files=1, write_scopes=1),
             ("codex", "gpt-6.2-sol", "medium"), "SKIP", "SKIP"),
            ("standard", True, ("src",), dict(known_fix=True, deterministic_check=True, files=1, write_scopes=1),
             ("codex", "gpt-6.2-sol", "medium"), "SKIP", "SKIP"),
            ("economy", False, ("src/app.py",), dict(known_fix=True, deterministic_check=True, files=1, write_scopes=1),
             ("codex", "gpt-6.2-sol", "medium"), "SKIP", "SKIP"),
            ("economy", True, ("src/app.py",), dict(known_fix=True, deterministic_check=True, files=1, write_scopes=1),
             ("antigravity", "gemini-4-hydrogen", "high"), ("claude", "claude-sonnet-5-5", "high"), "SKIP"),
            ("standard", False, ("src",), dict(feature=True),
             ("codex", "gpt-6.3-astra", "medium"), ("claude", "claude-sonnet-5-5", "high"), "SKIP"),
            ("standard", True, ("src",), dict(feature=True),
             ("codex", "gpt-6.3-astra", "medium"), ("antigravity", "gemini-4-neon", "high"), "SKIP"),
            ("economy", False, ("src",), dict(feature=True),
             ("codex", "gpt-6.2-sol", "high"), ("claude", "claude-sonnet-5-5", "high"), "SKIP"),
            ("economy", True, ("src",), dict(feature=True),
             ("codex", "gpt-6.2-sol", "high"), ("antigravity", "gemini-4-neon", "high"), "SKIP"),
            ("standard", True, ("src",), dict(feature=True, browser_change=True),
             ("codex", "gpt-6.3-astra", "medium"), ("claude", "claude-sonnet-5-5", "high"), "SKIP"),
            ("economy", True, ("src",), dict(feature=True, browser_change=True),
             ("codex", "gpt-6.2-sol", "high"), ("claude", "claude-sonnet-5-5", "high"), "SKIP"),
            ("standard", False, ("src",), dict(complex_contract=True),
             ("codex", "gpt-6.3-astra", "high"), ("claude", "claude-sonnet-5-5", "high"), "SKIP"),
            ("standard", True, ("src",), dict(complex_contract=True),
             ("codex", "gpt-6.3-astra", "high"), ("antigravity", "gemini-4-neon", "high"), "SKIP"),
            ("economy", False, ("src",), dict(complex_contract=True),
             ("codex", "gpt-6.2-sol", "xhigh"), ("claude", "claude-sonnet-5-5", "high"), "SKIP"),
            ("economy", True, ("src",), dict(complex_contract=True),
             ("codex", "gpt-6.2-sol", "xhigh"), ("antigravity", "gemini-4-neon", "high"), "SKIP"),
            ("standard", True, ("src",), dict(complex_contract=True, browser_change=True),
             ("codex", "gpt-6.3-astra", "high"), ("claude", "claude-sonnet-5-5", "high"), "SKIP"),
            ("economy", True, ("src",), dict(complex_contract=True, browser_change=True),
             ("codex", "gpt-6.2-sol", "xhigh"), ("claude", "claude-sonnet-5-5", "high"), "SKIP"),
            ("standard", True, ("src",), dict(task_types=["auth_billing_permissions"]),
             ("codex", "gpt-6.3-astra", "xhigh"), ("claude", "claude-sonnet-5-5", "high"), ("claude", "claude-opus-5-5", "high")),
            ("economy", True, ("src",), dict(task_types=["auth_billing_permissions"], browser_change=True),
             ("codex", "gpt-6.3-astra", "xhigh"), ("claude", "claude-sonnet-5-5", "high"), ("claude", "claude-opus-5-5", "high")),
            ("standard", False, ("src",), dict(task_types=["data_loss"]),
             ("codex", "gpt-6.3-astra", "xhigh"), ("claude", "claude-sonnet-5-5", "high"), ("claude", "claude-opus-5-5", "high")),
        ]
        for profile, agy, scope, flags, exp_build, exp_rev, exp_sec in cases:
            with self.subTest(profile=profile, agy=agy, flags=flags):
                opts = ["--profile", profile]
                if agy:
                    opts += ["--agy-approval", "agy-ok"]
                run = self.init(*opts, scope=scope)
                self.triage(run, **flags)
                path, _ = FLOW.load_run(run, self.repo)
                before = path.read_bytes()
                bld = self.route(run, "build")
                self.assertEqual((bld["agent"], bld["model"], bld["effort"]), exp_build)
                self.assertIn("candidates", bld)
                self.assertIn("excluded", bld)
                self.assertEqual(
                    bld["worker_start_flags"],
                    f"--agent {exp_build[0]} --model {exp_build[1]} --effort {exp_build[2]}",
                )
                if exp_rev == "SKIP":
                    self.assertIsNone(bld.get("paired_review"))
                else:
                    pr = bld["paired_review"]["primary"]
                    self.assertEqual((pr["agent"], pr["model"], pr["effort"]), exp_rev)
                    if exp_sec != "SKIP":
                        sr = bld["paired_review"]["second"]
                        self.assertEqual((sr["agent"], sr["model"], sr["effort"]), exp_sec)
                # route must be strictly read-only
                self.assertEqual(path.read_bytes(), before)

    def test_stage2_agy_unapproved_excludes_neon_and_uses_sonnet(self):
        """Regression: AGY 전송 미승인 -> Neon을 제외하고 Sonnet high 검토."""
        run = self.init()
        self.triage(run, feature=True)
        rev = self.route(run, "review")
        self.assertEqual((rev["agent"], rev["model"], rev["effort"]), ("claude", "claude-sonnet-5-5", "high"))
        excluded_models = {e["model"]: e["reason"] for e in rev["excluded"]}
        self.assertIn("gemini-4-neon", excluded_models)
        self.assertIn("agy", excluded_models["gemini-4-neon"])

    def test_stage2_same_model_cannot_review_own_change_across_efforts(self):
        run = self.init()
        self.triage(run, feature=True)
        # Simulate Astra medium having written -> Astra high must be excluded from review
        path, state = FLOW.load_run(run, self.repo)
        state["actors"].append({
            "role": "build", "agent": "codex", "model": "gpt-6.3-astra", "effort": "medium",
            "session": "s-w", "dispatch": "d-w", "approval": "ok", "scope": ["src"],
            "epoch": 0, "released": "done", "wrote": True,
        })
        FLOW.save_run(path, state)
        rev = self.route(run, "review")
        excluded = {e["model"]: e["reason"] for e in rev["excluded"]}
        self.assertIn("gpt-6.3-astra", excluded)
        self.assertEqual(excluded["gpt-6.3-astra"], "same_model_as_writer")

    def test_stage2_agy_writer_excludes_gemini_review_and_optional_support(self):
        run = self.init("--profile", "economy", "--agy-approval", "agy-ok", scope=("src/app.py",))
        self.triage(run, feature=True, unknown_cause=True, local_search_narrowed=False)
        path, state = FLOW.load_run(run, self.repo)
        state["actors"].append({
            "role": "build", "agent": "antigravity", "model": "gemini-4-hydrogen", "effort": "high",
            "session": "s-h", "dispatch": "d-h", "approval": "ok", "scope": ["src/app.py"],
            "epoch": 0, "released": "done", "wrote": True,
        })
        FLOW.save_run(path, state)
        rev = self.route(run, "review")
        self.assertEqual((rev["agent"], rev["model"], rev["effort"]), ("claude", "claude-sonnet-5-5", "high"))
        excluded = {e["model"]: e["reason"] for e in rev["excluded"]}
        self.assertEqual(excluded.get("gemini-4-neon"), "agy_writer_excludes_gemini")
        sup = self.route(run, "support")
        self.assertTrue(sup["skip"])
        self.assertEqual(sup["reason"], "agy_writer_disables_support")

    def test_regression_economy_s_with_test_path_escalates_to_m(self):
        """Regression: 쓰기 범위에 테스트 경로가 있는 절약 구성 S -> Hydrogen 대신 Sol high의 M 조합 배정."""
        # Case A: write scope contains test path
        run = self.init("--profile", "economy", "--agy-approval", "agy-ok", scope=("src/app.py", "tests/test_app.py"))
        self.small(run)
        bld = self.route(run, "build")
        self.assertEqual(bld["effective_tier"], "M")
        self.assertEqual((bld["agent"], bld["model"], bld["effort"]), ("codex", "gpt-6.2-sol", "high"))
        self.assertEqual(bld["paired_review"]["primary"]["model"], "gemini-4-neon")
        # Case B: expected_files > 3 files
        run2 = self.init("--profile", "economy", "--agy-approval", "agy-ok", scope=("src",))
        self.small(run2, expected_files=["src/a.py", "src/b.py", "src/c.py", "src/d.py"])
        bld2 = self.route(run2, "build")
        self.assertEqual(bld2["effective_tier"], "M")
        self.assertEqual((bld2["agent"], bld2["model"], bld2["effort"]), ("codex", "gpt-6.2-sol", "high"))
        # Case C: directory scope with unspecified expected_files cannot identify files -> M
        run3 = self.init("--profile", "economy", "--agy-approval", "agy-ok", scope=("src",))
        self.small(run3)
        bld3 = self.route(run3, "build")
        self.assertEqual(bld3["effective_tier"], "M")
        self.assertEqual((bld3["agent"], bld3["model"], bld3["effort"]), ("codex", "gpt-6.2-sol", "high"))
        # Case D: standard S with directory scope is unchanged (stays S, Sol medium, no review)
        run4 = self.init("--profile", "standard", "--agy-approval", "agy-ok", scope=("src",))
        self.small(run4)
        bld4 = self.route(run4, "build")
        self.assertEqual(bld4["effective_tier"], "S")
        self.assertEqual((bld4["agent"], bld4["model"], bld4["effort"]), ("codex", "gpt-6.2-sol", "medium"))
        self.assertIsNone(bld4.get("paired_review"))


class Stage3QuotaTests(Policy8Base):
    def test_regression_s_sol_model_vs_codex_shared_vs_unknown_scope(self):
        """Regression: S 작성 전 Sol 단독, Codex 공유, 범위 불명 한도 -> 각각 Astra medium, HOLD, HOLD."""
        # 1. Sol model-only limit -> Astra medium
        run1 = self.init()
        self.small(run1)
        self.observe(run1, "quota_block", quota_scope="model", model="gpt-6.2-sol",
                     reason="usage_limit_reached", evidence="ev-sol-1")
        bld1 = self.route(run1, "build")
        self.assertEqual((bld1["agent"], bld1["model"], bld1["effort"]), ("codex", "gpt-6.3-astra", "medium"))

        # 2. Codex shared pool limit -> Run HOLD
        run2 = self.init()
        self.small(run2)
        self.observe(run2, "quota_block", quota_scope="pool", pool="codex_shared",
                     reason="usage_limit_reached", evidence="ev-pool-1")
        self.route(run2, "build", expect=2)
        self.assertEqual(self.run_flow("next", "--run", run2)["state"], "HOLD")

        # 3. Unknown scope Codex limit -> Run HOLD
        run3 = self.init()
        self.small(run3)
        self.observe(run3, "quota_block", quota_scope="unknown", provider="codex",
                     reason="spend_limit_reached", evidence="ev-unk-1")
        self.route(run3, "build", expect=2)
        self.assertEqual(self.run_flow("next", "--run", run3)["state"], "HOLD")

    def test_stage3_quota_scopes_and_new_evidence_clear(self):
        run = self.init("--agy-approval", "agy-ok")
        self.triage(run, feature=True)
        # Provider block on antigravity excludes Neon -> selects Sonnet
        self.observe(run, "quota_block", quota_scope="provider", provider="antigravity",
                     reason="model_unavailable", evidence="ev-agy-1", reset_at="2026-12-18T00:00:00+00:00")
        self.assertEqual(self.route(run, "review")["model"], "claude-sonnet-5-5")
        # Cannot clear by reusing the same evidence ID or omitting evidence
        self.observe(run, "quota_clear", quota_scope="provider", provider="antigravity",
                     evidence="ev-agy-1", expect=2)
        self.observe(run, "quota_clear", quota_scope="provider", provider="antigravity", expect=2)
        # Clear with new evidence restores Neon
        self.observe(run, "quota_clear", quota_scope="provider", provider="antigravity",
                     evidence="ev-agy-ok-2")
        self.assertEqual(self.route(run, "review")["model"], "gemini-4-neon")

        # Shared pool block on claude_shared blocks both Sonnet and Opus
        run_c = self.init()
        self.triage(run_c, task_types=["data_loss"], design_unclear=True)
        self.observe(run_c, "quota_block", quota_scope="pool", pool="claude_shared",
                     reason="spend_limit_reached", evidence="ev-cl-1")
        self.route(run_c, "design", expect=2)
        self.route(run_c, "review", expect=2)
        self.route(run_c, "second_review", "--writer", "gpt-6.3-astra", expect=2)

    def test_stage3_generic_429_and_disconnect_not_treated_as_quota(self):
        run = self.init("--agy-approval", "agy-ok")
        self.triage(run, feature=True)
        for bad_reason in ("429", "rate_limit", "disconnect", "network_error", "timeout", "policy_refusal"):
            with self.subTest(reason=bad_reason):
                self.observe(run, "quota_block", quota_scope="model", model="gemini-4-neon",
                             reason=bad_reason, evidence="ev-bad", expect=2)
        self.assertEqual(self.route(run, "review")["model"], "gemini-4-neon")

    def test_regression_ui_sonnet_blocked_before_build_pairs_sol_and_fresh_astra(self):
        """Regression: UI 변경 작성 전 Sonnet 차단 -> Neon을 건너뛰고 Sol 작성과 fresh Astra 검토·QA로 배정."""
        run = self.init("--agy-approval", "agy-ok")
        self.triage(run, feature=True, browser_change=True)
        self.observe(run, "quota_block", quota_scope="model", model="claude-sonnet-5-5",
                     reason="usage_limit_reached", evidence="ev-sonnet-1")
        bld = self.route(run, "build")
        self.assertEqual((bld["agent"], bld["model"], bld["effort"]), ("codex", "gpt-6.2-sol", "high"))
        self.assertEqual(bld["paired_review"]["primary"]["model"], "gpt-6.3-astra")
        self.assertEqual(bld["paired_review"]["primary"]["effort"], "high")
        self.assertTrue(bld["paired_review"]["reduced_independence"])

        # Same for L UI -> Sol xhigh + fresh Astra high
        run_l = self.init("--agy-approval", "agy-ok")
        self.triage(run_l, complex_contract=True, browser_change=True)
        self.observe(run_l, "quota_block", quota_scope="model", model="claude-sonnet-5-5",
                     reason="usage_limit_reached", evidence="ev-sonnet-2")
        bld_l = self.route(run_l, "build")
        self.assertEqual((bld_l["agent"], bld_l["model"], bld_l["effort"]), ("codex", "gpt-6.2-sol", "xhigh"))
        self.assertEqual(bld_l["paired_review"]["primary"]["model"], "gpt-6.3-astra")

    def test_regression_ui_sonnet_limit_during_review_sol_vs_astra_writer(self):
        """Regression: UI 변경 검토 중 Sonnet 한도 -> Sol 작성분은 fresh Astra가 검토·QA, Astra 작성분은 HOLD."""
        # Sol writer -> fresh Astra high with QA
        run_sol = self.init("--profile", "economy", "--agy-approval", "agy-ok")
        self.triage(run_sol, feature=True, browser_change=True)
        path, state = FLOW.load_run(run_sol, self.repo)
        state["actors"].append({
            "role": "build", "agent": "codex", "model": "gpt-6.2-sol", "effort": "high",
            "session": "s-sol", "dispatch": "d-sol", "approval": "ok", "scope": ["src"],
            "epoch": 0, "released": "done", "wrote": True,
        })
        FLOW.save_run(path, state)
        self.observe(run_sol, "quota_block", quota_scope="model", model="claude-sonnet-5-5",
                     reason="usage_limit_reached", evidence="ev-sonnet-rev")
        rev = self.route(run_sol, "review")
        self.assertEqual((rev["agent"], rev["model"], rev["effort"]), ("codex", "gpt-6.3-astra", "high"))
        self.assertTrue(rev["qa_required"])
        self.assertTrue(rev["reduced_independence"])

        # Astra writer -> HOLD
        repo_b = self._new_repo("repo-ui-astra")
        run_astra = self.init("--agy-approval", "agy-ok", repo=repo_b)
        self.triage(run_astra, feature=True, browser_change=True, repo=repo_b)
        path, state = FLOW.load_run(run_astra, repo_b)
        state["actors"].append({
            "role": "build", "agent": "codex", "model": "gpt-6.3-astra", "effort": "medium",
            "session": "s-astra", "dispatch": "d-astra", "approval": "ok", "scope": ["src"],
            "epoch": 0, "released": "done", "wrote": True,
        })
        FLOW.save_run(path, state)
        self.observe(run_astra, "quota_block", quota_scope="model", model="claude-sonnet-5-5",
                     reason="usage_limit_reached", evidence="ev-sonnet-rev2", repo=repo_b)
        self.route(run_astra, "review", expect=2, repo=repo_b)

    def test_regression_astra_m_neon_and_sonnet_both_unavailable_holds(self):
        """Regression: Astra 작성 M에서 Neon과 Sonnet이 작성 후 모두 불가 -> HOLD."""
        run = self.init("--agy-approval", "agy-ok")
        self.triage(run, feature=True)
        path, state = FLOW.load_run(run, self.repo)
        state["actors"].append({
            "role": "build", "agent": "codex", "model": "gpt-6.3-astra", "effort": "medium",
            "session": "s-a", "dispatch": "d-a", "approval": "ok", "scope": ["src"],
            "epoch": 0, "released": "done", "wrote": True,
        })
        FLOW.save_run(path, state)
        self.observe(run, "quota_block", quota_scope="model", model="gemini-4-neon",
                     reason="usage_limit_reached", evidence="ev-n")
        self.observe(run, "quota_block", quota_scope="model", model="claude-sonnet-5-5",
                     reason="spend_limit_reached", evidence="ev-s")
        self.route(run, "review", expect=2)

    def test_regression_critical_design_opus_blocked_holds_without_fallback(self):
        """Regression: Critical 설계에서 Opus 차단 -> 새 호출 없이 HOLD."""
        run = self.init()
        self.triage(run, task_types=["auth_billing_permissions"], design_unclear=True)
        self.observe(run, "quota_block", quota_scope="model", model="claude-opus-5-5",
                     reason="usage_limit_reached", evidence="ev-opus")
        self.route(run, "design", expect=2)
        self.route(run, "build", expect=2)
        nxt = self.run_flow("next", "--run", run)
        self.assertEqual(nxt["state"], "HOLD")
        self.assertEqual(nxt["next_actions"], [])


class Stage4DecisionIntentTests(Policy8Base):
    def test_stage4_decide_saves_frozen_decision_and_start_validates_against_it(self):
        run = self.init("--agy-approval", "agy-ok")
        self.triage(run, feature=True)
        dec = self.decide(run, "build", "--scope", "src")
        self.assertTrue(dec["decision_id"].startswith("dec-"))
        self.assertEqual(dec["launch_state"], "pending")
        self.assertEqual((dec["selected"]["agent"], dec["selected"]["model"], dec["selected"]["effort"]),
                         ("codex", "gpt-6.3-astra", "medium"))
        # Next reports HOLD while pending intent is unresolved (restart reconciliation)
        self.assertEqual(self.run_flow("next", "--run", run)["state"], "HOLD")
        # Duplicate decide on the same logical task is blocked while pending
        self.decide(run, "build", "--scope", "src", expect=2)
        # Start without decision_id is rejected
        self.observe(run, "start", role="build", dispatch="d-w", session="s-w",
                     model="gpt-6.3-astra", effort="medium", approval="ok", scope=["src"], expect=2)
        # Start with wrong model against decision_id is rejected
        self.start_worker(run, dec, "s-w", scope=["src"], model="gpt-6.2-sol", expect=2)
        # Start with matching decision_id succeeds and marks launch_state=started
        self.start_worker(run, dec, "s-w", scope=["src"])
        _, state = FLOW.load_run(run, self.repo)
        self.assertEqual(state["decisions"][dec["decision_id"]]["launch_state"], "started")

    def test_stage4_agy_start_requires_model_verified_evidence_before_transfer(self):
        run = self.init("--profile", "economy", "--agy-approval", "agy-ok", scope=("src/app.py",))
        self.small(run)
        dec = self.decide(run, "build", "--scope", "src/app.py")
        self.assertEqual(dec["selected"]["agent"], "antigravity")
        self.assertEqual(dec["selected"]["model"], "gemini-4-hydrogen")
        # Missing model_verified_evidence -> rejected
        self.start_worker(run, dec, "s-h", scope=["src/app.py"], expect=2)
        # Invalid model_verified_evidence -> rejected
        self.start_worker(run, dec, "s-h", scope=["src/app.py"], model_verified_evidence="none", expect=2)
        # Valid model_verified_evidence -> accepted
        self.start_worker(run, dec, "s-h", scope=["src/app.py"], model_verified_evidence="agy-model-ok-1")

    def test_regression_quota_change_after_start_preserves_existing_decision_and_verdict(self):
        """Regression: Hydrogen 작성 후 Sol 차단 해제, Neon 검토 후 AGY 차단 -> 기존 배정과 판정 유지."""
        # Part A: Hydrogen writes while Sol is blocked, then Sol is unblocked -> Hydrogen stays valid!
        run_h = self.init("--profile", "economy", "--agy-approval", "agy-ok", scope=("src/app.py",))
        self.small(run_h)
        self.observe(run_h, "quota_block", quota_scope="model", model="gpt-6.2-sol",
                     reason="usage_limit_reached", evidence="q-sol-1")
        dec_h = self.decide(run_h, "build", "--scope", "src/app.py")
        self.assertEqual(dec_h["selected"]["model"], "gemini-4-hydrogen")
        self.start_worker(run_h, dec_h, "s-h", scope=["src/app.py"], model_verified_evidence="mv-h")
        # Now Sol is unblocked after Hydrogen started
        self.observe(run_h, "quota_clear", quota_scope="model", model="gpt-6.2-sol", evidence="q-sol-clear")
        (self.repo / "src/app.py").write_text("print('h')\n")
        self.observe(run_h, "release", result="PASS", session="s-h", dispatch="d-s-h", evidence="done-h")
        fp_h = self.run_flow("candidate", "--run", run_h)["fingerprint"]
        self.run_flow("checks", "--run", run_h)
        dec_rev_h = self.decide(run_h, "review", "--fingerprint", fp_h)
        self.assertEqual(dec_rev_h["selected"]["model"], "claude-sonnet-5-5")
        self.start_worker(run_h, dec_rev_h, "s-sonnet", fingerprint=fp_h)
        self.run_flow("verdict", "--run", run_h, "--reviewer", "primary", "--verdict", "PASS",
                      "--dispatch", "d-s-sonnet", "--session", "s-sonnet", "--fingerprint", fp_h, "--evidence", "v-1")
        self.assertTrue(self.run_flow("accept", "--run", run_h)["accepted"])

        # Reset working file for Part B
        git(self.repo, "checkout", "--", "src/app.py")

        # Part B: Neon reviews M change, then AGY gets quota-blocked -> Neon's verdict & acceptance stay valid!
        run_n = self.init("--agy-approval", "agy-ok")
        self.triage(run_n, feature=True)
        dec_b = self.decide(run_n, "build", "--scope", "src")
        self.start_worker(run_n, dec_b, "s-astra", scope=["src"])
        (self.repo / "src/app.py").write_text("print('n')\n")
        self.observe(run_n, "release", result="PASS", session="s-astra", dispatch="d-s-astra", evidence="done-a")
        fp_n = self.run_flow("candidate", "--run", run_n)["fingerprint"]
        self.run_flow("checks", "--run", run_n)
        dec_n = self.decide(run_n, "review", "--fingerprint", fp_n)
        self.assertEqual(dec_n["selected"]["model"], "gemini-4-neon")
        self.start_worker(run_n, dec_n, "s-neon", fingerprint=fp_n, model_verified_evidence="mv-neon")
        self.run_flow("verdict", "--run", run_n, "--reviewer", "primary", "--verdict", "PASS",
                      "--dispatch", "d-s-neon", "--session", "s-neon", "--fingerprint", fp_n, "--evidence", "v-neon")
        # AGY gets blocked AFTER Neon reviewed
        self.observe(run_n, "quota_block", quota_scope="provider", provider="antigravity",
                     reason="usage_limit_reached", evidence="q-agy-after")
        self.assertTrue(self.run_flow("accept", "--run", run_n)["accepted"])

    def test_regression_interruption_before_after_request_and_after_confirm_at_most_one_writer(self):
        """Regression: 시작 요청 전, 요청 후, 확인 후 각각 중단 -> 논리 Task의 작성자는 최대 한 명."""
        run = self.init()
        self.small(run)
        # 1. Interrupted BEFORE worker-start request: intent is pending -> blocks new decide, must reconcile
        dec1 = self.decide(run, "build", "--scope", "src")
        self.assertEqual(self.run_flow("next", "--run", run)["state"], "HOLD")
        self.decide(run, "build", "--scope", "src", expect=2)
        # Reconcile as not_launched (interrupted before sending worker-start request)
        self.observe(run, "settle_intent", decision_id=dec1["decision_id"],
                     launch_state="not_launched",
                     reconciled_result="not_sent_before_request", worker_present=False,
                     evidence="orca-req-none")
        # 2. Interrupted AFTER worker-start request (lost reply): intent pending + uncertain -> reconcile to original dispatch
        dec2 = self.decide(run, "build", "--scope", "src")
        self.observe(run, "uncertain", request="req-2")
        self.decide(run, "build", "--scope", "src", expect=2)
        self.observe(run, "settle", request="req-2", evidence="orca-found-d1")
        # Reconcile via start with the exact same decision_id
        self.start_worker(run, dec2, "s-w1", dispatch="d-w1", scope=["src"])
        # 3. Interrupted AFTER confirmation: writer already started -> cannot decide or start a second writer
        self.decide(run, "build", "--scope", "src", expect=2)
        self.start_worker(run, dec2, "s-w2", dispatch="d-w2", scope=["src"], expect=2)
        _, state = FLOW.load_run(run, self.repo)
        build_actors = [a for a in state["actors"] if a["role"] == "build"]
        self.assertEqual(len(build_actors), 1)
        self.assertEqual(build_actors[0]["dispatch"], "d-w1")

    def test_stage4_duplicate_and_conflicting_events_and_agy_revocation(self):
        run = self.init("--agy-approval", "agy-ok")
        self.triage(run, feature=True)
        # Duplicate identical event is idempotent; conflicting payload with same ID -> HOLD
        self.observe(run, "quota_block", event="ev-dup-1", quota_scope="model", model="gpt-6.2-sol",
                     reason="usage_limit_reached", evidence="q-1")
        dup = self.observe(run, "quota_block", event="ev-dup-1", quota_scope="model", model="gpt-6.2-sol",
                           reason="usage_limit_reached", evidence="q-1")
        self.assertTrue(dup["duplicate"])
        err = self.observe(run, "quota_block", event="ev-dup-1", quota_scope="model", model="claude-sonnet-5-5",
                           reason="usage_limit_reached", evidence="q-1", expect=2)["error"]
        self.assertIn("HOLD", err)
        # AGY revocation halts even a frozen AGY decision
        dec_b = self.decide(run, "build", "--scope", "src")
        self.start_worker(run, dec_b, "s-a", scope=["src"])
        (self.repo / "src/app.py").write_text("print('rev')\n")
        self.observe(run, "release", result="PASS", session="s-a", dispatch="d-s-a", evidence="done-a")
        fp = self.run_flow("candidate", "--run", run)["fingerprint"]
        self.run_flow("checks", "--run", run)
        dec_n = self.decide(run, "review", "--fingerprint", fp)
        self.assertEqual(dec_n["selected"]["agent"], "antigravity")
        self.observe(run, "revoke_agy", evidence="revoke-1")
        self.start_worker(run, dec_n, "s-n", fingerprint=fp, model_verified_evidence="mv-1", expect=2)


class Stage5CumulativeWritersTests(Policy8Base):
    def test_stage5_cumulative_writers_across_epochs_exclude_earlier_writer_model(self):
        run = self.init("--agy-approval", "agy-ok")
        self.triage(run, feature=True)
        # Epoch 0: Astra medium writes src/app.py
        dec_a = self.decide(run, "build", "--scope", "src/app.py")
        self.assertEqual(dec_a["selected"]["model"], "gpt-6.3-astra")
        self.start_worker(run, dec_a, "s-astra", scope=["src/app.py"])
        (self.repo / "src/app.py").write_text("print('epoch0')\n")
        self.observe(run, "release", result="PASS", session="s-astra", dispatch="d-s-astra", evidence="e0")
        # Triage escalates to L -> epoch becomes 1, reconfirm required
        self.triage(run, complex_contract=True)
        self.observe(run, "confirm", approval="reconfirm-1")
        # Block Astra so epoch 1 uses Sol xhigh (note: block Sol only? No, block Neon+Sonnet after build;
        # here let's switch to economy? No, profile is pinned; wait - we can block nothing and let Astra write,
        # OR block Astra? Wait: blocking Astra blocks conductor! Instead test via Hydrogen in epoch 0 -> Sol in epoch 1!)
        # Actually test: epoch 0 Astra wrote; epoch 1 (after confirm) Sol cannot be forced without Astra block,
        # so test two distinct writers across epochs via economy S Hydrogen (epoch 0) -> escalate M -> Sol high (epoch 1)!
        # AND test non-writing Astra stopped before writing (below)!
        _, st = FLOW.load_run(run, self.repo)
        self.assertEqual(st["epoch"], 1)
        # Even in epoch 1 before any epoch-1 writer starts, cumulative writers STILL includes epoch-0 Astra!
        rev = self.route(run, "review")
        excluded = {e["model"]: e["reason"] for e in rev["excluded"]}
        self.assertEqual(excluded.get("gpt-6.3-astra"), "same_model_as_writer")

    def test_stage5_non_writing_worker_excluded_only_when_tree_unchanged(self):
        run = self.init()
        self.triage(run, feature=True)
        dec_a = self.decide(run, "build", "--scope", "src")
        self.assertEqual(dec_a["selected"]["model"], "gpt-6.3-astra")
        self.start_worker(run, dec_a, "s-astra", scope=["src"])
        # Triage raises risk while Astra is active -> must STOP before confirm
        self.triage(run, browser_change=True)
        # If workspace WAS modified, claiming wrote=False MUST fail
        (self.repo / "src/app.py").write_text("modified!\n")
        self.observe(run, "release", result="STOPPED", session="s-astra", dispatch="d-s-astra",
                     evidence="stop-bad", wrote=False, expect=2)
        # Restore unchanged file -> release STOPPED with wrote=False succeeds and excludes Astra from cumulative writers
        git(self.repo, "checkout", "--", "src/app.py")
        self.observe(run, "release", result="STOPPED", session="s-astra", dispatch="d-s-astra",
                     evidence="stop-clean", wrote=False)
        self.observe(run, "confirm", approval="conf-1")
        # Now block Sonnet before build -> since Astra did NOT write, Sol builds and fresh Astra IS allowed to review!
        self.observe(run, "quota_block", quota_scope="model", model="claude-sonnet-5-5",
                     reason="usage_limit_reached", evidence="q-sonnet")
        dec_sol = self.decide(run, "build", "--scope", "src")
        self.assertEqual(dec_sol["selected"]["model"], "gpt-6.2-sol")
        self.assertEqual(dec_sol["paired_review"]["primary"]["model"], "gpt-6.3-astra")
        self.start_worker(run, dec_sol, "s-sol", scope=["src"])
        (self.repo / "src/app.py").write_text("print('sol')\n")
        self.observe(run, "release", result="PASS", session="s-sol", dispatch="d-s-sol", evidence="done-sol")
        fp = self.run_flow("candidate", "--run", run)["fingerprint"]
        self.run_flow("checks", "--run", run)
        dec_rev = self.decide(run, "review", "--fingerprint", fp)
        self.assertEqual(dec_rev["selected"]["model"], "gpt-6.3-astra")

    def test_stage5_agy_written_s_requires_both_checks_and_independent_review(self):
        run = self.init("--profile", "economy", "--agy-approval", "agy-ok", scope=("src/app.py",))
        self.small(run)
        dec = self.decide(run, "build", "--scope", "src/app.py")
        self.assertEqual(dec["selected"]["model"], "gemini-4-hydrogen")
        self.start_worker(run, dec, "s-h", scope=["src/app.py"], model_verified_evidence="mv-h")
        (self.repo / "src/app.py").write_text("print('hydrogen')\n")
        self.observe(run, "release", result="PASS", session="s-h", dispatch="d-s-h", evidence="done-h")
        fp = self.run_flow("candidate", "--run", run)["fingerprint"]
        # Before checks -> not accepted
        self.assertFalse(self.run_flow("accept", "--run", run)["accepted"])
        # After passing checks, STILL not accepted without independent review!
        self.run_flow("checks", "--run", run)
        acc = self.run_flow("accept", "--run", run)
        self.assertFalse(acc["accepted"])
        self.assertIn("primary review", acc["missing"])
        # Primary review must exclude Neon and pick Sonnet high
        dec_r = self.decide(run, "review", "--fingerprint", fp)
        self.assertEqual(dec_r["selected"]["model"], "claude-sonnet-5-5")
        excluded = {e["model"]: e["reason"] for e in dec_r["excluded"]}
        self.assertEqual(excluded.get("gemini-4-neon"), "agy_writer_excludes_gemini")
        self.start_worker(run, dec_r, "s-sonnet", fingerprint=fp)
        self.run_flow("verdict", "--run", run, "--reviewer", "primary", "--verdict", "PASS",
                      "--dispatch", "d-s-sonnet", "--session", "s-sonnet", "--fingerprint", fp, "--evidence", "v-1")
        self.assertTrue(self.run_flow("accept", "--run", run)["accepted"])

    def test_stage5_critical_missing_either_review_blocks_acceptance(self):
        run = self.init()
        self.triage(run, task_types=["auth_billing_permissions"], design_unclear=True)
        # Design with Opus
        dec_d = self.decide(run, "design")
        self.assertEqual(dec_d["selected"]["model"], "claude-opus-5-5")
        self.start_worker(run, dec_d, "s-designer")
        self.observe(run, "release", result="PASS", session="s-designer", dispatch="d-s-designer", evidence="plan-ok")
        # Build with Astra xhigh
        dec_b = self.decide(run, "build", "--scope", "src")
        self.assertEqual((dec_b["selected"]["model"], dec_b["selected"]["effort"]), ("gpt-6.3-astra", "xhigh"))
        self.start_worker(run, dec_b, "s-builder", scope=["src"])
        (self.repo / "src/app.py").write_text("print('crit')\n")
        self.observe(run, "release", result="PASS", session="s-builder", dispatch="d-s-builder", evidence="b-ok")
        fp = self.run_flow("candidate", "--run", run)["fingerprint"]
        self.run_flow("checks", "--run", run)
        # Missing both reviews
        self.assertFalse(self.run_flow("accept", "--run", run)["accepted"])
        # Primary review PASS only -> still missing second review
        dec_r1 = self.decide(run, "review", "--fingerprint", fp)
        self.start_worker(run, dec_r1, "s-sonnet", fingerprint=fp)
        self.run_flow("verdict", "--run", run, "--reviewer", "primary", "--verdict", "PASS",
                      "--dispatch", "d-s-sonnet", "--session", "s-sonnet", "--fingerprint", fp, "--evidence", "v1")
        acc1 = self.run_flow("accept", "--run", run)
        self.assertFalse(acc1["accepted"])
        self.assertIn("second review", acc1["missing"])
        # Critical second_review cannot reuse designer's session!
        dec_r2 = self.decide(run, "second_review", "--writer", "gpt-6.3-astra", "--fingerprint", fp)
        self.start_worker(run, dec_r2, "s-designer", dispatch="d-s-opus-bad", fingerprint=fp, expect=2)
        self.start_worker(run, dec_r2, "s-opus", fingerprint=fp)
        self.run_flow("verdict", "--run", run, "--reviewer", "second", "--verdict", "PASS",
                      "--dispatch", "d-s-opus", "--session", "s-opus", "--fingerprint", fp, "--evidence", "v2")
        self.assertTrue(self.run_flow("accept", "--run", run)["accepted"])


class Stage6RecoveryContinuationTests(Policy8Base):
    def test_regression_economy_s_hydrogen_denied_then_sol_denied_holds(self):
        """Regression: 절약 구성 S에서 Hydrogen 거절 후 Sol도 거절 -> HOLD."""
        run = self.init("--profile", "economy", "--agy-approval", "agy-ok", scope=("src/app.py",))
        self.small(run)
        # 1st attempt: Hydrogen (recovery_count = 0)
        dec1 = self.decide(run, "build", "--scope", "src/app.py")
        self.assertEqual(dec1["selected"]["model"], "gemini-4-hydrogen")
        self.assertEqual(dec1["recovery_count"], 0)
        self.observe(run, "denied", decision_id=dec1["decision_id"], denied_dispatch="d-h1",
                     exited=True, reason="usage_limit_reached", evidence="ev-h-denied")
        self.observe(run, "quota_block", quota_scope="model", model="gemini-4-hydrogen",
                     reason="usage_limit_reached", evidence="q-h1", denied_dispatch="d-h1")
        # 2nd attempt (recovery #1): Sol medium
        dec2 = self.decide(run, "build", "--scope", "src/app.py")
        self.assertEqual((dec2["selected"]["model"], dec2["selected"]["effort"]), ("gpt-6.2-sol", "medium"))
        self.assertTrue(dec2["recovery_attempt"])
        self.assertEqual(dec2["recovery_count"], 1)
        self.observe(run, "denied", decision_id=dec2["decision_id"], denied_dispatch="d-sol1",
                     exited=True, reason="usage_limit_reached", evidence="ev-sol-denied")
        self.observe(run, "quota_block", quota_scope="model", model="gpt-6.2-sol",
                     reason="usage_limit_reached", evidence="q-sol1", denied_dispatch="d-sol1")
        # Recovery exhausted -> cannot start Astra; HOLD!
        self.decide(run, "build", "--scope", "src/app.py", expect=2)
        self.assertEqual(self.run_flow("next", "--run", run)["state"], "HOLD")

    def test_regression_hydrogen_pre_excluded_then_sol_denied_starts_astra_once(self):
        """Regression: Hydrogen 사전 제외 후 Sol 거절 -> Astra medium 한 번 시작."""
        run = self.init("--profile", "economy", "--agy-approval", "agy-ok", scope=("src/app.py",))
        self.small(run)
        # Pre-launch exclusion of Hydrogen does NOT consume recovery budget
        self.observe(run, "quota_block", quota_scope="model", model="gemini-4-hydrogen",
                     reason="usage_limit_reached", evidence="q-h-pre")
        dec1 = self.decide(run, "build", "--scope", "src/app.py")
        self.assertEqual((dec1["selected"]["model"], dec1["selected"]["effort"]), ("gpt-6.2-sol", "medium"))
        self.assertFalse(dec1["recovery_attempt"])
        self.assertEqual(dec1["recovery_count"], 0)
        # Sol launched and denied -> consumes the single recovery for Astra medium
        self.observe(run, "denied", decision_id=dec1["decision_id"], denied_dispatch="d-sol-pre",
                     exited=True, reason="usage_limit_reached", evidence="ev-sol-d")
        self.observe(run, "quota_block", quota_scope="model", model="gpt-6.2-sol",
                     reason="usage_limit_reached", evidence="q-sol-d", denied_dispatch="d-sol-d")
        dec2 = self.decide(run, "build", "--scope", "src/app.py")
        self.assertEqual((dec2["selected"]["model"], dec2["selected"]["effort"]), ("gpt-6.3-astra", "medium"))
        self.assertTrue(dec2["recovery_attempt"])
        self.assertEqual(dec2["recovery_count"], 1)
        self.start_worker(run, dec2, "s-astra", scope=["src/app.py"])

    def test_regression_hydrogen_partial_write_then_new_run_sol_edits_other_file(self):
        """Regression: Hydrogen 부분 쓰기 후 새 Run에서 Sol이 다른 파일만 수정 -> 원래 변경도 diff에 포함, 독립 리뷰 없이는 수용 불가."""
        run1 = self.init("--profile", "economy", "--agy-approval", "agy-ok", scope=("src/app.py",))
        self.small(run1)
        dec_h = self.decide(run1, "build", "--scope", "src/app.py")
        self.assertEqual(dec_h["selected"]["model"], "gemini-4-hydrogen")
        self.start_worker(run1, dec_h, "s-h", scope=["src/app.py"], model_verified_evidence="mv-h")
        # Hydrogen writes partial change to src/app.py and stops/denies
        (self.repo / "src/app.py").write_text("print('hydrogen-partial')\n")
        self.observe(run1, "partial_write", dispatch="d-s-h", session="s-h",
                     evidence="ev-partial-1", reason="usage_limit_reached", expect=2)
        # Workspace change is preserved and run1 is in HOLD
        self.assertEqual((self.repo / "src/app.py").read_text(), "print('hydrogen-partial')\n")
        self.assertEqual(self.run_flow("next", "--run", run1)["state"], "HOLD")
        # Starting a new Run without --continues is blocked (uncommitted)
        self.init(scope=("src",), expect=2)
        # Missing --continue-approval is also blocked
        self.init("--continues", run1, scope=("src",), expect=2)
        # Even if user commits the partial write, starting without --continues is STILL blocked!
        git(self.repo, "add", "src/app.py")
        git(self.repo, "commit", "-qm", "wip partial")
        self.init(scope=("src",), expect=2)
        # Cannot combine AGY-written continuation with inline/delta/parallel experiments
        self.init("--continues", run1, "--continue-approval", "cont-appr-1",
                  "--experiment", "inline_s", scope=("src",), expect=2)
        # Continue with user approval ID
        run2 = self.init("--continues", run1, "--continue-approval", "cont-appr-1",
                         "--agy-approval", "agy-ok", scope=("src",))
        _, st1 = FLOW.load_run(run1, self.repo)
        _, st2 = FLOW.load_run(run2, self.repo)
        self.assertEqual(st2["parent_run"], run1)
        self.assertEqual(st2["origin_run"], run1)
        self.assertEqual(st2["origin_tree"], st1["origin_tree"])
        self.assertEqual([w["model"] for w in st2["inherited_writers"]], ["gemini-4-hydrogen"])
        # Sol in run2 only edits src/other.py
        dec_sol = self.decide(run2, "build", "--scope", "src/other.py")
        self.assertEqual(dec_sol["selected"]["model"], "gpt-6.2-sol")
        self.start_worker(run2, dec_sol, "s-sol", scope=["src/other.py"])
        (self.repo / "src/other.py").write_text("print('sol-other')\n")
        self.observe(run2, "release", result="PASS", session="s-sol", dispatch="d-s-sol", evidence="done-sol")
        cand = self.run_flow("candidate", "--run", run2)
        fp = cand["fingerprint"]
        diff_text = Path(cand["candidate_diff"]).read_text()
        # Original Hydrogen change to src/app.py AND Sol's change to src/other.py are BOTH in candidate.diff!
        self.assertIn("src/app.py", cand["files"])
        self.assertIn("src/other.py", cand["files"])
        self.assertIn("hydrogen-partial", diff_text)
        self.assertIn("sol-other", diff_text)
        self.run_flow("checks", "--run", run2)
        # Cannot accept without independent review (because Hydrogen wrote!)
        acc = self.run_flow("accept", "--run", run2)
        self.assertFalse(acc["accepted"])
        self.assertIn("primary review", acc["missing"])
        # Neon is excluded; Sonnet reviews and passes -> accepted!
        dec_r = self.decide(run2, "review", "--fingerprint", fp)
        self.assertEqual(dec_r["selected"]["model"], "claude-sonnet-5-5")
        self.start_worker(run2, dec_r, "s-sonnet", fingerprint=fp)
        self.run_flow("verdict", "--run", run2, "--reviewer", "primary", "--verdict", "PASS",
                      "--dispatch", "d-s-sonnet", "--session", "s-sonnet", "--fingerprint", fp, "--evidence", "v-cont")
        self.assertTrue(self.run_flow("accept", "--run", run2)["accepted"])

    def test_stage6_continuation_inherits_recovery_rounds_findings_and_discard_requires_origin_tree(self):
        run1 = self.init("--agy-approval", "agy-ok")
        self.triage(run1, feature=True)
        # Consume 1 fix round + 1 recovery on a logical task + leave open finding + partial write
        dec_b = self.decide(run1, "build", "--scope", "src")
        self.start_worker(run1, dec_b, "s-a1", scope=["src"])
        (self.repo / "src/app.py").write_text("print('v1')\n")
        self.observe(run1, "release", result="PASS", session="s-a1", dispatch="d-s-a1", evidence="e1")
        fp1 = self.run_flow("candidate", "--run", run1)["fingerprint"]
        self.run_flow("checks", "--run", run1)
        dec_r = self.decide(run1, "review", "--fingerprint", fp1)
        self.start_worker(run1, dec_r, "s-n1", fingerprint=fp1, model_verified_evidence="mv-n1")
        self.run_flow("verdict", "--run", run1, "--reviewer", "primary", "--verdict", "FAIL",
                      "--dispatch", "d-s-n1", "--session", "s-n1", "--fingerprint", fp1, "--evidence", "fail-1")
        self.observe(run1, "fix")
        # Now start 2nd build (fix round reuses original dispatch/session s-a1) and hit partial write
        dec_b2 = self.decide(run1, "build", "--scope", "src")
        self.start_worker(run1, dec_b2, "s-a1", scope=["src"])
        (self.repo / "src/app.py").write_text("print('v2-partial')\n")
        self.observe(run1, "partial_write", dispatch="d-s-a1", session="s-a1",
                     evidence="ev-p2", reason="usage_limit_reached", expect=2)
        # Discard while tree still modified -> rejected!
        self.observe(run1, "discard", approval="disc-1", expect=2)
        # Continue into run2 -> inherits rounds=1 and open_findings
        run2 = self.init("--continues", run1, "--continue-approval", "cont-2", scope=("src",))
        _, st2 = FLOW.load_run(run2, self.repo)
        self.assertEqual(st2["rounds"], 1)
        self.assertTrue(st2["open_findings"])
        # Restore origin tree and discard run2 -> fresh run without --continues now allowed!
        git(self.repo, "checkout", "--", "src/app.py")
        self.observe(run2, "discard", approval="disc-ok")
        run3 = self.init(scope=("src",))
        self.assertEqual(self.run_flow("next", "--run", run3)["state"], "INIT")


class Stage7OptionalSupportTests(Policy8Base):
    def test_stage7_hydrogen_explore_conditions_order_and_single_use(self):
        # Not eligible for S or Critical
        run_s = self.init("--agy-approval", "agy-ok")
        self.small(run_s)
        self.assertTrue(self.route(run_s, "explore")["skip"])

        run_c = self.init("--agy-approval", "agy-ok")
        self.triage(run_c, task_types=["data_loss"], unknown_cause=True, local_search_narrowed=False)
        self.assertTrue(self.route(run_c, "explore")["skip"])

        # M with unknown_cause=True but local_search_narrowed not False -> skip
        run_m = self.init("--agy-approval", "agy-ok")
        self.triage(run_m, unknown_cause=True, local_search_narrowed=True)
        self.assertTrue(self.route(run_m, "explore")["skip"])

        # M with unknown_cause=True and local_search_narrowed=False -> Hydrogen high once before build
        self.triage(run_m, unknown_cause=True, local_search_narrowed=False)
        self.run_flow("context", "--run", run_m)
        pkt = self.run_flow("packet", "--run", run_m, "--role", "explore")
        self.assertIn("Read-only", Path(pkt["packet"]).read_text())
        dec_e = self.decide(run_m, "explore")
        self.assertEqual((dec_e["selected"]["agent"], dec_e["selected"]["model"], dec_e["selected"]["effort"]),
                         ("antigravity", "gemini-4-hydrogen", "high"))
        self.start_worker(run_m, dec_e, "s-exp", model_verified_evidence="mv-exp")
        # Build is blocked while explore is still active!
        self.decide(run_m, "build", "--scope", "src", expect=2)
        # Release explore -> build can now start, and a 2nd explore is skipped!
        self.observe(run_m, "release", result="PASS", session="s-exp", dispatch="d-s-exp", evidence="exp-done")
        self.assertTrue(self.route(run_m, "explore")["skip"])
        dec_b = self.decide(run_m, "build", "--scope", "src")
        self.assertEqual(dec_b["selected"]["model"], "gpt-6.3-astra")
        # Settle pending build intent before starting an unrelated Run in the same repo
        self.observe(run_m, "settle_intent", decision_id=dec_b["decision_id"],
                     launch_state="not_launched", reconciled_result="not_sent_before_request",
                     worker_present=False, evidence="ev-settle-m")

        # Without AGY approval, explore SKIPS (never HOLDs)
        run_no_agy = self.init()
        self.triage(run_no_agy, unknown_cause=True, local_search_narrowed=False)
        sup = self.route(run_no_agy, "explore")
        self.assertTrue(sup["skip"])

    def test_stage7_terra_capture_priority_and_efforts(self):
        # M UI + unknown_cause + local_search_narrowed=False -> capture (Terra medium) beats explore!
        run_m = self.init("--agy-approval", "agy-ok")
        self.triage(run_m, browser_change=True, unknown_cause=True, local_search_narrowed=False)
        sup_m = self.route(run_m, "support")
        self.assertEqual(sup_m["support_role"], "capture")
        self.assertEqual((sup_m["agent"], sup_m["model"], sup_m["effort"]), ("codex", "gpt-6.1-terra", "medium"))
        self.assertTrue(self.route(run_m, "explore")["skip"])

        # L UI -> Terra high
        run_l = self.init("--agy-approval", "agy-ok")
        self.triage(run_l, complex_contract=True, browser_change=True)
        sup_l = self.route(run_l, "support")
        self.assertEqual((sup_l["agent"], sup_l["model"], sup_l["effort"]), ("codex", "gpt-6.1-terra", "high"))
        self.run_flow("context", "--run", run_l)
        pkt = self.run_flow("packet", "--run", run_l, "--role", "capture", "--browser", "http://localhost:3000")
        self.assertIn("http://localhost:3000", Path(pkt["packet"]).read_text())

        # Terra quota-blocked -> SKIP (no fallback, no HOLD)
        self.observe(run_l, "quota_block", quota_scope="model", model="gpt-6.1-terra",
                     reason="model_unavailable", evidence="q-terra")
        self.assertTrue(self.route(run_l, "capture")["skip"])

    def test_regression_confirmed_optional_support_finding_turns_pass_to_fail_unreproduced_does_not_block(self):
        """Regression: 필수 검토 PASS 후 선택 지원이 보고한 결함을 재현 -> FAIL로 전환, 재현하지 못한 의견은 수용을 막지 않음."""
        run = self.init("--agy-approval", "agy-ok")
        self.triage(run, feature=True, browser_change=True)
        dec_b = self.decide(run, "build", "--scope", "src")
        self.start_worker(run, dec_b, "s-astra", scope=["src"])
        (self.repo / "src/app.py").write_text("print('ui')\n")
        self.observe(run, "release", result="PASS", session="s-astra", dispatch="d-s-astra", evidence="b-done")
        fp = self.run_flow("candidate", "--run", run)["fingerprint"]
        self.run_flow("checks", "--run", run)

        # Start Terra capture alongside review
        dec_cap = self.decide(run, "capture")
        self.start_worker(run, dec_cap, "s-terra")
        dec_r = self.decide(run, "review", "--fingerprint", fp)
        self.start_worker(run, dec_r, "s-sonnet", fingerprint=fp)
        self.run_flow("verdict", "--run", run, "--reviewer", "primary", "--verdict", "PASS",
                      "--dispatch", "d-s-sonnet", "--session", "s-sonnet", "--fingerprint", fp,
                      "--evidence", "rev-pass", "--qa", "qa-1", "--qa-until", "4102444800")

        # Still-running / late optional support does NOT block acceptance!
        self.assertTrue(self.run_flow("accept", "--run", run)["accepted"])

        # Optional support reports an unconfirmed/unreproduced note -> still does NOT block acceptance!
        self.observe(run, "support_report", dispatch="d-s-terra", session="s-terra",
                     fingerprint=fp, finding_id="f-unconfirmed", summary="minor flicker",
                     evidence="cap-1", late=True)
        self.observe(run, "confirm_finding", fingerprint=fp, finding_id="f-unconfirmed",
                     source_dispatch="d-s-terra", reproduced=False, evidence="repro-no")
        self.assertTrue(self.run_flow("accept", "--run", run)["accepted"])

        # Coordinator reproduces a real defect from optional support -> confirm_finding(reproduced=True) turns candidate to FAIL!
        self.observe(run, "confirm_finding", fingerprint=fp, finding_id="f-real",
                     source_dispatch="d-s-terra", reproduced=True, evidence="repro-yes")
        self.assertEqual(self.run_flow("next", "--run", run)["state"], "FAIL")
        self.assertFalse(self.run_flow("accept", "--run", run)["accepted"])

        # Release terra capture before fix round and verify normal fix path works
        self.observe(run, "release", result="PASS", session="s-terra", dispatch="d-s-terra", evidence="cap-done")
        self.observe(run, "fix")
        self.assertEqual(self.run_flow("next", "--run", run)["state"], "TRIAGED")


class ReviewFixRegressionTests(Policy8Base):
    def test_F1_normal_release_hold_blocks_new_run_uncommitted_committed_and_allows_after_discard(self):
        # 1. Normal release by Hydrogen -> reviewers unavailable -> HOLD -> blocks new Run without --continues
        run1 = self.init("--profile", "economy", "--agy-approval", "agy-ok", scope=("src/app.py",))
        self.small(run1)
        dec = self.decide(run1, "build", "--scope", "src/app.py")
        self.assertEqual(dec["selected"]["model"], "gemini-4-hydrogen")
        self.start_worker(run1, dec, "s-h", scope=["src/app.py"], model_verified_evidence="mv-h")
        (self.repo / "src/app.py").write_text("print('hydrogen')\n")
        self.observe(run1, "release", result="PASS", session="s-h", dispatch="d-s-h", evidence="done-h")
        self.run_flow("candidate", "--run", run1)
        self.run_flow("checks", "--run", run1)
        self.observe(run1, "quota_block", quota_scope="model", model="claude-sonnet-5-5",
                     reason="usage_limit_reached", evidence="q1")
        self.observe(run1, "quota_block", quota_scope="model", model="gpt-6.3-astra",
                     reason="usage_limit_reached", evidence="q2")
        self.assertEqual(self.run_flow("next", "--run", run1)["state"], "HOLD")
        # Uncommitted Hydrogen edit: new Run without --continues MUST be rejected
        err1 = self.init(scope=("src",), expect=2)["error"]
        self.assertIn("HOLD", err1)
        # 2. Committed Hydrogen edit: new Run without --continues MUST STILL be rejected
        git(self.repo, "commit", "-qam", "wip-hydrogen")
        err2 = self.init(scope=("src",), expect=2)["error"]
        self.assertIn("HOLD", err2)
        # 3. Discard while origin_tree not restored MUST be rejected
        self.observe(run1, "discard", approval="disc-bad", expect=2)
        # 4. Restore origin_tree -> discard succeeds -> new Run without --continues is allowed
        git(self.repo, "checkout", "HEAD~1", "--", "src/app.py")
        self.observe(run1, "discard", approval="disc-ok")
        run2 = self.init(scope=("src",))
        self.assertEqual(self.run_flow("next", "--run", run2)["state"], "INIT")

    def test_F2_overlapping_scopes_cannot_create_multiple_pending_build_intents(self):
        run = self.init()
        self.triage(run, feature=True)
        d1 = self.decide(run, "build", "--scope", "src")
        self.assertEqual(d1["launch_state"], "pending")
        # Overlapping child path MUST be rejected while parent scope is pending
        err = self.decide(run, "build", "--scope", "src/app.py", expect=2)["error"]
        self.assertIn("HOLD", err)
        # Reverse order: child path pending -> parent scope MUST be rejected
        run2 = self.init(repo=self._new_repo("repo-f2b"))
        self.triage(run2, feature=True, repo=Path(self.tmp.name) / "repo-f2b")
        d_sub = self.decide(run2, "build", "--scope", "src/app.py", repo=Path(self.tmp.name) / "repo-f2b")
        self.assertEqual(d_sub["launch_state"], "pending")
        err2 = self.decide(run2, "build", "--scope", "src", expect=2, repo=Path(self.tmp.name) / "repo-f2b")["error"]
        self.assertIn("HOLD", err2)

    def test_F3_pinned_scope_id_prevents_recovery_budget_reset_across_run_and_continuation(self):
        run = self.init("--profile", "economy", "--agy-approval", "agy-ok", scope=("src",))
        self.triage(run, feature=True)
        d0 = self.decide(run, "build", "--scope", "src", "--scope-id", "sid0")
        self.assertEqual(d0["recovery_count"], 0)
        self.observe(run, "denied", decision_id=d0["decision_id"], denied_dispatch="dd0",
                     exited=True, reason="usage_limit_reached", evidence="e0")
        # Different --scope-id for same scope MUST be rejected
        err_same = self.decide(run, "build", "--scope", "src", "--scope-id", "sid1", expect=2)["error"]
        self.assertIn("HOLD", err_same)
        # Different --scope-id for overlapping scope MUST be rejected
        err_ov = self.decide(run, "build", "--scope", "src/app.py", "--scope-id", "sid2", expect=2)["error"]
        self.assertIn("HOLD", err_ov)
        # Same scope (or overlapping scope without conflicting new ID) shares the recovery budget!
        d1 = self.decide(run, "build", "--scope", "src/app.py")
        self.assertTrue(d1["recovery_attempt"])
        self.assertEqual(d1["recovery_count"], 1)
        # Start and partial write -> continue into run2 -> scope_id binding and recovery budget inherited!
        self.start_worker(run, d1, "s-a", scope=["src/app.py"])
        (self.repo / "src/app.py").write_text("print('p')\n")
        self.observe(run, "partial_write", dispatch="d-s-a", session="s-a",
                     evidence="ev-p", reason="usage_limit_reached", expect=2)
        run2 = self.init("--continues", run, "--continue-approval", "cont-f3", scope=("src",))
        # Different scope-id for same or overlapping scope in continued run MUST be rejected
        self.decide(run2, "build", "--scope", "src", "--scope-id", "sid-new", expect=2)
        self.decide(run2, "build", "--scope", "src/app.py", "--scope-id", "sid-new2", expect=2)
        # Recovery budget (1) was already used in run1 -> any further denial in run2 on sid0 or overlapping scope HOLDs!
        d2 = self.decide(run2, "build", "--scope", "src", "--scope-id", "sid0")
        self.observe(run2, "denied", decision_id=d2["decision_id"], denied_dispatch="dd2",
                     exited=True, reason="worker_crashed", evidence="e2")
        err_ex = self.decide(run2, "build", "--scope", "src", "--scope-id", "sid0", expect=2)["error"]
        self.assertIn("HOLD", err_ex)
        err_ex2 = self.decide(run2, "build", "--scope", "src/app.py", expect=2)["error"]
        self.assertIn("HOLD", err_ex2)

    def test_F4_denied_model_excluded_from_recovery_and_quota_applied(self):
        run = self.init("--profile", "economy", "--agy-approval", "agy-ok", scope=("src/app.py",))
        self.small(run)
        d1 = self.decide(run, "build", "--scope", "src/app.py")
        self.assertEqual(d1["selected"]["model"], "gemini-4-hydrogen")
        # Only observe denied (without separate quota_block) with model_unavailable
        self.observe(run, "denied", decision_id=d1["decision_id"], denied_dispatch="dh",
                     exited=True, reason="model_unavailable", evidence="e1")
        d2 = self.decide(run, "build", "--scope", "src/app.py")
        self.assertTrue(d2["recovery_attempt"])
        self.assertEqual(d2["recovery_count"], 1)
        # Must NOT re-select denied Hydrogen; must select Sol medium and record exclusion reason
        self.assertEqual((d2["selected"]["model"], d2["selected"]["effort"]), ("gpt-6.2-sol", "medium"))
        excluded = {e["model"]: e["reason"] for e in d2["excluded"]}
        self.assertIn("gemini-4-hydrogen", excluded)

        # policy_refusal must HOLD without switching models
        repo_pr = self._new_repo("repo-f4-pr")
        run_pr = self.init("--profile", "economy", "--agy-approval", "agy-ok", scope=("src/app.py",), repo=repo_pr)
        self.triage(run_pr, known_fix=True, deterministic_check=True, files=1, write_scopes=1, repo=repo_pr)
        dp1 = self.decide(run_pr, "build", "--scope", "src/app.py", repo=repo_pr)
        self.observe(run_pr, "denied", decision_id=dp1["decision_id"], denied_dispatch="dpr",
                     exited=True, reason="policy_refusal", evidence="epr", repo=repo_pr)
        self.decide(run_pr, "build", "--scope", "src/app.py", expect=2, repo=repo_pr)
        self.assertEqual(self.run_flow("next", "--run", run_pr, repo=repo_pr)["state"], "HOLD")

    def test_F5_double_continue_rejected_and_chain_shares_origin_and_budgets(self):
        run1 = self.init("--profile", "economy", "--agy-approval", "agy-ok", scope=("src/app.py",))
        self.small(run1)
        dec = self.decide(run1, "build", "--scope", "src/app.py")
        self.start_worker(run1, dec, "s-h", scope=["src/app.py"], model_verified_evidence="mv-h")
        (self.repo / "src/app.py").write_text("print('hp')\n")
        self.observe(run1, "partial_write", dispatch="d-s-h", session="s-h",
                     evidence="ev-p", reason="usage_limit_reached", expect=2)
        # Failed child creation (e.g. bad scope excluding src/app.py) MUST NOT mark run1 as continued
        self.init("--continues", run1, "--continue-approval", "c-bad", scope=("src/other.py",), expect=2)
        _, st1_after_fail = FLOW.load_run(run1, self.repo)
        self.assertIsNone(st1_after_fail.get("continued_by"))
        # First valid continuation succeeds
        run2 = self.init("--continues", run1, "--continue-approval", "c1", scope=("src",))
        # Second continuation from the SAME parent run1 MUST be rejected
        err = self.init("--continues", run1, "--continue-approval", "c2", scope=("src",), expect=2)["error"]
        self.assertIn("HOLD", err)
        # Continue chain run1 -> run2 -> run3 preserves origin_run, origin_tree, writers, rounds
        dec2 = self.decide(run2, "build", "--scope", "src/other.py")
        self.start_worker(run2, dec2, "s-sol", scope=["src/other.py"])
        (self.repo / "src/other.py").write_text("print('p2')\n")
        self.observe(run2, "partial_write", dispatch="d-s-sol", session="s-sol",
                     evidence="ev-p2", reason="usage_limit_reached", expect=2)
        run3 = self.init("--continues", run2, "--continue-approval", "c3", scope=("src",))
        _, st1 = FLOW.load_run(run1, self.repo)
        _, st3 = FLOW.load_run(run3, self.repo)
        self.assertEqual(st3["origin_run"], run1)
        self.assertEqual(st3["parent_run"], run2)
        self.assertEqual(st3["origin_tree"], st1["origin_tree"])
        self.assertEqual([w["model"] for w in st3["inherited_writers"]], ["gemini-4-hydrogen", "gpt-6.2-sol"])

    def test_suspect1_settle_intent_requires_request_and_reconciliation_and_no_uncertain(self):
        run = self.init()
        self.small(run)
        dec = self.decide(run, "build", "--scope", "src")
        self.observe(run, "launch_request", decision_id=dec["decision_id"], request="req-1")
        # Missing request ID -> rejected
        self.observe(run, "settle_intent", decision_id=dec["decision_id"],
                     launch_state="not_launched", evidence="ev-1", expect=2)
        # Missing reconciled_result / worker_present -> rejected
        self.observe(run, "settle_intent", decision_id=dec["decision_id"],
                     launch_state="not_launched", request="req-1", evidence="ev-1", expect=2)
        # worker_present=True -> MUST be rejected (cannot treat running worker as not_launched!)
        self.observe(run, "settle_intent", decision_id=dec["decision_id"],
                     launch_state="not_launched", request="req-1",
                     reconciled_result="no_dispatch_created", worker_present=True, evidence="ev-1", expect=2)
        # Ambiguous reconciled_result -> rejected
        self.observe(run, "settle_intent", decision_id=dec["decision_id"],
                     launch_state="not_launched", request="req-1",
                     reconciled_result="unknown", worker_present=False, evidence="ev-1", expect=2)
        # Active uncertain request -> MUST settle uncertain first
        self.observe(run, "uncertain", request="req-1")
        self.observe(run, "settle_intent", decision_id=dec["decision_id"],
                     launch_state="not_launched", request="req-1",
                     reconciled_result="no_dispatch_created", worker_present=False, evidence="ev-1", expect=2)
        self.observe(run, "settle", request="req-1", evidence="req-show-empty")
        # Complete proof matching recorded launch_request succeeds
        self.observe(run, "settle_intent", decision_id=dec["decision_id"],
                     launch_state="not_launched", request="req-1",
                     reconciled_result="no_dispatch_created", worker_present=False, evidence="ev-ok")
        _, st = FLOW.load_run(run, self.repo)
        self.assertEqual(st["decisions"][dec["decision_id"]]["launch_state"], "not_launched")

    def test_suspect2_inline_build_uses_frozen_decision_unaffected_by_later_quota_change(self):
        run = self.init("--agy-approval", "agy-ok",
                        "--experiment", "astra_build", "--experiment", "inline_m",
                        "--trusted-local", "--inline-context", "reusable",
                        "--conductor-model", "gpt-6.3-astra", "--conductor-effort", "high")
        self.triage(run, feature=True, write_scopes=1)
        self.observe(run, "inline", session="owner", approval="appr-1",
                     model="gpt-6.3-astra", effort="high")
        (self.repo / "src/app.py").write_text("print('inline-m')\n")
        fp = self.run_flow("candidate", "--run", run)["fingerprint"]
        self.run_flow("checks", "--run", run)
        dec_r = self.decide(run, "review", "--fingerprint", fp)
        self.assertEqual(dec_r["selected"]["model"], "gemini-4-neon")
        self.start_worker(run, dec_r, "s-neon", fingerprint=fp, model_verified_evidence="mv-n")
        self.run_flow("verdict", "--run", run, "--reviewer", "primary", "--verdict", "PASS",
                      "--dispatch", "d-s-neon", "--session", "s-neon", "--fingerprint", fp, "--evidence", "v-n")
        # Block BOTH Neon and Sonnet AFTER inline build and Neon review finished
        self.observe(run, "quota_block", quota_scope="model", model="gemini-4-neon",
                     reason="usage_limit_reached", evidence="q-n")
        self.observe(run, "quota_block", quota_scope="model", model="claude-sonnet-5-5",
                     reason="usage_limit_reached", evidence="q-s")
        # Frozen inline build + frozen Neon review MUST remain ACCEPTED (no retroactive route() re-check!)
        self.assertTrue(self.run_flow("accept", "--run", run)["accepted"])

    def test_suspect3_fix_round_enforces_same_build_dispatch_session_and_model(self):
        run = self.init("--agy-approval", "agy-ok")
        self.triage(run, feature=True)
        dec_b = self.decide(run, "build", "--scope", "src")
        self.start_worker(run, dec_b, "s-w1", dispatch="d-w1", scope=["src"])
        (self.repo / "src/app.py").write_text("print('v1')\n")
        self.observe(run, "release", result="PASS", session="s-w1", dispatch="d-w1", evidence="b1")
        fp1 = self.run_flow("candidate", "--run", run)["fingerprint"]
        self.run_flow("checks", "--run", run)
        dec_r = self.decide(run, "review", "--fingerprint", fp1)
        self.start_worker(run, dec_r, "s-neon", fingerprint=fp1, model_verified_evidence="mv-n")
        self.run_flow("verdict", "--run", run, "--reviewer", "primary", "--verdict", "FAIL",
                      "--dispatch", "d-s-neon", "--session", "s-neon", "--fingerprint", fp1, "--evidence", "fail-1")
        self.observe(run, "fix")
        dec_fix = self.decide(run, "build", "--scope", "src")
        self.assertEqual(dec_fix["selected"]["model"], "gpt-6.3-astra")
        self.assertEqual(dec_fix["required_dispatch"], "d-w1")
        self.assertEqual(dec_fix["required_session"], "s-w1")
        # Starting fix with a DIFFERENT dispatch or session MUST be rejected!
        self.start_worker(run, dec_fix, "s-w2", dispatch="d-w2", scope=["src"], expect=2)
        self.start_worker(run, dec_fix, "s-w1", dispatch="d-w2", scope=["src"], expect=2)
        # Reusing the ORIGINAL build dispatch and session succeeds
        self.start_worker(run, dec_fix, "s-w1", dispatch="d-w1", scope=["src"])

    def test_e2e_ui_sonnet_limit_during_review_sol_accepts_via_fresh_astra_and_astra_writer_holds(self):
        # Part A: Sol wrote M UI -> Sonnet hits limit during review -> fresh Astra reviews+QA -> ACCEPTED
        repo_a = self._new_repo("e2e-ui-sol")
        run_sol = self.init("--profile", "economy", "--agy-approval", "agy-ok", repo=repo_a)
        self.triage(run_sol, feature=True, browser_change=True, repo=repo_a)
        dec_b = self.decide(run_sol, "build", "--scope", "src", repo=repo_a)
        self.assertEqual((dec_b["selected"]["model"], dec_b["selected"]["effort"]), ("gpt-6.2-sol", "high"))
        self.start_worker(run_sol, dec_b, "s-sol", scope=["src"], repo=repo_a)
        (repo_a / "src/app.py").write_text("print('ui-sol')\n")
        self.observe(run_sol, "release", result="PASS", session="s-sol", dispatch="d-s-sol", evidence="b-sol", repo=repo_a)
        fp = self.run_flow("candidate", "--run", run_sol, repo=repo_a)["fingerprint"]
        self.run_flow("checks", "--run", run_sol, repo=repo_a)
        # Sonnet hits limit during review
        self.observe(run_sol, "quota_block", quota_scope="model", model="claude-sonnet-5-5",
                     reason="usage_limit_reached", evidence="q-sonnet", repo=repo_a)
        dec_r = self.decide(run_sol, "review", "--fingerprint", fp, repo=repo_a)
        self.assertEqual((dec_r["selected"]["model"], dec_r["selected"]["effort"]), ("gpt-6.3-astra", "high"))
        self.assertTrue(dec_r["qa_capable"])
        self.assertTrue(dec_r["reduced_independence"])
        self.start_worker(run_sol, dec_r, "s-fresh-astra", fingerprint=fp, repo=repo_a)
        self.run_flow("verdict", "--run", run_sol, "--reviewer", "primary", "--verdict", "PASS",
                      "--dispatch", "d-s-fresh-astra", "--session", "s-fresh-astra",
                      "--fingerprint", fp, "--evidence", "v-qa", "--qa", "qa-astra", "--qa-until", "4102444800",
                      repo=repo_a)
        self.assertTrue(self.run_flow("accept", "--run", run_sol, repo=repo_a)["accepted"])

        # Part B: Astra wrote M UI -> Sonnet hits limit during review -> HOLD and accept=False
        repo_b = self._new_repo("e2e-ui-astra")
        run_a = self.init("--agy-approval", "agy-ok", repo=repo_b)
        self.triage(run_a, feature=True, browser_change=True, repo=repo_b)
        dec_ba = self.decide(run_a, "build", "--scope", "src", repo=repo_b)
        self.assertEqual((dec_ba["selected"]["model"], dec_ba["selected"]["effort"]), ("gpt-6.3-astra", "medium"))
        self.start_worker(run_a, dec_ba, "s-astra", scope=["src"], repo=repo_b)
        (repo_b / "src/app.py").write_text("print('ui-astra')\n")
        self.observe(run_a, "release", result="PASS", session="s-astra", dispatch="d-s-astra", evidence="b-a", repo=repo_b)
        fp_a = self.run_flow("candidate", "--run", run_a, repo=repo_b)["fingerprint"]
        self.run_flow("checks", "--run", run_a, repo=repo_b)
        self.observe(run_a, "quota_block", quota_scope="model", model="claude-sonnet-5-5",
                     reason="usage_limit_reached", evidence="q-sonnet-b", repo=repo_b)
        self.decide(run_a, "review", "--fingerprint", fp_a, expect=2, repo=repo_b)
        self.assertEqual(self.run_flow("next", "--run", run_a, repo=repo_b)["state"], "HOLD")
        self.assertFalse(self.run_flow("accept", "--run", run_a, repo=repo_b)["accepted"])

    def test_e2e_astra_m_neon_and_sonnet_unavailable_after_build_holds_and_rejects_accept(self):
        run = self.init("--agy-approval", "agy-ok")
        self.triage(run, feature=True)
        dec_b = self.decide(run, "build", "--scope", "src")
        self.assertEqual(dec_b["selected"]["model"], "gpt-6.3-astra")
        self.start_worker(run, dec_b, "s-astra", scope=["src"])
        (self.repo / "src/app.py").write_text("print('m-astra')\n")
        self.observe(run, "release", result="PASS", session="s-astra", dispatch="d-s-astra", evidence="b-done")
        fp = self.run_flow("candidate", "--run", run)["fingerprint"]
        self.run_flow("checks", "--run", run)
        self.observe(run, "quota_block", quota_scope="model", model="gemini-4-neon",
                     reason="usage_limit_reached", evidence="q-neon")
        self.observe(run, "quota_block", quota_scope="model", model="claude-sonnet-5-5",
                     reason="spend_limit_reached", evidence="q-sonnet")
        self.decide(run, "review", "--fingerprint", fp, expect=2)
        self.assertEqual(self.run_flow("next", "--run", run)["state"], "HOLD")
        self.assertFalse(self.run_flow("accept", "--run", run)["accepted"])

    def test_e2e_economy_s_with_test_path_escalates_to_m_and_requires_review_for_accept(self):
        run = self.init("--profile", "economy", "--agy-approval", "agy-ok", scope=("src/app.py", "tests/test_app.py"))
        self.small(run)
        dec_b = self.decide(run, "build", "--scope", "src/app.py", "tests/test_app.py")
        self.assertEqual(dec_b["tier"], "M")
        self.assertEqual((dec_b["selected"]["model"], dec_b["selected"]["effort"]), ("gpt-6.2-sol", "high"))
        self.start_worker(run, dec_b, "s-sol", scope=["src/app.py", "tests/test_app.py"])
        (self.repo / "src/app.py").write_text("print('esc')\n")
        (self.repo / "tests/test_app.py").write_text("assert 1 == 1\n")
        self.observe(run, "release", result="PASS", session="s-sol", dispatch="d-s-sol", evidence="b-sol")
        fp = self.run_flow("candidate", "--run", run)["fingerprint"]
        self.run_flow("checks", "--run", run)
        # Must NOT accept without M review
        self.assertFalse(self.run_flow("accept", "--run", run)["accepted"])
        dec_r = self.decide(run, "review", "--fingerprint", fp)
        self.assertEqual(dec_r["selected"]["model"], "gemini-4-neon")
        self.start_worker(run, dec_r, "s-neon", fingerprint=fp, model_verified_evidence="mv-n")
        self.run_flow("verdict", "--run", run, "--reviewer", "primary", "--verdict", "PASS",
                      "--dispatch", "d-s-neon", "--session", "s-neon", "--fingerprint", fp, "--evidence", "v-n")
        self.assertTrue(self.run_flow("accept", "--run", run)["accepted"])

    def test_e2e_ui_sonnet_blocked_before_build_sol_and_fresh_astra_qa_accepts(self):
        run = self.init("--agy-approval", "agy-ok")
        self.triage(run, feature=True, browser_change=True)
        self.observe(run, "quota_block", quota_scope="model", model="claude-sonnet-5-5",
                     reason="usage_limit_reached", evidence="q-sonnet-pre")
        dec_b = self.decide(run, "build", "--scope", "src")
        self.assertEqual((dec_b["selected"]["model"], dec_b["selected"]["effort"]), ("gpt-6.2-sol", "high"))
        self.assertEqual(dec_b["paired_review"]["primary"]["model"], "gpt-6.3-astra")
        self.start_worker(run, dec_b, "s-sol", scope=["src"])
        (self.repo / "src/app.py").write_text("print('ui-pre')\n")
        self.observe(run, "release", result="PASS", session="s-sol", dispatch="d-s-sol", evidence="b-sol")
        fp = self.run_flow("candidate", "--run", run)["fingerprint"]
        self.run_flow("checks", "--run", run)
        dec_r = self.decide(run, "review", "--fingerprint", fp)
        self.assertEqual((dec_r["selected"]["model"], dec_r["selected"]["effort"]), ("gpt-6.3-astra", "high"))
        self.start_worker(run, dec_r, "s-fresh-astra", fingerprint=fp)
        # Missing QA blocks verdict
        self.run_flow("verdict", "--run", run, "--reviewer", "primary", "--verdict", "PASS",
                      "--dispatch", "d-s-fresh-astra", "--session", "s-fresh-astra",
                      "--fingerprint", fp, "--evidence", "v-no-qa", expect=2)
        self.run_flow("verdict", "--run", run, "--reviewer", "primary", "--verdict", "PASS",
                      "--dispatch", "d-s-fresh-astra", "--session", "s-fresh-astra",
                      "--fingerprint", fp, "--evidence", "v-qa", "--qa", "qa-ok", "--qa-until", "4102444800")
        self.assertTrue(self.run_flow("accept", "--run", run)["accepted"])


class RecheckFixRegressionTests(Policy8Base):
    def test_N1_recovery_writer_two_fix_rounds_and_third_fix_holds(self):
        run = self.init("--agy-approval", "agy-ok")
        self.triage(run, feature=True)
        # 1st writer (Astra) crashes -> recovery #1 picks Sol high
        d1 = self.decide(run, "build", "--scope", "src")
        self.assertEqual(d1["selected"]["model"], "gpt-6.3-astra")
        self.observe(run, "denied", decision_id=d1["decision_id"], denied_dispatch="dd1",
                     exited=True, reason="worker_crashed", evidence="e1")
        d2 = self.decide(run, "build", "--scope", "src")
        self.assertEqual(d2["selected"]["model"], "gpt-6.2-sol")
        self.assertEqual(d2["recovery_count"], 1)
        self.start_worker(run, d2, "s-sol", dispatch="d-sol", scope=["src"])
        (self.repo / "src/app.py").write_text("print('v1')\n")
        self.observe(run, "release", result="PASS", session="s-sol", dispatch="d-sol", evidence="b1")
        fp1 = self.run_flow("candidate", "--run", run)["fingerprint"]
        self.run_flow("checks", "--run", run)
        # Review 1 FAIL -> Fix round 1 (must succeed without hitting recovery exhausted!)
        dr1 = self.decide(run, "review", "--fingerprint", fp1)
        self.start_worker(run, dr1, "s-n1", fingerprint=fp1, model_verified_evidence="mv-n1")
        self.run_flow("verdict", "--run", run, "--reviewer", "primary", "--verdict", "FAIL",
                      "--dispatch", "d-s-n1", "--session", "s-n1", "--fingerprint", fp1, "--evidence", "f1")
        self.observe(run, "fix")
        df1 = self.decide(run, "build", "--scope", "src")
        self.assertEqual(df1["selected"]["model"], "gpt-6.2-sol")
        self.assertEqual(df1["required_dispatch"], "d-sol")
        self.assertFalse(df1["recovery_attempt"])
        self.start_worker(run, df1, "s-sol", dispatch="d-sol", scope=["src"])
        (self.repo / "src/app.py").write_text("print('v2')\n")
        self.observe(run, "release", result="PASS", session="s-sol", dispatch="d-sol", evidence="b2")
        fp2 = self.run_flow("candidate", "--run", run)["fingerprint"]
        self.run_flow("checks", "--run", run)
        # Review 2 FAIL -> Fix round 2 (must succeed!)
        dr2 = self.decide(run, "review", "--fingerprint", fp2)
        self.start_worker(run, dr2, "s-n2", fingerprint=fp2, model_verified_evidence="mv-n2")
        self.run_flow("verdict", "--run", run, "--reviewer", "primary", "--verdict", "FAIL",
                      "--dispatch", "d-s-n2", "--session", "s-n2", "--fingerprint", fp2, "--evidence", "f2")
        self.observe(run, "fix")
        df2 = self.decide(run, "build", "--scope", "src")
        self.assertEqual(df2["selected"]["model"], "gpt-6.2-sol")
        self.assertEqual(df2["required_dispatch"], "d-sol")
        self.start_worker(run, df2, "s-sol", dispatch="d-sol", scope=["src"])
        (self.repo / "src/app.py").write_text("print('v3')\n")
        self.observe(run, "release", result="PASS", session="s-sol", dispatch="d-sol", evidence="b3")
        fp3 = self.run_flow("candidate", "--run", run)["fingerprint"]
        self.run_flow("checks", "--run", run)
        # Review 3 FAIL -> 3rd fix MUST HOLD (fix budget = 2 exhausted)
        dr3 = self.decide(run, "review", "--fingerprint", fp3)
        self.start_worker(run, dr3, "s-n3", fingerprint=fp3, model_verified_evidence="mv-n3")
        self.run_flow("verdict", "--run", run, "--reviewer", "primary", "--verdict", "FAIL",
                      "--dispatch", "d-s-n3", "--session", "s-n3", "--fingerprint", fp3, "--evidence", "f3")
        self.assertEqual(self.run_flow("next", "--run", run)["state"], "HOLD")
        self.observe(run, "fix", expect=2)

    def test_N1_recovery_reviewer_rereview_and_second_denial_holds(self):
        # Part A: Neon denied -> Sonnet recovery FAIL -> fix -> re-review Sonnet PASS -> ACCEPTED
        run = self.init("--agy-approval", "agy-ok")
        self.triage(run, feature=True)
        db = self.decide(run, "build", "--scope", "src")
        self.start_worker(run, db, "s-w", dispatch="d-w", scope=["src"])
        (self.repo / "src/app.py").write_text("print('v1')\n")
        self.observe(run, "release", result="PASS", session="s-w", dispatch="d-w", evidence="b1")
        fp1 = self.run_flow("candidate", "--run", run)["fingerprint"]
        self.run_flow("checks", "--run", run)
        dr1 = self.decide(run, "review", "--fingerprint", fp1)
        self.assertEqual(dr1["selected"]["model"], "gemini-4-neon")
        self.observe(run, "denied", decision_id=dr1["decision_id"], denied_dispatch="d-n1",
                     exited=True, reason="model_unavailable", evidence="e-n1")
        dr2 = self.decide(run, "review", "--fingerprint", fp1)
        self.assertEqual(dr2["selected"]["model"], "claude-sonnet-5-5")
        self.assertEqual(dr2["recovery_count"], 1)
        self.start_worker(run, dr2, "s-son1", fingerprint=fp1)
        self.run_flow("verdict", "--run", run, "--reviewer", "primary", "--verdict", "FAIL",
                      "--dispatch", "d-s-son1", "--session", "s-son1", "--fingerprint", fp1, "--evidence", "f1")
        self.observe(run, "fix")
        df = self.decide(run, "build", "--scope", "src")
        self.start_worker(run, df, "s-w", dispatch="d-w", scope=["src"])
        (self.repo / "src/app.py").write_text("print('v2')\n")
        self.observe(run, "release", result="PASS", session="s-w", dispatch="d-w", evidence="b2")
        fp2 = self.run_flow("candidate", "--run", run)["fingerprint"]
        self.run_flow("checks", "--run", run)
        # Re-review uses Sonnet again, NOT counted as recovery!
        dr3 = self.decide(run, "review", "--fingerprint", fp2)
        self.assertEqual(dr3["selected"]["model"], "claude-sonnet-5-5")
        self.assertFalse(dr3["recovery_attempt"])
        self.assertEqual(dr3["recovery_count"], 1)
        # If this re-reviewer is ALSO denied -> recovery budget already spent -> HOLD!
        self.observe(run, "denied", decision_id=dr3["decision_id"], denied_dispatch="d-son2",
                     exited=True, reason="usage_limit_reached", evidence="e-son2")
        self.assertEqual(self.run_flow("next", "--run", run)["state"], "HOLD")
        self.decide(run, "review", "--fingerprint", fp2, expect=2)

    def test_N2_external_evidence_root_blocks_other_worktree_uncommitted_committed_and_allows_after_discard(self):
        ext = Path(self.tmp.name).resolve() / "ext-evidence"
        ext.mkdir(mode=0o700)
        other_repo = self._new_repo("unrelated-repo")
        with patch.dict(os.environ, CODING_FLOW_EVIDENCE_ROOT=str(ext)):
            run1 = self.init("--profile", "economy", "--agy-approval", "agy-ok", scope=("src/app.py",))
            self.small(run1)
            dec = self.decide(run1, "build", "--scope", "src/app.py")
            self.start_worker(run1, dec, "s-h", scope=["src/app.py"], model_verified_evidence="mv-h")
            (self.repo / "src/app.py").write_text("print('hydrogen-ext')\n")
            self.observe(run1, "release", result="PASS", session="s-h", dispatch="d-s-h", evidence="done-h")
            # Unrelated repo under same external root MUST NOT be blocked
            unrelated_run = self.init(scope=("src",), repo=other_repo)
            self.assertEqual(self.run_flow("next", "--run", unrelated_run, repo=other_repo)["state"], "INIT")
            # Sibling worktree BEFORE commit MUST be blocked
            wt1 = Path(self.tmp.name) / "wt-ext-1"
            git(self.repo, "worktree", "add", "-q", str(wt1), "-b", "branch-wt1")
            err1 = self.init(scope=("src",), repo=wt1, expect=2)["error"]
            self.assertIn("HOLD", err1)
            self.assertIn(run1, err1)
            # Commit in main repo -> another worktree at HEAD MUST STILL be blocked!
            git(self.repo, "commit", "-qam", "wip-ext")
            wt2 = Path(self.tmp.name) / "wt-ext-2"
            git(self.repo, "worktree", "add", "-q", str(wt2), "HEAD")
            err2 = self.init(scope=("src",), repo=wt2, expect=2)["error"]
            self.assertIn("HOLD", err2)
            self.assertIn(run1, err2)
            # Restore origin_tree in original repo and discard -> now wt2 init succeeds!
            git(self.repo, "checkout", "HEAD~1", "--", "src/app.py")
            self.observe(run1, "discard", approval="disc-ext-ok")
            run2 = self.init(scope=("src",), repo=wt2)
            self.assertEqual(self.run_flow("next", "--run", run2, repo=wt2)["state"], "INIT")

    def test_N3_launch_request_binding_and_settle_intent_validation(self):
        run = self.init()
        self.triage(run, feature=True, write_scopes=2)
        # 1. Decision WITHOUT launch_request: cannot settle as no_dispatch_created or with arbitrary request ID
        d1 = self.decide(run, "build", "--scope", "src/app.py")
        self.observe(run, "settle_intent", decision_id=d1["decision_id"], launch_state="not_launched",
                     request="never-seen-req", reconciled_result="no_dispatch_created",
                     worker_present=False, evidence="ev-bad1", expect=2)
        self.observe(run, "settle_intent", decision_id=d1["decision_id"], launch_state="not_launched",
                     reconciled_result="no_dispatch_created", worker_present=False, evidence="ev-bad2", expect=2)
        self.observe(run, "settle_intent", decision_id=d1["decision_id"], launch_state="not_launched",
                     request="bogus-req", reconciled_result="not_sent_before_request",
                     worker_present=False, evidence="ev-bad3", expect=2)
        # Valid pre-request settlement (no launch_request recorded, not_sent_before_request, no request)
        self.observe(run, "settle_intent", decision_id=d1["decision_id"], launch_state="not_launched",
                     reconciled_result="not_sent_before_request", worker_present=False, evidence="ev-pre-ok")

        # 2. Decisions WITH launch_request recorded before/at worker-start
        d2 = self.decide(run, "build", "--scope", "src/app.py")
        d3 = self.decide(run, "build", "--scope", "src/other.py")
        self.observe(run, "launch_request", decision_id=d2["decision_id"], request="req-d2")
        # Duplicate request ID across decisions MUST be rejected
        self.observe(run, "launch_request", decision_id=d3["decision_id"], request="req-d2", expect=2)
        self.observe(run, "launch_request", decision_id=d3["decision_id"], request="req-d3")
        # Settling d2 with d3's request ID or unrecorded ID or not_sent_before_request MUST fail
        self.observe(run, "settle_intent", decision_id=d2["decision_id"], launch_state="not_launched",
                     request="req-d3", reconciled_result="no_dispatch_created",
                     worker_present=False, evidence="ev-wrong-dec", expect=2)
        self.observe(run, "settle_intent", decision_id=d2["decision_id"], launch_state="not_launched",
                     request="never-seen", reconciled_result="no_dispatch_created",
                     worker_present=False, evidence="ev-unrec", expect=2)
        self.observe(run, "settle_intent", decision_id=d2["decision_id"], launch_state="not_launched",
                     reconciled_result="not_sent_before_request",
                     worker_present=False, evidence="ev-wrong-mode", expect=2)
        # Uncertain request blocks settling d2 until settled
        self.observe(run, "uncertain", request="req-d2")
        self.observe(run, "settle_intent", decision_id=d2["decision_id"], launch_state="not_launched",
                     request="req-d2", reconciled_result="no_dispatch_created",
                     worker_present=False, evidence="ev-unc", expect=2)
        self.observe(run, "settle", request="req-d2", evidence="req-show-none")
        # Matching recorded request ID succeeds!
        self.observe(run, "settle_intent", decision_id=d2["decision_id"], launch_state="not_launched",
                     request="req-d2", reconciled_result="no_dispatch_created",
                     worker_present=False, evidence="ev-ok-d2")
        _, st = FLOW.load_run(run, self.repo)
        self.assertEqual(st["decisions"][d2["decision_id"]]["launch_state"], "not_launched")

    def test_policy1_active_non_writing_writer_blocks_other_worktree_until_confirmed_non_writer(self):
        run = self.init()
        self.small(run)
        d = self.decide(run, "build", "--scope", "src")
        self.start_worker(run, d, "s-active", scope=["src"])
        wt = Path(self.tmp.name) / "wt-pol1"
        git(self.repo, "worktree", "add", "-q", str(wt), "-b", "branch-pol1")
        # Active writer with no confirmed non-write MUST block new Run in sibling worktree
        err = self.init(scope=("src",), repo=wt, expect=2)["error"]
        self.assertIn("HOLD", err)
        self.assertIn(run, err)
        # Once confirmed exited with wrote=False (unchanged tree), sibling worktree init is allowed
        self.triage(run, feature=True)
        self.observe(run, "release", result="STOPPED", session="s-active", dispatch="d-s-active",
                     evidence="stop-nw", wrote=False)
        run2 = self.init(scope=("src",), repo=wt)
        self.assertEqual(self.run_flow("next", "--run", run2, repo=wt)["state"], "INIT")

    def test_policy2_corrupted_run_file_and_missing_workspace_hold_with_run_id(self):
        # 1. Corrupted JSON in same repo's runs root MUST HOLD naming the run ID/path (not skip!)
        run = self.init()
        path, _ = FLOW.load_run(run, self.repo)
        path.write_text("{corrupted json")
        err = self.init(scope=("src",), expect=2)["error"]
        self.assertIn("HOLD", err)
        self.assertIn(run, err)

        # 2. Unresolved Run whose workspace directory disappeared MUST HOLD naming the run ID
        ext = Path(self.tmp.name).resolve() / "ext-missing"
        ext.mkdir(mode=0o700)
        repo_m = self._new_repo("repo-missing-parent")
        wt_live = Path(self.tmp.name) / "wt-live"
        git(repo_m, "worktree", "add", "-q", str(wt_live), "-b", "live-br")
        wt_gone = Path(self.tmp.name) / "wt-gone"
        git(repo_m, "worktree", "add", "-q", str(wt_gone), "-b", "gone-br")
        with patch.dict(os.environ, CODING_FLOW_EVIDENCE_ROOT=str(ext)):
            run_g = self.init(scope=("src",), repo=wt_gone)
            self.triage(run_g, known_fix=True, deterministic_check=True, files=1, write_scopes=1, repo=wt_gone)
            dg = self.decide(run_g, "build", "--scope", "src", repo=wt_gone)
            self.start_worker(run_g, dg, "s-g", scope=["src"], repo=wt_gone)
            (wt_gone / "src/app.py").write_text("print('gone')\n")
            self.observe(run_g, "release", result="PASS", session="s-g", dispatch="d-s-g",
                         evidence="done-g", repo=wt_gone)
            # Remove wt_gone directory completely without discarding or continuing
            import shutil
            shutil.rmtree(wt_gone)
            err_gone = self.init(scope=("src",), repo=wt_live, expect=2)["error"]
            self.assertIn("HOLD", err_gone)
            self.assertIn(run_g, err_gone)

    def test_M1_build_start_scope_and_out_of_scope_release_hold(self):
        # 1. Start outside decided scope MUST be rejected (even after denial on another scope)
        run = self.init()
        self.triage(run, feature=True, write_scopes=2)
        d1 = self.decide(run, "build", "--scope", "src/app.py")
        self.observe(run, "denied", decision_id=d1["decision_id"], denied_dispatch="dd1",
                     exited=True, reason="worker_crashed", evidence="ev-d1")
        d2 = self.decide(run, "build", "--scope", "src/other.py")
        err_out = self.start_worker(run, d2, "s-out", scope=["src/app.py"], expect=2)["error"]
        self.assertIn("HOLD", err_out)
        # Wider scope than decided scope MUST also be rejected
        err_wide = self.start_worker(run, d2, "s-wide", scope=["src"], expect=2)["error"]
        self.assertIn("HOLD", err_wide)
        # Settle d2 so we can test narrower scope cleanly
        self.observe(run, "settle_intent", decision_id=d2["decision_id"],
                     launch_state="not_launched", reconciled_result="not_sent_before_request",
                     worker_present=False, evidence="ev-settle-d2")

        # 2. Narrower start scope inside decided scope MUST be allowed
        repo2 = self._new_repo("repo-m1-narrow")
        run2 = self.init(scope=("src",), repo=repo2)
        self.triage(run2, known_fix=True, deterministic_check=True, files=1, write_scopes=1, repo=repo2)
        d_broad = self.decide(run2, "build", "--scope", "src", repo=repo2)
        self.start_worker(run2, d_broad, "s-narrow", scope=["src/app.py"], repo=repo2)
        (repo2 / "src/app.py").write_text("print('narrow-ok')\n")
        self.observe(run2, "release", result="PASS", session="s-narrow", dispatch="d-s-narrow",
                     evidence="ev-narrow", repo=repo2)
        self.run_flow("candidate", "--run", run2, repo=repo2)
        self.run_flow("checks", "--run", run2, repo=repo2)
        self.assertTrue(self.run_flow("accept", "--run", run2, repo=repo2)["accepted"])

        # 3. Editing a file outside assigned/decided scope after start MUST HOLD on release
        repo3 = self._new_repo("repo-m1-violation")
        run3 = self.init(scope=("src",), repo=repo3)
        self.triage(run3, feature=True, repo=repo3)
        d_app = self.decide(run3, "build", "--scope", "src/app.py", repo=repo3)
        self.start_worker(run3, d_app, "s-viol", scope=["src/app.py"], repo=repo3)
        (repo3 / "src/other.py").write_text("print('unauthorized')\n")
        err_rel = self.observe(run3, "release", result="PASS", session="s-viol", dispatch="d-s-viol",
                               evidence="ev-viol", expect=2, repo=repo3)["error"]
        self.assertIn("HOLD", err_rel)
        # Writer must NOT have been accepted/released
        self.assertFalse(self.run_flow("accept", "--run", run3, repo=repo3)["accepted"])
        # Even if a tampered state recorded out-of-scope changed_files or scope, observed() MUST HOLD
        _, st3 = FLOW.load_run(run3, repo3)
        actor3 = dict(st3["actors"][-1], released="ev-tamper", wrote=True, changed_files=["src/other.py"])
        with self.assertRaises(FLOW.FlowError) as ctx_ch:
            FLOW.observed(st3, actor3, "build")
        self.assertIn("HOLD", str(ctx_ch.exception))
        actor3_bad_scope = dict(st3["actors"][-1], released="ev-tamper", wrote=True, scope=["src/other.py"])
        with self.assertRaises(FLOW.FlowError) as ctx_sc:
            FLOW.observed(st3, actor3_bad_scope, "build")
        self.assertIn("HOLD", str(ctx_sc.exception))
        # Review/QA decision fingerprint mismatch MUST also be rejected in observed()
        repo4 = self._new_repo("repo-m1-revfp")
        run4 = self.init(scope=("src",), repo=repo4)
        self.triage(run4, feature=True, browser_change=True, repo=repo4)
        d_b4 = self.decide(run4, "build", "--scope", "src", repo=repo4)
        self.start_worker(run4, d_b4, "s-b4", scope=["src"], repo=repo4)
        (repo4 / "src/app.py").write_text("print('ui')\n")
        self.observe(run4, "release", result="PASS", session="s-b4", dispatch="d-s-b4", evidence="ev-b4", repo=repo4)
        fp4 = self.run_flow("candidate", "--run", run4, repo=repo4)["fingerprint"]
        self.run_flow("checks", "--run", run4, repo=repo4)
        dec_r4 = self.decide(run4, "review", "--fingerprint", fp4, repo=repo4)
        self.assertTrue(dec_r4["qa_capable"])
        self.start_worker(run4, dec_r4, "s-r4", fingerprint=fp4, repo=repo4)
        _, st4 = FLOW.load_run(run4, repo4)
        rev_actor = dict(st4["actors"][-1], fingerprint="stale-fp")
        with self.assertRaises(FLOW.FlowError) as ctx_rfp:
            FLOW.observed(st4, rev_actor, "review")
        self.assertIn("review decision fingerprint mismatch", str(ctx_rfp.exception))

    def test_M2_pending_build_intent_blocks_other_worktree_until_settled(self):
        # 1. Pending build intent WITHOUT launch_request blocks sibling worktree init
        run = self.init("--profile", "economy", "--agy-approval", "agy-ok", scope=("src/app.py",))
        self.small(run)
        dec = self.decide(run, "build", "--scope", "src/app.py")
        wt = Path(self.tmp.name) / "wt-m2"
        git(self.repo, "worktree", "add", "-q", str(wt), "-b", "branch-m2")
        err_no_req = self.init(scope=("src",), repo=wt, expect=2)["error"]
        self.assertIn("HOLD", err_no_req)
        self.assertIn(run, err_no_req)

        # 2. Pending build intent WITH launch_request also blocks sibling worktree init
        self.observe(run, "launch_request", decision_id=dec["decision_id"], request="req-m2")
        err_with_req = self.init(scope=("src",), repo=wt, expect=2)["error"]
        self.assertIn("HOLD", err_with_req)
        self.assertIn(run, err_with_req)

        # 3. After settle_intent (not_launched), sibling worktree init is allowed
        self.observe(run, "settle_intent", decision_id=dec["decision_id"],
                     launch_state="not_launched", request="req-m2",
                     reconciled_result="no_dispatch_created", worker_present=False, evidence="ev-m2-settle")
        run_wt = self.init(scope=("src",), repo=wt)
        self.assertEqual(self.run_flow("next", "--run", run_wt, repo=wt)["state"], "INIT")

    def test_M3_evidence_root_switch_index_corruption_and_repo_isolation(self):
        import shutil
        # 1. External evidence root -> default storage switch MUST HOLD
        ext = Path(self.tmp.name).resolve() / "ext-m3"
        ext.mkdir(mode=0o700)
        with patch.dict(os.environ, CODING_FLOW_EVIDENCE_ROOT=str(ext)):
            run_ext = self.init("--profile", "economy", "--agy-approval", "agy-ok", scope=("src/app.py",))
            self.small(run_ext)
            dec = self.decide(run_ext, "build", "--scope", "src/app.py")
            self.start_worker(run_ext, dec, "s-h", scope=["src/app.py"], model_verified_evidence="mv-h")
            (self.repo / "src/app.py").write_text("print('m3-ext')\n")
            self.observe(run_ext, "release", result="PASS", session="s-h", dispatch="d-s-h", evidence="ev-h")
        err_to_default = self.init(scope=("src",), expect=2)["error"]
        self.assertIn("HOLD", err_to_default)
        self.assertIn(run_ext, err_to_default)

        # 2. Other unrelated repository MUST NOT be blocked by self.repo's unresolved Run
        other_repo = self._new_repo("repo-m3-other")
        run_other = self.init(scope=("src",), repo=other_repo)
        self.assertEqual(self.run_flow("next", "--run", run_other, repo=other_repo)["state"], "INIT")

        # 3. Default storage -> external evidence root switch MUST HOLD
        repo_d2e = self._new_repo("repo-m3-d2e")
        run_def = self.init(scope=("src",), repo=repo_d2e)
        self.triage(run_def, feature=True, repo=repo_d2e)
        dec_d = self.decide(run_def, "build", "--scope", "src", repo=repo_d2e)
        self.start_worker(run_def, dec_d, "s-d", scope=["src"], repo=repo_d2e)
        (repo_d2e / "src/app.py").write_text("print('m3-def')\n")
        self.observe(run_def, "release", result="PASS", session="s-d", dispatch="d-s-d", evidence="ev-d", repo=repo_d2e)
        ext2 = Path(self.tmp.name).resolve() / "ext-m3-2"
        ext2.mkdir(mode=0o700)
        with patch.dict(os.environ, CODING_FLOW_EVIDENCE_ROOT=str(ext2)):
            err_to_ext = self.init(scope=("src",), repo=repo_d2e, expect=2)["error"]
            self.assertIn("HOLD", err_to_ext)
            self.assertIn(run_def, err_to_ext)

        # 4. Corrupted common-dir run index MUST HOLD (both default and external)
        repo_corrupt = self._new_repo("repo-m3-corrupt")
        run_c = self.init(scope=("src",), repo=repo_corrupt)
        git_idx = FLOW._run_index_path(FLOW._git_common_dir(repo_corrupt))
        self.assertTrue(git_idx.is_file())
        # Verify index contains only paths, storage/status/origin_tree and Run ID (no objective/secrets)
        idx_text = git_idx.read_text(encoding="utf-8")
        self.assertIn(run_c, idx_text)
        self.assertNotIn("fix label", idx_text)
        git_idx.write_text("{corrupt-index")
        err_idx = self.init(scope=("src",), repo=repo_corrupt, expect=2)["error"]
        self.assertIn("HOLD", err_idx)
        with patch.dict(os.environ, CODING_FLOW_EVIDENCE_ROOT=str(ext2)):
            err_idx_ext = self.init(scope=("src",), repo=repo_corrupt, expect=2)["error"]
            self.assertIn("HOLD", err_idx_ext)

        # 5. External-storage Run also uses the single common-dir run index; corruption HOLDs
        repo_corrupt_ext = self._new_repo("repo-m3-corrupt-ext")
        with patch.dict(os.environ, CODING_FLOW_EVIDENCE_ROOT=str(ext2)):
            run_ce = self.init(scope=("src",), repo=repo_corrupt_ext)
        idx_ce = FLOW._run_index_path(FLOW._git_common_dir(repo_corrupt_ext))
        self.assertTrue(idx_ce.is_file())
        self.assertIn(run_ce, idx_ce.read_text(encoding="utf-8"))
        idx_ce.write_text("{corrupt-ext-index")
        err_eidx = self.init(scope=("src",), repo=repo_corrupt_ext, expect=2)["error"]
        self.assertIn("HOLD", err_eidx)

    def test_M4_corrupt_run_of_pruned_worktree_holds_via_index(self):
        import shutil
        ext = Path(self.tmp.name).resolve() / "ext-m4"
        ext.mkdir(mode=0o700)
        wt = Path(self.tmp.name) / "wt-m4"
        git(self.repo, "worktree", "add", "-q", str(wt), "-b", "branch-m4")
        with patch.dict(os.environ, CODING_FLOW_EVIDENCE_ROOT=str(ext)):
            run = self.init(scope=("src",), repo=wt)
            path, _ = FLOW.load_run(run, wt)
            path.write_text("{bad")
            shutil.rmtree(wt)
            git(self.repo, "worktree", "prune")
            err = self.init(scope=("src",), expect=2)["error"]
            self.assertIn("HOLD", err)
            self.assertIn(run, err)
            self.assertIn(str(path), err)

    def test_M5_begin_review_decision_fingerprint_mismatch(self):
        # Create a review decision on candidate 1 (fp1), then re-triage + build + freeze candidate 2 (fp2)
        # using normal CLI commands, and attempt to start review using the stale decision with fp2.
        run = self.init()
        self.triage(run, feature=True)
        d_b1 = self.decide(run, "build", "--scope", "src")
        self.start_worker(run, d_b1, "s-b1", scope=["src"])
        (self.repo / "src/app.py").write_text("print('v1')\n")
        self.observe(run, "release", result="PASS", session="s-b1", dispatch="d-s-b1", evidence="ev-b1")
        fp1 = self.run_flow("candidate", "--run", run)["fingerprint"]
        self.run_flow("checks", "--run", run)
        dec_r1 = self.decide(run, "review", "--fingerprint", fp1)
        # Re-triage advances epoch and allows a new build/candidate while dec_r1 remains pending for fp1
        self.triage(run, new_tests=True)
        self.observe(run, "confirm", approval="reconf-m5")
        d_b2 = self.decide(run, "build", "--scope", "src")
        self.start_worker(run, d_b2, "s-b2", scope=["src"])
        (self.repo / "src/app.py").write_text("print('v2')\n")
        self.observe(run, "release", result="PASS", session="s-b2", dispatch="d-s-b2", evidence="ev-b2")
        fp2 = self.run_flow("candidate", "--run", run)["fingerprint"]
        self.assertNotEqual(fp1, fp2)
        self.run_flow("checks", "--run", run)
        err = self.start_worker(run, dec_r1, "s-r1", fingerprint=fp2, expect=2)["error"]
        self.assertIn("review decision fingerprint mismatch", err)

    def test_K1_failed_continuation_preserves_parent_and_missing_child_is_unresolved(self):
        import shutil
        run1 = self.init()
        self.triage(run1, feature=True)
        d1 = self.decide(run1, "build", "--scope", "src")
        self.start_worker(run1, d1, "s-k1", scope=["src"])
        (self.repo / "src/app.py").write_text("print('k1')\n")
        self.observe(run1, "release", result="PASS", session="s-k1", dispatch="d-s-k1", evidence="ev-k1")

        # 1. Stale run-index.lock causes continuation to fail -> parent continued_by MUST remain None
        common = Path(FLOW._git_common_dir(self.repo))
        lock = common / "coding-flow" / "run-index.lock"
        lock.write_text(json.dumps({"pid": 1, "host": "other-host", "created_at": "2026-12-18T00:00:00+00:00"}))
        err_busy = self.init("--continues", run1, "--continue-approval", "ap1", expect=2)["error"]
        self.assertIn("HOLD", err_busy)
        self.assertIn(str(lock), err_busy)
        _, st1 = FLOW.load_run(run1, self.repo)
        self.assertIsNone(st1.get("continued_by"))

        # 2. After clearing lock, init WITHOUT --continues MUST still HOLD, and retry --continues MUST succeed
        lock.unlink()
        err_no_cont = self.init(expect=2)["error"]
        self.assertIn("HOLD", err_no_cont)
        self.assertIn(run1, err_no_cont)
        run2 = self.init("--continues", run1, "--continue-approval", "ap2")
        _, st1_after = FLOW.load_run(run1, self.repo)
        self.assertEqual(st1_after.get("continued_by"), run2)

        # 3. Parent whose continued_by points to a missing child Run file MUST be treated as unresolved
        repo2 = self._new_repo("repo-k1-missing-child")
        p_run = self.init(repo=repo2)
        self.triage(p_run, feature=True, repo=repo2)
        dp = self.decide(p_run, "build", "--scope", "src", repo=repo2)
        self.start_worker(p_run, dp, "s-p", scope=["src"], repo=repo2)
        (repo2 / "src/app.py").write_text("print('p')\n")
        self.observe(p_run, "release", result="PASS", session="s-p", dispatch="d-s-p", evidence="ev-p", repo=repo2)
        p_path, p_st = FLOW.load_run(p_run, repo2)
        p_st["continued_by"] = "cf-nonexistent-child"
        p_path.write_text(json.dumps(p_st))
        err_missing_child = self.init(repo=repo2, expect=2)["error"]
        self.assertIn("HOLD", err_missing_child)
        self.assertIn(p_run, err_missing_child)

    def test_K2_single_common_dir_index_across_evidence_roots_and_tmpdir(self):
        import shutil
        ext = Path(self.tmp.name).resolve() / "ext-k2"
        ext.mkdir(mode=0o700)
        tmp_a = Path(self.tmp.name).resolve() / "tmp-k2-a"
        tmp_b = Path(self.tmp.name).resolve() / "tmp-k2-b"
        tmp_a.mkdir(mode=0o700)
        tmp_b.mkdir(mode=0o700)
        old_tempdir = tempfile.tempdir
        try:
            tempfile.tempdir = str(tmp_a)
            with patch.dict(os.environ, CODING_FLOW_EVIDENCE_ROOT=str(ext)):
                run1 = self.init("--profile", "economy", "--agy-approval", "agy-ok", scope=("src/app.py",))
                self.small(run1)
                dec = self.decide(run1, "build", "--scope", "src/app.py")
                self.start_worker(run1, dec, "s-k2", scope=["src/app.py"], model_verified_evidence="mv-k2")
                (self.repo / "src/app.py").write_text("print('k2')\n")
                self.observe(run1, "release", result="PASS", session="s-k2", dispatch="d-s-k2", evidence="ev-k2")
            # Single index MUST be in Git common directory, NOT in tmp_a
            idx_path = Path(FLOW._git_common_dir(self.repo)) / "coding-flow" / "run-index.json"
            self.assertTrue(idx_path.is_file())
            self.assertFalse(list(tmp_a.rglob("*.json")))
            idx_data = json.loads(idx_path.read_text(encoding="utf-8"))
            self.assertIn(run1, idx_data["runs"])
            self.assertEqual(idx_data["runs"][run1]["storage"], "external")
            self.assertEqual(idx_data["runs"][run1]["status"], "active")
            # Switching TMPDIR and unsetting CODING_FLOW_EVIDENCE_ROOT MUST still HOLD
            tempfile.tempdir = str(tmp_b)
            err_diff_tmp = self.init(scope=("src",), expect=2)["error"]
            self.assertIn("HOLD", err_diff_tmp)
            self.assertIn(run1, err_diff_tmp)
        finally:
            tempfile.tempdir = old_tempdir

        # Unrelated repository MUST NOT be blocked
        other_repo = self._new_repo("repo-k2-other")
        run_other = self.init(scope=("src",), repo=other_repo)
        self.assertEqual(self.run_flow("next", "--run", run_other, repo=other_repo)["state"], "INIT")

        # Unwritable common directory MUST HOLD without creating Run under external root
        repo_ro = self._new_repo("repo-k2-ro")
        ext_ro = Path(self.tmp.name).resolve() / "ext-k2-ro"
        ext_ro.mkdir(mode=0o700)
        cf_dir = Path(FLOW._git_common_dir(repo_ro)) / "coding-flow"
        cf_dir.mkdir(mode=0o700)
        cf_dir.chmod(0o500)
        try:
            with patch.dict(os.environ, CODING_FLOW_EVIDENCE_ROOT=str(ext_ro)):
                err_ro = self.init(scope=("src",), repo=repo_ro, expect=2)["error"]
                self.assertIn("HOLD", err_ro)
                self.assertFalse(list(ext_ro.rglob("run.json")))
        finally:
            cf_dir.chmod(0o700)

    def test_K3_index_lock_unlock_repo_move_and_resolve(self):
        import shutil
        import socket

        # 1. Stale lock HOLD message includes lock path and unlock command; live PID rejected; dead PID unlocked
        repo_l = self._new_repo("repo-k3-lock")
        self.init(repo=repo_l)
        common_l = Path(FLOW._git_common_dir(repo_l))
        lock_l = common_l / "coding-flow" / "run-index.lock"
        # Live PID lock MUST NOT be unlockable
        lock_l.write_text(json.dumps({"pid": os.getpid(), "host": socket.gethostname(),
                                      "created_at": "2026-12-18T00:00:00+00:00"}))
        err_busy = self.init(repo=repo_l, expect=2)["error"]
        self.assertIn("HOLD", err_busy)
        self.assertIn(str(lock_l), err_busy)
        self.assertIn("index-unlock", err_busy)
        err_live = self.run_flow("index-unlock", "--approval", "u-ap1", repo=repo_l, expect=2)["error"]
        self.assertIn("HOLD", err_live)
        self.assertTrue(lock_l.exists())
        # Dead PID on same host MUST unlock with approval (and reject without approval)
        dead_proc = subprocess.Popen([FLOW.sys.executable, "-c", "pass"])
        dead_proc.wait()
        lock_l.write_text(json.dumps({"pid": dead_proc.pid, "host": socket.gethostname(),
                                      "created_at": "2026-12-18T00:00:00+00:00"}))
        res_u = self.run_flow("index-unlock", "--approval", "u-ap2", repo=repo_l)
        self.assertTrue(res_u["unlocked"])
        self.assertFalse(lock_l.exists())
        run_after_unlock = self.init(repo=repo_l)
        self.assertEqual(self.run_flow("next", "--run", run_after_unlock, repo=repo_l)["state"], "INIT")

        # 2. Moving repo with no unresolved Runs MUST allow normal init
        repo_m = self._new_repo("repo-k3-move")
        self.init(repo=repo_m)
        moved = Path(self.tmp.name) / "repo-k3-moved"
        repo_m.rename(moved)
        self._extra_repos.append(moved)
        run_moved = self.init(repo=moved)
        self.assertEqual(self.run_flow("next", "--run", run_moved, repo=moved)["state"], "INIT")

        # 3. Deleted evidence HOLDs; index-resolve requires approval & matching origin_tree
        repo_r = self._new_repo("repo-k3-resolve")
        run_r = self.init(repo=repo_r)
        r_path, _ = FLOW.load_run(run_r, repo_r)
        shutil.rmtree(r_path.parent)
        err_del = self.init(repo=repo_r, expect=2)["error"]
        self.assertIn("HOLD", err_del)
        self.assertIn("index-resolve", err_del)
        # Missing approval -> CLI error (argparse exit 2)
        self.run_flow("index-resolve", "--run", run_r, repo=repo_r, expect=2)
        # Dirty workspace differing from origin_tree -> index-resolve MUST reject
        (repo_r / "src/app.py").write_text("print('dirty-unverified')\n")
        err_dirty = self.run_flow("index-resolve", "--run", run_r, "--resolve-approval", "res-ap1",
                                  repo=repo_r, expect=2)["error"]
        self.assertIn("HOLD", err_dirty)
        # Restore origin_tree -> index-resolve succeeds, preserves entry as status=resolved, allows init
        (repo_r / "src/app.py").write_text("print('a')\n")
        res_ok = self.run_flow("index-resolve", "--run", run_r, "--resolve-approval", "res-ap2",
                               "--reason", "evidence_deleted_clean", repo=repo_r)
        self.assertTrue(res_ok["resolved"])
        idx_r = json.loads((Path(FLOW._git_common_dir(repo_r)) / "coding-flow" / "run-index.json").read_text())
        self.assertEqual(idx_r["runs"][run_r]["status"], "resolved")
        self.assertEqual(idx_r["runs"][run_r]["resolution"]["approval"], "res-ap2")
        run_r2 = self.init(repo=repo_r)
        self.assertEqual(self.run_flow("next", "--run", run_r2, repo=repo_r)["state"], "INIT")

        # 4. Missing workspace allows approval-only index-resolve with warning "보존 변경을 확인할 수 없음"
        repo_w = self._new_repo("repo-k3-missing-wt")
        wt_w = Path(self.tmp.name) / "wt-k3-gone"
        git(repo_w, "worktree", "add", "-q", str(wt_w), "-b", "branch-k3-gone")
        ext_w = Path(self.tmp.name).resolve() / "ext-k3-w"
        ext_w.mkdir(mode=0o700)
        with patch.dict(os.environ, CODING_FLOW_EVIDENCE_ROOT=str(ext_w)):
            run_w = self.init(repo=wt_w)
            w_path, _ = FLOW.load_run(run_w, wt_w)
            w_path.write_text("{bad")
            shutil.rmtree(wt_w)
            git(repo_w, "worktree", "prune")
            self.init(repo=repo_w, expect=2)
            res_w = self.run_flow("index-resolve", "--run", run_w, "--resolve-approval", "res-ap-wt", repo=repo_w)
            self.assertTrue(res_w["resolved"])
            self.assertIn("보존 변경을 확인할 수 없음", res_w.get("warning", ""))
            run_w2 = self.init(repo=repo_w)
            self.assertEqual(self.run_flow("next", "--run", run_w2, repo=repo_w)["state"], "INIT")

    def test_K4_creating_index_entry_without_run_file_holds_and_resolves(self):
        repo_c = self._new_repo("repo-k4-creating")
        run_ok = self.init(repo=repo_c)
        idx_path = Path(FLOW._git_common_dir(repo_c)) / "coding-flow" / "run-index.json"
        idx_data = json.loads(idx_path.read_text(encoding="utf-8"))
        # Simulate crash right after writing 'creating' index entry before run.json was created
        ghost_id = "cf-20261218-000000-ghost1"
        idx_data["runs"][ghost_id] = {
            "run": ghost_id,
            "storage": "git",
            "evidence_dir": f"runs/{ghost_id}",
            "repo": str(repo_c.resolve()),
            "origin_tree": idx_data["runs"][run_ok].get("origin_tree"),
            "status": "creating",
        }
        idx_path.write_text(json.dumps(idx_data, indent=2))
        # Must HOLD naming ghost_id
        err_c = self.init(repo=repo_c, expect=2)["error"]
        self.assertIn("HOLD", err_c)
        self.assertIn(ghost_id, err_c)
        # Resolve with approval -> subsequent init succeeds
        res = self.run_flow("index-resolve", "--run", ghost_id, "--resolve-approval", "k4-ap1", repo=repo_c)
        self.assertTrue(res["resolved"])
        run_next = self.init(repo=repo_c)
        self.assertEqual(self.run_flow("next", "--run", run_next, repo=repo_c)["state"], "INIT")

    def test_Z1_same_workspace_unresolved_blocks_candidate_accept_and_wrong_continues(self):
        # 1. Pre-existing no-write Run B in same worktree MUST NOT absorb Run A's unreviewed AGY write
        run_b = self.init(scope=("src/app.py",))
        run_a = self.init("--profile", "economy", "--agy-approval", "agy-ok", scope=("src/app.py",))
        self.small(run_a)
        dec_a = self.decide(run_a, "build", "--scope", "src/app.py")
        self.start_worker(run_a, dec_a, "s-h", scope=["src/app.py"], model_verified_evidence="mv-h")
        (self.repo / "src/app.py").write_text("print('AGY-UNREVIEWED')\n")
        self.observe(run_a, "release", result="PASS", session="s-h", dispatch="d-s-h", evidence="ev-h")

        # 2. Continuing the wrong Run B MUST HOLD naming Run A
        err_wrong_cont = self.init("--continues", run_b, "--continue-approval", "ap-b",
                                   scope=("src/app.py",), expect=2)["error"]
        self.assertIn("HOLD", err_wrong_cont)
        self.assertIn(run_a, err_wrong_cont)

        # 3. Trying to freeze candidate / accept in Run B MUST HOLD naming Run A
        self.small(run_b)
        dec_b = self.decide(run_b, "build", "--scope", "src/app.py")
        self.start_worker(run_b, dec_b, "s-sol", scope=["src/app.py"])
        (self.repo / "src/app.py").write_text("print('AGY-UNREVIEWED')\nprint('sol')\n")
        self.observe(run_b, "release", result="PASS", session="s-sol", dispatch="d-s-sol", evidence="ev-s")
        err_cand = self.run_flow("candidate", "--run", run_b, expect=2)["error"]
        self.assertIn("HOLD", err_cand)
        self.assertIn(run_a, err_cand)
        self.assertFalse(self.run_flow("accept", "--run", run_b)["accepted"])

        # Also test direct accept gate: Run C freezes & passes checks before Run D gets an unsettled build intent
        repo2 = self._new_repo("repo-z1-accept")
        run_d = self.init(scope=("src/app.py",), repo=repo2)
        run_c = self.init(scope=("src/app.py",), repo=repo2)
        self.triage(run_c, known_fix=True, deterministic_check=True, files=1, write_scopes=1, repo=repo2)
        dec_c = self.decide(run_c, "build", "--scope", "src/app.py", repo=repo2)
        self.start_worker(run_c, dec_c, "s-c", scope=["src/app.py"], repo=repo2)
        (repo2 / "src/app.py").write_text("print('c')\n")
        self.observe(run_c, "release", result="PASS", session="s-c", dispatch="d-s-c", evidence="ev-c", repo=repo2)
        self.run_flow("candidate", "--run", run_c, repo=repo2)
        self.run_flow("checks", "--run", run_c, repo=repo2)
        # Now give pre-existing Run D an unsettled pending build intent in the same workspace
        self.triage(run_d, known_fix=True, deterministic_check=True, files=1, write_scopes=1, repo=repo2)
        dec_d = self.decide(run_d, "build", "--scope", "src/app.py", repo=repo2)
        acc_c = self.run_flow("accept", "--run", run_c, repo=repo2)
        self.assertFalse(acc_c["accepted"])
        self.assertTrue(any(run_d in m for m in acc_c["missing"]))
        # Settling Run D's pending intent lets Run C accept cleanly
        self.observe(run_d, "settle_intent", decision_id=dec_d["decision_id"],
                     launch_state="not_launched", reconciled_result="not_sent_before_request",
                     worker_present=False, evidence="ev-d-settle", repo=repo2)
        self.assertTrue(self.run_flow("accept", "--run", run_c, repo=repo2)["accepted"])

        # 4. Continuing the RIGHT Run (the one named in HOLD) MUST still succeed
        repo3 = self._new_repo("repo-z1-right-cont")
        run_orig = self.init("--profile", "economy", "--agy-approval", "agy-ok", scope=("src/app.py",), repo=repo3)
        self.triage(run_orig, known_fix=True, deterministic_check=True, files=1, write_scopes=1, repo=repo3)
        dec_o = self.decide(run_orig, "build", "--scope", "src/app.py", repo=repo3)
        self.start_worker(run_orig, dec_o, "s-o", scope=["src/app.py"], model_verified_evidence="mv-o", repo=repo3)
        (repo3 / "src/app.py").write_text("print('o')\n")
        self.observe(run_orig, "release", result="PASS", session="s-o", dispatch="d-s-o", evidence="ev-o", repo=repo3)
        run_cont = self.init("--continues", run_orig, "--continue-approval", "ap-right",
                             scope=("src/app.py",), repo=repo3)
        self.assertEqual(FLOW.load_run(run_cont, repo3)[1]["parent_run"], run_orig)

        # 5. Unresolved Run in a DIFFERENT worktree MUST NOT block candidate/accept here, but still blocks init
        repo4 = self._new_repo("repo-z1-other-wt")
        wt4 = Path(self.tmp.name) / "wt-z1-other"
        git(repo4, "worktree", "add", "-q", str(wt4), "-b", "branch-z1-other")
        run_main = self.init(scope=("src/app.py",), repo=repo4)
        run_wt = self.init(scope=("src/app.py",), repo=wt4)
        # Make run_wt unresolved (write + release)
        self.triage(run_wt, feature=True, repo=wt4)
        dec_wt = self.decide(run_wt, "build", "--scope", "src/app.py", repo=wt4)
        self.start_worker(run_wt, dec_wt, "s-wt", scope=["src/app.py"], repo=wt4)
        (wt4 / "src/app.py").write_text("print('wt')\n")
        self.observe(run_wt, "release", result="PASS", session="s-wt", dispatch="d-s-wt", evidence="ev-wt", repo=wt4)
        # New init in repo4 is STILL blocked by run_wt
        err_init_other = self.init(scope=("src/app.py",), repo=repo4, expect=2)["error"]
        self.assertIn("HOLD", err_init_other)
        self.assertIn(run_wt, err_init_other)
        # Existing run_main in repo4 CAN still freeze candidate and accept
        self.triage(run_main, known_fix=True, deterministic_check=True, files=1, write_scopes=1, repo=repo4)
        dec_m = self.decide(run_main, "build", "--scope", "src/app.py", repo=repo4)
        self.start_worker(run_main, dec_m, "s-m", scope=["src/app.py"], repo=repo4)
        (repo4 / "src/app.py").write_text("print('main')\n")
        self.observe(run_main, "release", result="PASS", session="s-m", dispatch="d-s-m", evidence="ev-m", repo=repo4)
        self.run_flow("candidate", "--run", run_main, repo=repo4)
        self.run_flow("checks", "--run", run_main, repo=repo4)
        self.assertTrue(self.run_flow("accept", "--run", run_main, repo=repo4)["accepted"])

    def test_Z2_init_interrupt_rolls_back_creating_index_and_parent(self):
        run1 = self.init()
        self.triage(run1, feature=True)
        d1 = self.decide(run1, "build", "--scope", "src")
        self.start_worker(run1, d1, "s-z2", scope=["src"])
        (self.repo / "src/app.py").write_text("print('z2')\n")
        self.observe(run1, "release", result="PASS", session="s-z2", dispatch="d-s-z2", evidence="ev-z2")

        # Interrupt during continuation with KeyboardInterrupt -> must roll back creating entry and leave parent intact
        with self.assertRaises(KeyboardInterrupt):
            with patch.object(FLOW, "_copy_objects", side_effect=KeyboardInterrupt):
                self.init("--continues", run1, "--continue-approval", "ap-ki")
        idx_path = Path(FLOW._git_common_dir(self.repo)) / "coding-flow" / "run-index.json"
        idx_data = json.loads(idx_path.read_text(encoding="utf-8"))
        self.assertEqual([k for k, v in idx_data["runs"].items() if v["status"] == "creating"], [])
        self.assertEqual(list(idx_data["runs"].keys()), [run1])
        self.assertIsNone(FLOW.load_run(run1, self.repo)[1].get("continued_by"))

        # SystemExit during continuation -> must also roll back cleanly
        with self.assertRaises(SystemExit):
            with patch.object(FLOW, "_copy_objects", side_effect=SystemExit(130)):
                self.init("--continues", run1, "--continue-approval", "ap-se")
        idx_data2 = json.loads(idx_path.read_text(encoding="utf-8"))
        self.assertEqual([k for k, v in idx_data2["runs"].items() if v["status"] == "creating"], [])
        self.assertIsNone(FLOW.load_run(run1, self.repo)[1].get("continued_by"))

        # Retry continuation succeeds, and after discarding/accepting, normal init works (no orphan creating HOLD)
        run2 = self.init("--continues", run1, "--continue-approval", "ap-ok")
        self.assertEqual(FLOW.load_run(run1, self.repo)[1].get("continued_by"), run2)
        (self.repo / "src/app.py").write_text("print('a')\n")
        self.observe(run2, "discard", approval="disc-z2")
        run3 = self.init()
        self.assertEqual(self.run_flow("next", "--run", run3)["state"], "INIT")


if __name__ == "__main__":
    unittest.main()
