"""Contract tests for Policy 4 Browser QA. No provider or Orca calls."""
from copy import deepcopy
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

SKILLS = Path(__file__).resolve().parents[1] / "skills"
BASE = SKILLS / "coding-flow"
WORK = SKILLS / "coding-flow-for-work"
SCRIPT = BASE / "scripts" / "browser_qa.py"
SPEC = spec_from_file_location("browser_qa", SCRIPT)
QA = module_from_spec(SPEC)
SPEC.loader.exec_module(QA)


class BrowserRoutingTests(unittest.TestCase):
    def setUp(self):
        self.scope = {"run_id": "run", "task_id": "task", "host": "local", "account": "sonnet-approved"}
        self.request = dict(browser_behavior_changes=True, scope=self.scope,
                            primary_authorized=True, fallback_authorized=True, policy_blocked=False,
                            native_history_verified=True, start_unresolved=False, latest=None,
                            retry_available=True)

    def denial(self, dispatch=None, **changes):
        return {**self.scope, "dispatch_id": dispatch, "model": QA.PRIMARY,
                "code": "usage_limit_reached", "source": "scoped-receipt", "observed_at": 900,
                **changes}

    def select(self, **changes):
        return QA.route({**self.request, **changes}, now=1000)

    def test_no_browser_impact_records_reason_without_start(self):
        self.assertEqual(self.select(browser_behavior_changes=False, no_impact_reason="backend only"),
                         {"action": "not_applicable", "reason": "backend only"})
        self.assertEqual(self.select(browser_behavior_changes=False)["action"], "hold")

    def test_default_sonnet_and_explicit_effort(self):
        plan = self.select()
        self.assertEqual((plan["agent"], plan["model"], plan["effort"], plan["speed"]),
                         ("claude", QA.PRIMARY, "high", "standard"))
        self.assertEqual(self.select(effort="medium")["effort"], "medium")
        self.assertEqual(self.select(effort="xhigh")["effort"], "xhigh")
        self.assertEqual(self.select(effort="max")["action"], "hold")

    def test_fast_is_model_specific_and_requires_explicit_task_opt_in(self):
        fast = {"requested_in_task": True, "model": QA.PRIMARY,
                "supported": True, "subscription_included": True}
        self.assertEqual(self.select(fast=fast)["speed"], "fast")
        for changes in ({"requested_in_task": False}, {"requested_in_task": "yes"},
                        {"supported": False}, {"subscription_included": False}):
            self.assertEqual(self.select(fast={**fast, **changes})["speed"], "standard")
        self.assertEqual(self.select(fast=fast, denial=self.denial())["speed"], "standard")
        self.assertEqual(self.select(fast={**fast, "model": QA.FALLBACK},
                                     denial=self.denial())["speed"], "fast")

    def test_preflight_fallback_is_first_dispatch_without_retry(self):
        plan = self.select(denial=self.denial(), effort="medium")
        self.assertEqual((plan["action"], plan["agent"], plan["model"], plan["effort"]),
                         ("fallback", "codex", QA.FALLBACK, "high"))
        self.assertIsNone(plan["predecessor"])
        self.assertFalse(plan["reserve_retry"])

    def test_limits_are_scoped_and_not_inferred_from_errors(self):
        for changes in ({"host": "other"}, {"account": "other"}, {"run_id": "other"},
                        {"task_id": "other"}, {"model": QA.FALLBACK}, {"source": ""},
                        {"dispatch_id": "wrong"}, {"observed_at": 700}, {"observed_at": 1001},
                        {"observed_at": True}, {"resets_at": 1000},
                        {"code": "timeout"}, {"code": "rate_limit_error"},
                        {"code": "permission_denied"}, {"code": "safety_refusal"},
                        {"code": "browser_unavailable"}):
            with self.subTest(changes=changes):
                self.assertEqual(self.select(denial=self.denial(**changes))["action"], "primary")
        for code in QA.DENIALS:
            self.assertEqual(self.select(denial=self.denial(code=code))["action"], "fallback")

    def test_post_dispatch_reuses_same_task_with_native_state_specific_link(self):
        for status in ("ready", "failed", "blocked"):
            with self.subTest(status=status):
                latest = dict(dispatch_id="old", role="primary", task_status=status,
                              settled=True, exited=True)
                plan = self.select(latest=latest, denial=self.denial("old"))
                self.assertEqual(plan["action"], "fallback")
                self.assertEqual(plan["predecessor"], "old")
                self.assertEqual(plan["retry_of"], None if status == "ready" else "old")
                self.assertTrue(plan["reserve_retry"])

    def test_unknown_start_exit_or_spent_slot_holds(self):
        old = dict(dispatch_id="old", role="primary", task_status="ready", settled=True, exited=True)
        request = dict(latest=old, denial=self.denial("old"))
        for changes in ({"start_unresolved": True}, {"native_history_verified": False},
                        {"latest": {**old, "exited": False}}, {"latest": {**old, "settled": False}},
                        {"latest": {**old, "task_status": "live"}},
                        {"latest": {**old, "role": "fallback"}}, {"retry_available": False},
                        {"denial": self.denial()}, {"fallback_authorized": False},
                        {"policy_blocked": True}, {"primary_authorized": False}):
            with self.subTest(changes=changes):
                self.assertEqual(self.select(**{**request, **changes})["action"], "hold")
        self.assertEqual(self.select(denial=self.denial(), fallback_authorized=False)["action"], "hold")


class BrowserEvidenceTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()
        for name in ("browser.log", "observed.yml", "mobile.png"):
            (self.root / name).write_text("synthetic evidence")
        binding = dict(run_id="run", task_id="task", dispatch_id="dispatch",
                       candidate_fingerprint="candidate", tested_url="http://127.0.0.1:9000/",
                       browser_session_id="fresh-browser", provider="claude", model=QA.PRIMARY,
                       effort="high", speed="standard")
        self.job = {
            "expected": dict(binding, prior_provider_session_ids=["implementer"],
                             prior_browser_session_ids=["earlier-browser"],
                             required_checks=["cap", "mobile"], visual_checks=["mobile"]),
            "observed": dict(binding, provider_session_id="fresh-model", browser_tool="playwright-cli",
                             browser_tool_version="0.1.22", browser_log="browser.log",
                             browser_log_sha256=sha256(b"synthetic evidence").hexdigest()),
            "report": dict(binding, verdict="PASS", checks=[
                dict(id="cap", expected="stops at 3", observed="stopped at 3",
                     verdict="PASS", evidence=["observed.yml"]),
                dict(id="mobile", expected="both controls visible", observed="controls visible",
                     verdict="PASS", evidence=["mobile.png"]),
            ]),
        }

    def test_verified_pass_and_observed_failure(self):
        self.assertEqual(QA.verify(self.job, self.root)["verdict"], "PASS")
        self.job["report"]["verdict"] = "FAIL"
        self.job["report"]["checks"][0].update(verdict="FAIL", observed="reached 4")
        self.assertEqual(QA.verify(self.job, self.root)["verdict"], "FAIL")

    def test_wrong_candidate_url_model_effort_speed_or_reused_session(self):
        for changes in ({"candidate_fingerprint": "other"}, {"tested_url": "http://localhost/other"},
                        {"model": QA.FALLBACK}, {"effort": ""}, {"speed": "fast"},
                        {"provider_session_id": "implementer"},
                        {"browser_session_id": "earlier-browser"}, {"dispatch_id": "other"}):
            with self.subTest(changes=changes):
                job = deepcopy(self.job)
                job["observed"].update(changes)
                self.assertEqual(QA.verify(job, self.root)["verdict"], "UNVERIFIED")

    def test_matching_reports_cannot_invent_a_third_model(self):
        for part in ("expected", "observed", "report"):
            self.job[part]["model"] = "gpt-6.2-sol"
        self.assertEqual(QA.verify(self.job, self.root)["reason"], "unsupported_qa_assignment")

    def test_inspected_log_cannot_be_replaced(self):
        (self.root / "browser.log").write_text("different evidence")
        self.assertEqual(QA.verify(self.job, self.root)["reason"], "mismatched_browser_log")

    def test_missing_invalid_or_non_visual_evidence_never_passes(self):
        for evidence in ([], ["absent.png"], ["../outside"], ["/etc/passwd"], ["observed.yml"]):
            with self.subTest(evidence=evidence):
                job = deepcopy(self.job)
                job["report"]["checks"][1]["evidence"] = evidence
                self.assertEqual(QA.verify(job, self.root)["verdict"], "UNVERIFIED")
        self.job["observed"].pop("browser_log")
        self.assertEqual(QA.verify(self.job, self.root)["verdict"], "UNVERIFIED")

    def test_new_candidate_must_use_fresh_matching_evidence(self):
        self.job["expected"]["candidate_fingerprint"] = "fixed-candidate"
        self.job["expected"]["prior_provider_session_ids"].append("fresh-model")
        self.assertEqual(QA.verify(self.job, self.root)["verdict"], "UNVERIFIED")
        for part in ("observed", "report"):
            self.job[part]["candidate_fingerprint"] = "fixed-candidate"
            self.job[part]["browser_session_id"] = "new-browser"
        self.job["expected"]["browser_session_id"] = "new-browser"
        self.assertEqual(QA.verify(self.job, self.root)["verdict"], "UNVERIFIED")
        self.job["observed"]["provider_session_id"] = "new-model"
        self.assertEqual(QA.verify(self.job, self.root)["verdict"], "PASS")

    def test_blocked_or_duplicate_check_cannot_pass(self):
        self.job["report"]["checks"][0]["verdict"] = "BLOCKED"
        self.assertEqual(QA.verify(self.job, self.root)["verdict"], "UNVERIFIED")
        self.job["report"]["verdict"] = "BLOCKED"
        self.assertEqual(QA.verify(self.job, self.root)["verdict"], "BLOCKED")
        self.job["report"]["verdict"] = "PASS"
        self.job["report"]["checks"][0]["verdict"] = "PASS"
        self.job["report"]["checks"][0]["id"] = "mobile"
        self.assertEqual(QA.verify(self.job, self.root)["verdict"], "UNVERIFIED")

    def test_cli_rejects_invalid_input(self):
        result = subprocess.check_output([sys.executable, str(SCRIPT), "route", str(self.root / "missing")])
        self.assertEqual(json.loads(result)["action"], "hold")


class PolicyCompatibilityTests(unittest.TestCase):
    def test_active_and_legacy_paths_with_work_web_stages(self):
        self.assertIn("version: 4", (BASE / "workflow.yaml").read_text())
        self.assertNotIn("agy", (BASE / "workflow.yaml").read_text())
        self.assertIn("executor: playwright-cli", (BASE / "workflow.yaml").read_text())
        for version in (1, 2, 3):
            archive = BASE / f"references/v{version}"
            self.assertTrue((archive / "entry.md").is_file())
            self.assertIn(f"version: {version}", (archive / "workflow.yaml").read_text())
        self.assertIn("executor: agy", (BASE / "references/v3/workflow.yaml").read_text())
        work = (WORK / "SKILL.md").read_text()
        for stage in ("Gemini Web", "Neon", "policy 4", "Playwright", "references/v2/entry.md"):
            self.assertIn(stage, work)
        archive = (WORK / "references/v2/entry.md").read_text()
        self.assertIn("agy Hydrogen", archive)
        self.assertIn("coding-flow/references/v3/workflow.yaml", archive)


if __name__ == "__main__":
    unittest.main()
