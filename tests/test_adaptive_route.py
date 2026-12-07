"""Exercise the same CLI, pins, and input format used by the two skill entries."""
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "skills/coding-flow"
CLI = [sys.executable, "-B", str(BASE / "scripts/adaptive_route.py")]


def cli(*args, command=CLI):
    return subprocess.run([*command, *map(str, args)], capture_output=True, check=False, text=True)


def capability(model, effort="high", agent="codex"):
    return {"model": model, "effort": effort, "agent": agent, "host": "fixture-mac",
            "account": "fixture-plan" if agent == "codex" else "fixture-claude",
            "destination_approved": True, "subscription_included": True}


class AdaptiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pins = json.loads(cli("--pins").stdout)

    def setUp(self):
        self.request = json.loads((BASE / "examples/shadow-input.json").read_text())
        self.request["pins"] = self.pins
        self.task = self.request["task"]
        self.request["accounts"]["claude"] = "fixture-claude"

    def compare(self, exit_code=0):
        with tempfile.NamedTemporaryFile(mode="w+") as f:
            json.dump(self.request, f)
            f.flush()
            p = cli("--input", f.name)
        self.assertEqual(p.returncode, exit_code, p.stdout + p.stderr)
        return json.loads(p.stdout)

    def quota(self, provider="codex", usage=90, model="gpt-6.2-sol"):
        window = {"rateLimitsByLimitId": {"shared": {"primary": {"usedPercent": usage}}}}
        if provider == "claude":
            window = {"rate_limits": {"five_hour": {"used_percentage": usage}}}
        self.request["quota"] = {"provider": provider, "model": model, "host": "fixture-mac",
                                 "observed_at": 990, "account": self.request["accounts"][provider],
                                 "payload": window, "applicable_buckets": ["shared"]}

    def pin_mode(self, mode):
        self.request["mode"] = mode
        for key in ("run", "current"):
            self.request[key]["mode"] = mode

    def test_shadow_risk_effort_and_determinism(self):
        self.request["capabilities"].append(capability("gpt-6.2-sol"))
        for risk, effort in (("R1", "medium"), ("R2", "high"), ("R3", "xhigh")):
            self.task["risk"] = risk
            out = self.compare()
            self.assertEqual(out["effective_route"]["effort"], "xhigh")
            self.assertEqual(out["recommendation"]["effort"], effort)
            self.assertFalse(out["mutates_state"])
            self.assertEqual(out, self.compare())
        self.task["risk"] = "unknown"
        self.assertEqual(self.compare()["recommendation"]["action"], "hold")

    def test_binding_pins_and_mode_validation(self):
        for edits, reason in (({"mode": "balanced"}, "checkpoint_policy_binding"),
                              ({"pins": {}}, "checkpoint_policy_binding"),
                              ({"policy_blocked": True}, "policy_blocked_or_unknown")):
            with self.subTest(edits=edits):
                saved = self.request.copy()
                self.request.update(edits)
                out = self.compare()
                self.assertEqual(out["reason_codes"], [reason])
                self.assertEqual(out["effective_route"]["action"], "hold")
                self.request = saved
        for key in ("owner", "workspace", "id", "model", "effort"):
            value = self.request["current"][key]
            self.request["current"][key] = "changed"
            self.assertEqual(self.compare()["reason_codes"], ["coordinator_binding_unverified"])
            self.request["current"][key] = value
        self.pin_mode("balanced")
        self.assertEqual(self.compare()["mode"], "balanced")
        self.request["mode"] = "shadow"
        self.assertEqual(self.compare()["reason_codes"], ["checkpoint_policy_binding"])
        self.pin_mode("shadow")
        self.request["current"]["mode"] = "balanced"
        self.assertEqual(self.compare()["reason_codes"], ["checkpoint_policy_binding"])

    def test_ambiguous_start_writer_and_prior_dispatch_defer_to_native(self):
        for key in ("verified", "start_unresolved", "active_writer"):
            old = self.request["history"].pop(key)
            self.assertEqual(self.compare()["reason_codes"], ["reconcile_native_history"])
            self.request["history"][key] = old
        self.request["history"]["start_unresolved"] = True
        self.assertEqual(self.compare()["effective_route"]["action"], "hold")
        self.request["history"].update(start_unresolved=False, latest_dispatch="old", retry_available=False)
        self.assertEqual(self.compare()["effective_route"]["action"], "native_recovery")

    def test_high_risk_and_access_constraints(self):
        self.task.update(risk="R4", change_class="difficult")
        self.assertEqual(self.compare()["effective_route"]["action"], "hold")
        astra = capability("gpt-6.2-astra", "xhigh")
        self.request["capabilities"].append(astra)
        self.assertEqual(self.compare()["effective_route"]["model"], "gpt-6.2-astra")
        self.task.pop("risk")
        unknown = self.compare()
        self.assertEqual(unknown["effective_route"]["model"], "gpt-6.2-astra")
        self.assertEqual(unknown["recommendation"]["action"], "hold")
        self.task["risk"] = "R4"
        self.task["change_class"] = "normal"
        self.assertEqual(self.compare()["reason_codes"], ["risk_class_conflict"])
        self.task["risk"] = "R1"
        self.request["capabilities"][1]["subscription_included"] = False
        self.assertEqual(self.compare()["recommendation"]["effort"], "xhigh")
        self.request["capabilities"][0]["account"] = "wrong"
        self.assertEqual(self.compare()["effective_route"]["action"], "hold")

    def test_native_denial_holds_only_its_bound_task(self):
        denial = {"run_id": "run-a", "task_id": "task-a", "host": "fixture-mac",
                  "account": "fixture-plan", "model": "gpt-6.2-sol", "dispatch_id": None,
                  "observed_at": 990, "code": "model_unavailable", "source": "fixture"}
        self.request["denial"] = denial
        self.assertEqual(self.compare()["reason_codes"][-1], "scoped_native_denial")
        self.request["denial"] = {**denial, "resets_at": 1001}
        self.assertEqual(self.compare()["valid_until"], 1001)
        for key in ("task_id", "dispatch_id", "account", "model", "code"):
            self.request["denial"] = {**denial, key: "other"}
            self.assertEqual(self.compare()["effective_route"]["action"], "native")
        self.request["denial"] = {**denial, "resets_at": 1000}
        self.assertEqual(self.compare()["effective_route"]["action"], "native")

    def test_resource_comparison_expires_with_fractional_observation(self):
        self.task.update(role="documentation", risk="R1", draft_role="log_summary",
                         draft_optional=True, local_data_approved=True, human_review_planned=True)
        self.quota()
        self.request["resource"] = {
            "host": "fixture-mac", "observed_at": 990.01, "memory_pressure": "normal",
            "thermal_state": "nominal", "swap_window_s": 60, "swap_increase_bytes": 0,
            "gpu_window_s": 10, "gpu_pct": 0, "available_gib": 18, "user_busy": False,
            "active_loads": []}
        result = self.compare()
        self.assertIn("resource_ok", result["reason_codes"])
        self.assertAlmostEqual(result["valid_until"], 1000.01)

    def test_required_writer_and_optional_draft_have_distinct_dispositions(self):
        self.task.update(role="documentation", draft_role="log_summary", draft_optional=True,
                         local_data_approved=True, human_review_planned=True)
        self.quota(usage=100)
        result = self.compare()
        self.assertEqual(result["effective_route"]["action"], "native")
        self.assertEqual(result["recommendation"]["effort"], "medium")
        self.assertEqual(result["draft_recommendation"]["action"], "hold")
        self.assertEqual(result["valid_until"], 1110)
        self.task["draft_optional"] = False
        self.assertNotIn("draft_recommendation", self.compare())
        self.task["draft_optional"] = True
        self.request["quota"]["account"] = "unbound"
        result = self.compare()
        self.assertEqual(result["quota"]["state"], "unknown")
        self.assertEqual(result["draft_recommendation"]["action"], "native_writer")

    def test_log_summary_requires_human_review_and_stays_disabled_in_shadow(self):
        self.task.update(role="documentation", draft_role="log_summary", draft_optional=True,
                         local_data_approved=True)
        self.quota()
        unreviewed = self.compare()
        self.assertIn("human_review_unconfirmed", unreviewed["reason_codes"])
        self.assertNotIn("resource_unknown", unreviewed["reason_codes"])
        self.task["human_review_planned"] = True
        self.request["quality_verified"] = True
        result = self.compare()
        self.assertIn("local_quality_unverified", result["reason_codes"])
        self.assertIn("local_execution_disabled", result["reason_codes"])
        self.assertEqual(result["draft_recommendation"]["action"], "native_writer")
        self.task["local_data_approved"] = False
        self.assertIn("local_destination_excluded", self.compare()["reason_codes"])

    def test_rejected_variant_checkpoints_without_changing_personal_input_support(self):
        for key in ("run", "current"):
            self.request[key]["variant"] = "personal"
        self.assertEqual(self.compare()["effective_route"]["effort"], "xhigh")
        for key in ("run", "current"):
            self.request[key]["variant"] = "work"
        result = self.compare()
        self.assertEqual(result["effective_route"]["action"], "hold")
        self.assertEqual(result["reason_codes"], ["checkpoint_policy_binding"])

    def test_document_and_test_drafts_do_not_enter_local_routing(self):
        self.request["capabilities"].append(capability("gpt-6.2-sol"))
        for role, draft, effort in (("documentation", "documentation_draft", "medium"),
                                    ("test_code", "unit_test_draft", "high")):
            with self.subTest(role=role):
                self.task.update(role=role, draft_role=draft, draft_optional=True,
                                 local_data_approved=True, human_review_planned=True)
                self.quota()
                result = self.compare()
                self.assertEqual(result["effective_route"]["effort"], effort)
                self.assertEqual(result["reason_codes"], ["fixed_role"])
                self.assertNotIn("draft_recommendation", result)

    def test_role_matrix_for_build_tests_and_documentation(self):
        sonnet, haiku, luna, terra = (
            "claude-sonnet-5-5", "claude-haiku-5-5", "gpt-6-luna", "gpt-6.1-terra")
        sol, astra = "gpt-6.2-sol", "gpt-6.2-astra"
        self.request["capabilities"] += [
            capability(sol), capability(astra, "xhigh"), capability(astra),
            capability(sonnet, agent="claude"), capability(haiku, "medium", "claude"),
            capability(luna, "medium"), capability(terra, "medium"),
        ]
        cases = [
            ("implementation", "simple_bug", False, "R1", "normal", sol, "xhigh", sol, "medium"),
            ("implementation", "crud_api", True, "R2", "normal", sol, "xhigh", sol, "medium"),
            ("implementation", "crud_api", False, "R2", "normal", sol, "xhigh", sol, "high"),
            ("implementation", "frontend", False, "R2", "normal", sol, "xhigh", sol, "high"),
            ("implementation", "helm_kubernetes_config", True, "R2", "normal", sol, "xhigh", sol, "medium"),
            ("implementation", "simple_bug", True, "R3", "normal", sol, "xhigh", sol, "xhigh"),
            ("implementation", "auth_billing_permissions", True, "R4", "difficult", astra, "xhigh", astra, "xhigh"),
            ("ui_ux", "screen_design", False, "R2", "normal", astra, "high", sonnet, "high"),
            ("ui_ux", "system_ui_contract", False, "R2", "normal", astra, "high", astra, "high"),
            ("test_code", "unit_test", False, "R1", "normal", sol, "high", sol, "medium"),
            ("test_code", "test_case_draft", False, "R1", "normal", sol, "high", haiku, "medium"),
            ("test_code", "mock_fixture", False, "R1", "normal", sol, "high", luna, "medium"),
            ("test_code", "e2e_test_code", False, "R2", "normal", sol, "high", sonnet, "high"),
            ("documentation", "readme", False, "R1", "normal", sol, "medium", haiku, "medium"),
            ("documentation", "korean_document", False, "R1", "normal", sol, "medium", haiku, "medium"),
            ("documentation", "api_specification", False, "R1", "normal", sol, "medium", terra, "medium"),
        ]
        for role, kind, bounded, risk, change, old_model, old_effort, model, effort in cases:
            with self.subTest(role=role, kind=kind, risk=risk, bounded=bounded):
                self.task.update(role=role, task_type=kind, risk=risk, change_class=change,
                                 bounded_check=bounded, effort="high")
                out = self.compare()
                self.assertEqual(out["effective_route"]["model"], old_model)
                self.assertEqual(out["effective_route"]["effort"], old_effort)
                self.assertEqual(out["recommendation"]["model"], model)
                self.assertEqual(out["recommendation"]["effort"], effort)
                self.assertFalse(out["mutates_state"])
                self.task["cross_provider_assignment_approved"] = True
                self.pin_mode("balanced")
                balanced = self.compare()
                self.assertEqual(balanced["baseline_route"], out["effective_route"])
                self.assertEqual(balanced["effective_route"], out["recommendation"])
                self.assertEqual("balanced_assignment" in balanced["reason_codes"],
                                 out["recommendation"] != out["effective_route"])
                self.assertFalse(balanced["mutates_state"])
                self.pin_mode("shadow")

    def test_balanced_preserves_native_guards_and_untyped_route(self):
        policy = json.loads((BASE / "workflow.yaml").read_text())
        self.assertEqual(policy["adaptive_router"]["mode"], "balanced")
        self.pin_mode("balanced")
        self.assertEqual(self.compare()["effective_route"]["effort"], "xhigh")
        self.task.update(task_type="crud_api", risk="R2", bounded_check=True)
        self.assertEqual(self.compare()["effective_route"]["effort"], "medium")
        self.request["history"]["latest_dispatch"] = "earlier-dispatch"
        self.assertEqual(self.compare()["effective_route"]["action"], "native_recovery")
        self.request["history"].update(latest_dispatch=None, active_writer=True)
        self.assertEqual(self.compare()["effective_route"]["action"], "hold")
        self.request["history"]["active_writer"] = False
        self.task["risk"] = "unknown"
        self.assertEqual(self.compare()["effective_route"]["effort"], "xhigh")
        self.request["policy_blocked"] = True
        self.assertEqual(self.compare()["effective_route"]["action"], "hold")

    def test_balanced_provider_changes_need_approval_and_scope_quota_to_effective_model(self):
        self.pin_mode("balanced")
        self.task.update(role="test_code", task_type="test_case_draft")
        sol = capability("gpt-6.2-sol")
        haiku = capability("claude-haiku-5-5", "medium", "claude")
        self.request["capabilities"] += [sol, haiku]
        self.quota(usage=90)
        out = self.compare()
        self.assertEqual(out["recommendation"]["agent"], "claude")
        self.assertEqual(out["effective_route"]["model"], "gpt-6.2-sol")
        self.assertEqual(out["effective_route"]["effort"], "medium")
        self.assertIn("balanced_cross_provider_unapproved", out["reason_codes"])
        self.assertEqual(out["quota"]["state"], "protect")
        self.task["cross_provider_assignment_approved"] = True
        out = self.compare()
        self.assertEqual(out["effective_route"], out["recommendation"])
        self.assertEqual(out["quota"]["state"], "unknown")
        haiku["destination_approved"] = False
        self.assertEqual(self.compare()["effective_route"]["agent"], "codex")

    def test_balanced_preserves_review_and_browser_and_routes_frontend(self):
        self.pin_mode("balanced")
        self.request["capabilities"] += [capability("gpt-6.2-astra", "xhigh"),
                                         capability("claude-sonnet-5-5", agent="claude"),
                                         capability("gpt-6.2-sol")]
        self.task.update(role="independent_review", task_type="candidate_review")
        self.assertEqual(self.compare()["effective_route"]["effort"], "xhigh")
        self.task.update(role="browser_test", task_type="component_states", primary_authorized=True,
                         browser_behavior_changes=True)
        self.assertEqual(self.compare()["effective_route"]["model"], "claude-sonnet-5-5")
        self.task.update(role="implementation", task_type="frontend", risk="R2")
        for task_type, effort in (("frontend", "high"), ("css_adjustment", "medium")):
            with self.subTest(task_type=task_type):
                self.task["task_type"] = task_type
                out = self.compare()
                self.assertEqual(out["baseline_route"]["effort"], "xhigh")
                self.assertEqual(out["effective_route"], out["recommendation"])
                self.assertEqual(out["effective_route"]["effort"], effort)

    def test_balanced_safety_paths_do_not_lower_risk_or_enable_local(self):
        self.pin_mode("balanced")
        sol = capability("gpt-6.2-sol")
        astra = capability("gpt-6.2-astra", "xhigh")
        self.request["capabilities"] += [sol, astra]
        self.task.update(role="implementation", task_type="auth_billing_permissions", risk="R2")
        self.assertEqual(self.compare()["effective_route"]["model"], "gpt-6.2-astra")
        self.request["capabilities"].remove(astra)
        self.assertEqual(self.compare()["effective_route"]["action"], "hold")
        self.task.update(role="test_code", task_type="unit_test", risk="R3")
        self.assertEqual(self.compare()["effective_route"]["effort"], "high")
        self.task.update(task_type="security_concurrency_test", critical_invariants=True)
        self.request["capabilities"] += [astra, capability("claude-opus-5-5", agent="claude")]
        out = self.compare()
        self.assertEqual(out["effective_route"]["model"], "gpt-6.2-astra")
        self.assertEqual(out["effective_route"]["effort"], "xhigh")
        self.request["capabilities"].remove(astra)
        self.task["cross_provider_assignment_approved"] = True
        self.assertEqual(self.compare()["effective_route"]["model"], "gpt-6.2-sol")
        self.task.update(role="documentation", task_type="changelog", risk="R1",
                         draft_role="log_summary", draft_optional=True, local_data_approved=True,
                         human_review_planned=True)
        self.quota(usage=90)
        out = self.compare()
        self.assertEqual(out["effective_route"]["model"], "gpt-6.2-sol")
        self.assertIn("local_execution_disabled", out["reason_codes"])

    def test_candidates_respect_capability_and_recommendation_only_experiments(self):
        self.task.update(role="documentation", task_type="api_specification")
        self.request["capabilities"].append({
            **capability("gpt-6.1-terra", "medium"), "destination_approved": False})
        result = self.compare()
        self.assertEqual(result["recommendation"]["model"], "gpt-6.2-sol")
        self.assertIn("shadow_alternative", result["reason_codes"])
        self.task["task_type"] = "changelog"
        result = self.compare()
        self.assertEqual(result["evaluation_candidates"]["status"], "evaluation_only")
        self.assertEqual(result["recommendation"], result["effective_route"])
        self.assertNotIn("draft_recommendation", result)
        self.task.update(role="ui_ux", task_type="screenshot_description")
        result = self.compare()
        self.assertIn("Gemma 12B", result["evaluation_candidates"]["models"])
        self.assertEqual(result["recommendation"], {"action": "policy4_procedure"})

    def test_inline_design_preserves_explicit_opus_and_denial_procedure(self):
        self.task.update(role="design", task_type="simple_change", bounded_check=True)
        self.request["capabilities"] += [capability("claude-opus-5-5", agent="claude"),
                                         capability("gpt-6.2-astra")]
        self.assertEqual(self.compare()["recommendation"], {"action": "coordinator"})
        self.task["opus_only"] = True
        self.assertEqual(self.compare()["recommendation"]["agent"], "claude")

    def test_review_recommendation_uses_verified_integrated_writers(self):
        fingerprint = "a" * 64
        self.request["capabilities"] += [
            capability("gpt-6.2-astra", "xhigh"), capability("gpt-6.2-astra"),
            capability("claude-opus-5-5", agent="claude"), capability("claude-opus-5-5", "xhigh", "claude"),
        ]
        self.task.update(role="independent_review", task_type="candidate_review", risk="R2",
                         candidate_fingerprint=fingerprint, candidate_paths=["app.py"])
        receipt = {"run_id": "run-a", "task_id": "writer", "dispatch_id": "dispatch-w",
                   "session_id": "native-writer", "observed_model": "gpt-6.2-sol",
                   "observed_effort": "xhigh", "receipt_verified": True,
                   "candidate_fingerprint": fingerprint, "accepted_paths": ["app.py"],
                   "surviving_paths": ["app.py"]}
        evidence = {"candidate_fingerprint": fingerprint, "contributors": [receipt]}
        self.task["review_evidence"] = evidence
        for model, reviewer in (("gpt-6.2-sol", "gpt-6.2-astra"),
                                ("claude-sonnet-5-5", "gpt-6.2-astra"),
                                ("gpt-6.2-astra", "claude-opus-5-5")):
            with self.subTest(model=model):
                receipt["observed_model"] = model
                self.task["cross_provider_review_approved"] = True
                result = self.compare()
                self.assertEqual(result["effective_route"]["effort"], "xhigh")
                self.assertEqual(result["effective_route"]["model"], "gpt-6.2-astra")
                self.assertEqual(result["recommendation"]["model"], reviewer)
                self.assertEqual(result["recommendation"]["effort"], "high")
                self.assertTrue(result["recommendation"]["fresh_session"])
        evidence["contributors"].append({**receipt, "dispatch_id": "second", "session_id": "other-writer",
                                         "observed_model": "gpt-6.2-sol"})
        self.task["risk"] = "R4"
        self.assertEqual(self.compare()["recommendation"]["effort"], "xhigh")
        self.task["cross_provider_review_approved"] = False
        self.assertIn("review_cross_provider_unapproved", self.compare()["reason_codes"])
        evidence["contributors"][1]["session_id"] = receipt["session_id"]
        self.assertIn("review_provenance_unverified", self.compare()["reason_codes"])
        evidence["contributors"][1]["session_id"] = "other-writer"
        receipt["observed_effort"] = "unverified-effort"
        self.assertIn("review_provenance_unverified", self.compare()["reason_codes"])
        receipt["observed_effort"] = "xhigh"
        receipt["surviving_paths"] = ["not-in-candidate.py"]
        self.assertIn("review_provenance_unverified", self.compare()["reason_codes"])
        receipt["surviving_paths"] = ["app.py"]
        receipt["accepted_paths"] = ["other.py"]
        self.assertIn("review_provenance_unverified", self.compare()["reason_codes"])
        receipt["accepted_paths"] = ["app.py"]
        receipt["receipt_verified"] = False
        self.assertIn("review_provenance_unverified", self.compare()["reason_codes"])
        evidence["candidate_fingerprint"] = "b" * 64
        result = self.compare()
        self.assertEqual(result["recommendation"]["action"], "hold")
        self.assertEqual(result["effective_route"]["model"], "gpt-6.2-astra")

    def test_unclassified_typed_work_holds_advice_without_changing_baseline(self):
        self.request["capabilities"] += [capability("claude-haiku-5-5", "medium", "claude"),
                                         capability("claude-opus-5-5", "high", "claude"),
                                         capability("gpt-6.2-astra", "xhigh")]
        for role, task_type, baseline in (
                ("documentation", "korean_document", "gpt-6.2-sol"),
                ("documentation", "final_document_validation", "gpt-6.2-sol"),
                ("design", "simple_change", "claude-opus-5-5"),
                ("independent_review", "candidate_review", "gpt-6.2-astra")):
            with self.subTest(role=role, task_type=task_type):
                self.task.update(role=role, task_type=task_type, risk=None)
                result = self.compare()
                self.assertEqual(result["effective_route"]["model"], baseline)
                self.assertEqual(result["recommendation"]["action"], "hold")
                self.assertIn("risk_unclassified", result["reason_codes"])

    def test_design_scoped_denial_keeps_independent_review_fixed(self):
        self.task.update(role="design", effort="high", fallback_authorized=True, opus_only=False)
        self.request["capabilities"] += [capability("claude-opus-5-5", agent="claude"),
                                         capability("gpt-6.2-astra"), capability("gpt-6.2-astra", "xhigh")]
        self.quota("claude", 100, "claude-opus-5-5")
        self.assertEqual(self.compare()["effective_route"]["agent"], "claude")
        self.request["denial"] = {"run": "run-a", "host": "fixture-mac", "account": "fixture-claude",
                                  "model": "claude-opus-5-5", "denial": "spend_limit_reached",
                                  "observed_at": 710, "source": "fixture"}
        result = self.compare()
        self.assertEqual(result["effective_route"]["model"], "gpt-6.2-astra")
        self.assertEqual(result["valid_until"], 1010)
        self.task["opus_only"] = True
        self.assertEqual(self.compare()["effective_route"]["action"], "hold")
        self.task["role"] = "independent_review"
        self.assertEqual(self.compare()["effective_route"]["effort"], "xhigh")

    def test_browser_denial_requires_matching_task_and_native_fallback_access(self):
        self.task.update(role="browser_test", browser_behavior_changes=True, primary_authorized=True,
                         fallback_authorized=True)
        self.request["capabilities"].append(capability("claude-sonnet-5-5", agent="claude"))
        denial = {"run_id": "run-a", "host": "fixture-mac", "account": "fixture-claude",
                  "task_id": "other", "model": "claude-sonnet-5-5", "dispatch_id": None,
                  "code": "model_unavailable", "source": "fixture", "observed_at": 995}
        self.request["denial"] = denial
        self.assertEqual(self.compare()["effective_route"]["agent"], "claude")
        denial["task_id"] = "task-a"
        self.assertEqual(self.compare()["effective_route"]["action"], "hold")
        self.request["capabilities"].append(capability("gpt-6.1-sol"))
        self.assertEqual(self.compare()["effective_route"]["model"], "gpt-6.1-sol")
        self.task.update(browser_behavior_changes=False, no_impact_reason="fixture")
        self.assertEqual(self.compare()["effective_route"]["action"], "not_applicable")

    def test_invalid_input_reports_comparison_gap(self):
        example = json.dumps(self.request)
        duplicate = example.replace('"active_writer": false', '"active_writer": true, "active_writer": false')
        self.assertNotEqual(example, duplicate)
        for data in (b"{", b"x" * 262145, duplicate.encode()):
            with tempfile.NamedTemporaryFile() as f:
                f.write(data)
                f.flush()
                result = cli("--input", f.name)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(json.loads(result.stdout)["reason_codes"], ["comparison_unavailable"])

    def test_installed_layout_pins_and_archive_links(self):
        for md in (BASE / "references/v4").rglob("*.md"):
            for target in re.findall(r"\]\(([^)]+)\)", md.read_text()):
                path = target.split("#")[0]
                if path and "://" not in path:
                    self.assertTrue((md.parent / path).is_file(), f"{md}: {path}")
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "coding-flow"
            shutil.copytree(BASE, base)
            other_cli = [sys.executable, "-B", str(base / "scripts/adaptive_route.py")]
            self.assertEqual(json.loads(cli("--pins", command=other_cli).stdout), self.pins)
            self.assertEqual(json.loads(cli("--pins", "--variant", "personal", command=other_cli).stdout),
                             self.pins)
            self.assertEqual(cli("--pins", "--variant", "work", command=other_cli).returncode, 2)
            (base / "references/v4/references/task-routing.md").write_text("changed")
            self.assertNotEqual(json.loads(cli("--pins", command=other_cli).stdout), self.pins)
