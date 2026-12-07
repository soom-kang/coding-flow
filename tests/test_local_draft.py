import hashlib
import importlib.util
import json
import os
from pathlib import Path
import select
import signal
import tempfile
import time
import unittest


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "local_draft", ROOT / "skills/coding-flow/scripts/local_draft.py")
ld = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ld)

NOW = 1800000000
HOST = "test-host"
REGISTRY = json.loads((ROOT / "skills/coding-flow/references/model-registry.json").read_text())
QWEN, = REGISTRY["local_models"]
TEXT = "Summarize the synthetic test results."


def resources(**changes):
    base = dict(host=HOST, observed_at=NOW, memory_pressure="normal",
                thermal_state="nominal", swap_window_s=60, swap_increase_bytes=0,
                gpu_window_s=10, gpu_pct=0, available_gib=18, user_busy=False, active_loads=[])
    return {**base, **changes}


def instance(**changes):
    return {**dict(resources=resources(), host=HOST, endpoint=ld.FIXTURE_ENDPOINT,
                   instance_id="test-process-1", access_revision="test-acl-1",
                   tag=QWEN["tag"], digest=QWEN["digest"], loaded_tags=[]), **changes}


def response(**changes):
    return json.dumps({**dict(model=QWEN["tag"], done=True, done_reason="stop", eval_count=2, prompt_eval_count=64,
                              message={"role": "assistant", "content": json.dumps({"draft": "Draft."})}), **changes}).encode()


class ResourceTests(unittest.TestCase):
    def test_thresholds_for_qwen_log_summary(self):
        self.assertEqual((QWEN["tag"], QWEN["roles"]), ("qwen3.5:4b-mlx", ["log_summary"]))

        def check(**fields):
            return ld.resource_reason(resources(**fields), HOST, QWEN, NOW)

        self.assertEqual(check(available_gib=14, gpu_pct=29.9), "resource_ok")
        self.assertEqual(check(available_gib=13.99), "resource_memory_headroom")
        self.assertEqual(check(gpu_pct=30), "resource_gpu")

    def test_missing_stale_unsafe_or_unbound_observations(self):
        for field, value, reason in [
                ("host", "wrong", "resource_host_mismatch"),
                ("observed_at", NOW + 1, "resource_stale"), ("observed_at", NOW - 10, "resource_stale"),
                ("memory_pressure", "warning", "resource_memory_pressure"),
                ("thermal_state", None, "resource_thermal"),
                ("swap_window_s", 59, "resource_swap"), ("swap_increase_bytes", 1, "resource_swap"),
                ("swap_increase_bytes", False, "resource_swap"),
                ("gpu_pct", float("nan"), "resource_gpu"), ("gpu_window_s", 0, "resource_gpu"),
                ("available_gib", None, "resource_memory_headroom"),
                ("user_busy", None, "resource_foreground"),
                ("active_loads", ["browser_qa"], "resource_foreground")]:
            with self.subTest(field=field, value=value):
                self.assertEqual(ld.resource_reason(resources(**{field: value}), HOST, QWEN, NOW), reason)
        self.assertEqual(ld.resource_reason(resources(observed_at=NOW - 9.99), HOST, QWEN, NOW),
                         "resource_ok")
        self.assertEqual(ld.resource_reason(resources(), HOST, {**QWEN, "digest": "x"}, NOW),
                         "resource_invalid_candidate")

    def test_sampler_reports_unknown_sensors(self):
        snapshot = ld.sample()
        self.assertEqual(len(snapshot["host"]), 64)
        self.assertIsNone(snapshot["gpu_pct"])
        self.assertIsNone(snapshot["swap_increase_bytes"])
        self.assertNotEqual(ld.resource_reason(snapshot, snapshot["host"], QWEN, time.time()),
                            "resource_ok")


@unittest.skipUnless(hasattr(os, "fork"), "POSIX adapter fixture")
class AdapterTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.state = Path(self.temp.name)
        self.request = dict(mode="offline_fixture", workspace_class="personal", data_class="non_sensitive",
                            required=False, risk="R1", kind="log_summary", run="run-A", task="task-A",
                            native_writer="native-A", human_review_planned=True)
        self.approval = {**self.request, "purpose": "offline_fixture", "host": HOST,
                         "endpoint": ld.FIXTURE_ENDPOINT, "tag": QWEN["tag"], "digest": QWEN["digest"],
                         "instance_id": "test-process-1", "access_revision": "test-acl-1",
                         "adapter_success_receipt": "synthetic-success",
                         "direct_client_denial_receipt": "synthetic-denial",
                         "role_validation_receipt": "synthetic-validation",
                         "text_sha256": hashlib.sha256(TEXT.encode()).hexdigest()}

    def call(self, **changes):
        args = dict(text=TEXT, request=self.request, approval=self.approval, candidate=QWEN,
                    host=HOST, state_dir=self.state, inspect=instance,
                    transport=lambda *_: response(), clock=lambda: NOW)
        return ld.offline_draft(**{**args, **changes})

    def test_allowed_return_requires_original_native_writer(self):
        def exchange(endpoint, body):
            self.assertEqual(endpoint, ld.FIXTURE_ENDPOINT)
            self.assertEqual(body["model"], QWEN["tag"])
            self.assertEqual(body["keep_alive"], 0)
            self.assertIs(body["stream"], False)
            self.assertIs(body["think"], False)
            self.assertEqual(body["options"], {"num_ctx": 4096, "num_predict": 512})
            self.assertEqual(body["format"]["required"], ["draft"])
            self.assertEqual(body["messages"][0]["role"], "system")
            self.assertEqual(body["messages"][1], {"role": "user", "content": TEXT})
            return response()
        expected = {"status": "draft", "reason": "human_review_required",
                    "text": "Draft.", "native_writer": "native-A"}
        self.assertEqual(self.call(transport=exchange), expected)
        self.assertEqual(self.call(transport=exchange), expected)
        self.assertFalse((self.state / ld.MARKER).exists())

    def test_mode_privacy_scope_and_destinations_stop_before_inspection(self):
        def unexpected():
            self.fail("ineligible request reached inventory probe")
        for field, value, reason in [
                ("mode", "shadow", "execution_off"), ("mode", "balanced", "execution_off"),
                ("workspace_class", "work", "privacy_denied"), ("data_class", "unknown", "privacy_denied"),
                ("required", True, "scope_denied"), ("risk", "R4", "scope_denied"),
                ("kind", "implementation", "scope_denied"), ("native_writer", "other", "owner_or_scope_mismatch"),
                ("endpoint", "https://outside.invalid/api/chat", "binding_mismatch")]:
            with self.subTest(field=field, value=value):
                self.assertEqual(self.call(request={**self.request, field: value}, inspect=unexpected),
                                 {"status": "held", "reason": reason})
        self.assertEqual(self.call(text=TEXT + " extra", inspect=unexpected)["reason"], "text_approval_missing")
        self.assertEqual(self.call(text="가" * 2001, inspect=unexpected)["reason"], "input_oversize")
        self.assertEqual(self.call(approval={**self.approval, "direct_client_denial_receipt": ""},
                                   inspect=unexpected)["reason"], "instance_evidence_missing")
        self.assertEqual(self.call(approval={**self.approval, "endpoint": "http://127.0.0.1:11434/api/chat"},
                                   inspect=unexpected)["reason"], "binding_mismatch")

    def test_changed_conditions_inside_lease_hold_before_send(self):
        for changes, reason in [
                ({"resources": resources(memory_pressure="critical")}, "resource_memory_pressure"),
                ({"instance_id": "restarted"}, "instance_changed"),
                ({"access_revision": "different"}, "instance_changed"),
                ({"tag": "mimo-v2.6:9b"}, "model_changed"), ({"digest": "0" * 64}, "model_changed"),
                ({"loaded_tags": ["someone-else"]}, "instance_busy")]:
            with self.subTest(changes=changes):
                checks = iter([instance(), instance(**changes)])
                self.assertEqual(self.call(inspect=lambda: next(checks))["reason"], reason)
                self.assertFalse((self.state / ld.MARKER).exists())

    def test_rising_pressure_during_exchange_quarantines_request(self):
        def slow(*_):
            time.sleep(4)
            return response()
        checks = iter([instance(), instance(), instance(resources=resources(user_busy=True))])
        self.assertEqual(self.call(inspect=lambda: next(checks), transport=slow)["reason"],
                         "resource_foreground")
        self.assertEqual(self.call()["reason"], "in_flight_quarantine")

    def test_non_log_roles_and_non_qwen_models_are_blocked_before_preflight(self):
        def unexpected():
            self.fail("ineligible request reached inventory probe")

        for kind in ("documentation_draft", "unit_test_draft"):
            self.request["kind"] = self.approval["kind"] = kind
            self.assertEqual(self.call(inspect=unexpected)["reason"], "scope_denied")
        self.request["kind"] = self.approval["kind"] = "log_summary"
        self.assertEqual(self.call(inspect=unexpected, candidate={**QWEN, "tag": "mimo-v2.6:9b"})["reason"],
                         "resource_invalid_candidate")
        self.assertEqual(self.call(inspect=unexpected, candidate={**QWEN, "context_tokens": 8192})["reason"],
                         "resource_invalid_candidate")

    def test_human_review_must_be_planned_by_request_and_approval(self):
        request = {**self.request, "human_review_planned": False}
        approval = {**self.approval, "human_review_planned": None}
        self.assertEqual(self.call(request=request)["reason"], "human_review_required")
        self.assertEqual(self.call(approval=approval)["reason"], "human_review_required")

    def test_busy_lease_and_state_permissions(self):
        with ld._lease(self.state):
            self.assertEqual(self.call()["reason"], "lease_busy")
        self.state.chmod(0o755)
        self.assertEqual(self.call()["reason"], "state_permissions")
        self.state.chmod(0o700)
        self.assertEqual(self.call()["status"], "draft")

    def test_post_send_failure_is_quarantined_across_clients(self):
        def lost(*_):
            raise ConnectionError
        self.assertEqual(self.call(transport=lost), {"status": "held", "reason": "response_lost"})
        self.assertNotIn(TEXT, (self.state / ld.MARKER).read_text())
        self.assertEqual(self.call()["reason"], "in_flight_quarantine")

    def test_stalled_transfer_obeys_total_deadline(self):
        def stalled(*_):
            time.sleep(6)
            return response()
        start = time.monotonic()
        self.assertEqual(self.call(candidate={**QWEN, "timeout_s": 1}, transport=stalled)["reason"],
                         "response_timeout")
        self.assertLess(time.monotonic() - start, 5)
        self.assertEqual(self.call()["reason"], "in_flight_quarantine")

    def test_invalid_responses_never_return_text(self):
        bad = [(response(done=False), "response_incomplete"),
               (response(done_reason="length"), "response_incomplete"),
               (response(model="other"), "response_incomplete"),
               (b"{}", "response_incomplete"), (b'{"model":"x","model":"y"}', "response_invalid"),
               (response(prompt_eval_count=4096), "response_invalid"),
               (response(message={"role": "assistant", "content": "free text"}), "response_invalid"),
               (response(message={"role": "assistant", "content": '{"draft":"a","extra":1}'}), "response_invalid"),
               (response(eval_count=513), "response_invalid"),
               (response(message={"role": "assistant", "content": "draft", "tool_calls": []}), "response_invalid"),
               (b"not json", "response_invalid"),
               (b" " * (ld.MAX_RESPONSE_BYTES + 1), "response_oversize")]
        for raw, reason in bad:
            with self.subTest(reason=reason), tempfile.TemporaryDirectory() as state:
                self.assertEqual(self.call(transport=lambda *_: raw, state_dir=state),
                                 {"status": "held", "reason": reason})
                self.assertTrue((Path(state) / ld.MARKER).is_file())

    def test_adapter_process_death_retains_durable_marker(self):
        ready_r, ready_w = os.pipe()
        worker = os.fork()
        if worker == 0:
            try:
                os.close(ready_r)
                def exchange(*_):
                    os.write(ready_w, b"1")
                    time.sleep(.3)
                    return response()
                self.call(transport=exchange)
            finally:
                os._exit(0)
        os.close(ready_w)
        try:
            self.assertTrue(select.select([ready_r], [], [], 3)[0])
            self.assertEqual(os.read(ready_r, 1), b"1")
        finally:
            os.close(ready_r)
            os.kill(worker, signal.SIGKILL)
            os.waitpid(worker, 0)
        self.assertEqual(self.call()["reason"], "in_flight_quarantine")


if __name__ == "__main__":
    unittest.main()
