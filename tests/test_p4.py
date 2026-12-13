import json
import tempfile
import unittest
from pathlib import Path
from subprocess import CompletedProcess
from unittest.mock import patch

from scripts import p4


class P4Tests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name).resolve()
        self.root = self.folder / "S-delegated"
        self.root.mkdir()
        self.approval = self.folder / "p4-approval.json"
        self.pin = self.folder / "p4-tier.lock"
        self.contract = dict(evaluation=self.folder.name, approved=True, service_tier="standard")
        self.approval.write_text(json.dumps(self.contract))
        self.pin.write_text("standard")
        self.agent = dict(orcaSessionId="host", agent="codex", state="working")
        self.host = dict(agents=[self.agent], truncated=False)
        fields = dict(cwd=str(self.root), model="gpt-6.3-astra")
        self.settings = dict(fields, service_tier="standard", reasoning_effort="high")
        self.context = dict(fields, effort="high", turn_id="t")
        self.rows = [
            dict(type="session_meta", payload=dict(cwd=str(self.root), id="p", session_id="p",
                                                   timestamp="1970-01-01T00:00:01Z")),
            dict(type="turn_context", payload=self.context),
            dict(type="event_msg", payload=dict(type="thread_settings_applied", thread_id="p",
                                                thread_settings=self.settings))]
        self.events = []
        for i in (1, 2):
            u = dict(input_tokens=10, cached_input_tokens=8, cache_write_input_tokens=0,
                     output_tokens=2, reasoning_output_tokens=1, total_tokens=12)
            totals = {k: v*i for k, v in u.items()}
            self.events += [
                dict(type="token_usage_record", payload=dict(response_id=str(i), model=fields["model"],
                     thread_id="p", session_id="p", turn_id="t", usage=u, turn_token_usage=totals,
                     thread_token_usage=totals)),
                dict(type="event_msg", payload=dict(type="token_count",
                     info=dict(last_token_usage=u, total_token_usage=totals)))]
        self.events.append(dict(type="event_msg", payload=dict(type="task_complete", turn_id="t")))

    def observe(self, start=0):
        return p4.observe(self.host, "host", iter(self.rows), self.root, start, "p", "standard")

    def test_identity(self):
        self.assertEqual(self.observe(), "standard")
        for record, key, value in [(self.agent, "state", "done"), (self.agent, "orcaSessionId", "foreign"),
                                   (self.settings, "service_tier", "priority"), (self.settings, "service_tier", None),
                                   (self.context, "effort", "medium"), (self.settings, "model", "other"),
                                   (self.context, "cwd", "/elsewhere"), (self.host, "truncated", True)]:
            with self.subTest(key=key), patch.dict(record, {key: value}), self.assertRaises(ValueError):
                self.observe()
        with self.assertRaises(ValueError):
            self.observe(-65)
        with self.assertRaises(ValueError):
            p4.observe(self.host, "host", iter(self.rows+self.events), self.root, 0, "p", "standard")
        self.host["agents"].append(self.agent)
        with self.assertRaises(ValueError):
            self.observe()

    def test_usage(self):
        data = p4.usage(iter(self.events), "p", "t")
        self.assertEqual(data, dict(response_count=2, first_input_tokens=10, input_uncached_tokens=4,
                         cache_read_tokens=16, cache_write_tokens=0, output_tokens=4,
                         reasoning_tokens=2, total_tokens=24))
        for bad in (self.events[:-1], self.events[2:], self.events[:2]+self.events, self.events[1:],
                    self.events[:3]+self.events[4:], self.events+[self.rows[1]]):
            with self.assertRaises(ValueError):
                p4.usage(iter(bad), "p", "t")
        self.events[0]["payload"]["usage"]["cached_input_tokens"] = 11
        with self.assertRaises(ValueError):
            p4.usage(iter(self.events), "p", "t")

    @patch.object(p4, "workspace")
    def test_private_receipt(self, workspace):
        workspace.return_value = self.host
        with tempfile.TemporaryDirectory() as temp:
            log = Path(temp) / "private.jsonl"
            receipt = dict(log=str(log), start=0, thread="p", orca_id="host")
            log.write_text("\n".join(map(json.dumps, self.rows)))
            self.assertEqual(p4.inspect_session(self.root, receipt)["status"], "OBSERVED")
            self.settings["service_tier"] = "priority"
            log.write_text("\n".join(map(json.dumps, self.rows + self.events)))
            with self.assertRaisesRegex(p4.Hold, "tier_mismatch"):
                p4.inspect_session(self.root, receipt)
            result = p4.inspect_session(self.root, receipt, audit=True)
            with self.assertRaisesRegex(p4.Hold, "tier_mismatch"):
                p4.inspect_session(self.root, receipt, verify=True)
            self.settings["service_tier"] = "standard"
            log.write_text("\n".join(map(json.dumps, self.rows + self.events)))
            self.assertEqual(p4.inspect_session(self.root, receipt, verify=True)["status"], "VERIFIED")
            self.assertEqual(result["status"], "AUDIT")
            self.assertEqual(result["usage"]["response_count"], 2)
            self.assertNotIn(str(log), json.dumps(result))
            self.assertEqual(workspace.call_count, 2)

    @patch.object(p4, "sandbox_preflight", return_value="private")
    @patch.object(p4.subprocess, "run")
    def test_probe(self, run, sandbox):
        denied = dict(ok=False, error=dict(code="runtime_access_denied", data=dict(systemCode="EPERM"),
                                           message="private"))
        run.return_value = CompletedProcess([], 1, json.dumps(denied))
        self.assertEqual(p4.preflight(self.root), dict(status="HOLD", reason="runtime_access_denied", EPERM=True))
        self.assertEqual(run.call_count, 1)
        run.return_value = CompletedProcess([], 0, json.dumps(dict(ok=True, result=dict(agents=[], truncated=False))))
        self.pin.unlink()
        self.assertEqual(p4.preflight(self.root), dict(status="PREFLIGHT", approved_tier="standard",
                                                       evidence_root="private"))
        sandbox.assert_called_once_with(self.root)
        self.assertFalse(self.pin.exists())
        for call in run.call_args_list:
            self.assertEqual(call.args[0][1:3], ["agent", "list"])

    @patch.object(p4.subprocess, "run")
    def test_sandbox_gate(self, run):
        script = self.folder / "skill/scripts/flow.py"
        script.parent.mkdir(parents=True)
        script.write_text("old")
        with self.assertRaisesRegex(p4.Hold, "stale_flow_copy"):
            p4.sandbox_preflight(self.root)
        run.assert_not_called()
        source = Path(p4.__file__).resolve().parents[1] / "skills/coding-flow/scripts/flow.py"
        script.write_text(source.read_text().replace('dict(workflow["astra_build"], effort="high" if high else "medium")',
                                                     'dict(workflow["astra_build"], effort="high")'))
        ok = CompletedProcess([], 0, '{"storage":"external","snapshot":"verified"}')
        denied = CompletedProcess([], 1, '{"ok":false,"error":{"code":"runtime_access_denied"}}')
        run.side_effect = [denied, ok, denied, ok, CompletedProcess([], 0, '{"ok":true,"result":{"agents":[],"truncated":false}}')]
        with self.assertRaisesRegex(p4.Hold, "sandbox_storage"):
            p4.sandbox_preflight(self.root)
        with self.assertRaisesRegex(p4.Hold, "sandbox_orca"):
            p4.sandbox_preflight(self.root)
        self.assertEqual(p4.sandbox_preflight(self.root), str(self.folder / "evidence"))
        for call in run.call_args_list:
            self.assertEqual(call.args[0][:2], ["codex", "sandbox"])
            self.assertNotIn("launch", call.args[0])

    @patch.object(p4, "sandbox_preflight", return_value="private")
    @patch.object(p4, "workspace")
    def test_shared_approval(self, workspace, sandbox):
        workspace.return_value = dict(agents=[], truncated=False)
        self.pin.unlink()
        self.approval.unlink()
        with self.assertRaisesRegex(p4.Hold, "approval_missing"):
            p4.preflight(self.root)
        for fields in (dict(approved=False), dict(approved=1), dict(evaluation="foreign"),
                       dict(service_tier="fast"), dict(service_tier=None), dict(allow_fallback=True)):
            self.approval.write_text(json.dumps(dict(self.contract, **fields)))
            with self.assertRaisesRegex(p4.Hold, "approval_invalid"):
                p4.preflight(self.root)
        workspace.assert_not_called()
        self.approval.write_text(json.dumps(dict(self.contract, service_tier="priority")))
        self.assertEqual(p4.preflight(self.root)["approved_tier"], "priority")
        with self.assertRaisesRegex(p4.Hold, "pin_missing"):
            p4.approved_tier(self.root)
        with self.assertRaisesRegex(p4.Hold, "approval_changed"):
            p4.pin_for_launch(self.root, "standard")
        p4.pin_for_launch(self.root, "priority")
        p4.pin_for_launch(self.root, "priority")
        for name in p4.ARMS:
            arm = self.folder / name
            arm.mkdir(exist_ok=True)
            self.assertEqual(p4.preflight(arm)["approved_tier"], "priority")
        self.approval.write_text(json.dumps(self.contract))
        with self.assertRaisesRegex(p4.Hold, "approval_changed"):
            p4.preflight(arm)
        self.pin.unlink()
        (self.folder / "S-delegated.start").touch()
        with self.assertRaisesRegex(p4.Hold, "pin_missing"):
            p4.preflight(arm)

    @patch.object(p4, "workspace")
    def test_priority_and_builder(self, workspace):
        workspace.return_value = self.host
        self.approval.write_text(json.dumps(dict(self.contract, service_tier="priority")))
        self.pin.write_text("priority")
        log = self.folder / "private.jsonl"
        receipt = dict(log=str(log), start=0, thread="p", orca_id="host")
        def check():
            log.write_text("\n".join(map(json.dumps, self.rows)))
            return p4.inspect_session(self.root, receipt)
        for tier in ("standard", "unknown", None):
            self.settings["service_tier"] = tier
            with self.assertRaisesRegex(p4.Hold, "tier_mismatch"):
                check()
        self.settings["service_tier"] = "priority"
        self.assertEqual(check()["requested_tier"], "priority")
        self.host["agents"].append(dict(self.agent, orcaSessionId="builder"))
        receipt.update(orca_id="builder", coordinator_id="host")
        self.assertEqual(check()["approved_tier"], "priority")
        with patch.dict(self.settings, service_tier="standard"), self.assertRaisesRegex(p4.Hold, "tier_mismatch"):
            check()
        with patch.dict(receipt, coordinator_id="foreign"), self.assertRaises(p4.Hold):
            check()
        self.rows.append(self.events[0])
        self.events[0]["payload"]["service_tier"] = "standard"
        with self.assertRaisesRegex(p4.Hold, "tier_mismatch"):
            check()
        with self.assertRaisesRegex(p4.Hold, "tier_mismatch"):
            p4.usage(iter(self.events), "p", "t", requested="priority")

    @patch.object(p4, "workspace")
    def test_nonexclusive(self, workspace):
        for listing in (self.host, dict(agents=[], truncated=True), dict(agents=[])):
            workspace.return_value = listing
            with self.assertRaisesRegex(p4.Hold, "ambiguous_workspace"):
                p4.preflight(self.root)
