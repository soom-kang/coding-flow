"""Regression checks for the v2 provider routing boundary (standard library only)."""
import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / "skills" / "coding-flow"
SCRIPT = SKILL / "scripts" / "opus_route.py"
spec = importlib.util.spec_from_file_location("opus_route", SCRIPT)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class OpusRoutingTests(unittest.TestCase):
    scope = {"run": "run-test", "host": "local", "account": "account-a"}

    def observation(self, **overrides):
        return {
            **self.scope, "model": "claude-opus-5-5", "source": "receipt-test",
            "denial": "usage_limit_reached", "observed_at": 990, "resets_at": 1020,
            **overrides,
        }

    def select(self, observation, role="design", **scope):
        binding = {**self.scope, **scope}
        return module.route(role, **binding, observation=observation, now=1000)

    def test_only_opus_roles_and_only_confirmed_denials(self):
        for role in ("design", "independent_review"):
            for denial in ("usage_limit_reached", "spend_limit_reached", "model_unavailable"):
                with self.subTest(role=role, denial=denial):
                    self.assertEqual(self.select(self.observation(denial=denial), role), "fallback")
        for role in ("first_review", "implementation", "discovery", "coordinator"):
            with self.subTest(role=role):
                self.assertEqual(self.select(self.observation(), role), "primary")

    def test_unknown_or_out_of_scope_evidence(self):
        observations = [None, {}, self.observation(source=" "), self.observation(model="other"),
                        self.observation(run="older"), self.observation(host="remote"),
                        self.observation(account="account-b")]
        for denial in ("allowed", "high_usage", "context_limit", "rate_limit_error", "429",
                       "authentication_error", "permission_error", "network_error", [], None):
            observations.append(self.observation(denial=denial))
        for observation in observations:
            with self.subTest(observation=observation):
                self.assertEqual(self.select(observation), "primary")
        self.assertEqual(self.select(self.observation(), account=""), "primary")

    def test_reset_time_and_age(self):
        for update in ({"resets_at": 1000}, {"resets_at": 995}, {"observed_at": 1001},
                       {"resets_at": False}, {"observed_at": float("nan")},
                       {"resets_at": None, "observed_at": 700}):
            with self.subTest(update=update):
                self.assertEqual(self.select(self.observation(**update)), "primary")
        self.assertEqual(self.select(self.observation(resets_at=None, observed_at=701)), "fallback")

    def test_cli_without_evidence_and_unreadable_receipt(self):
        args = [sys.executable, str(SCRIPT), "--run", "r", "--host", "local",
                "--account", "a", "--role", "design"]
        self.assertEqual(subprocess.check_output(args, text=True).strip(), "primary")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "receipt.json"
            for contents in (None, b"{", b"\xff"):
                with self.subTest(contents=contents):
                    if contents is not None:
                        path.write_bytes(contents)
                    result = subprocess.run(args + ["--evidence", str(path)], capture_output=True, check=True)
                    self.assertEqual(result.stdout.strip(), b"primary")
                    self.assertIn(b"unavailable", result.stderr)
            first_review = args[:-1] + ["first_review", "--evidence", str(path)]
            result = subprocess.run(first_review, capture_output=True, check=True)
            self.assertEqual(result.stdout.strip(), b"primary")
            self.assertEqual(result.stderr, b"")


if __name__ == "__main__":
    unittest.main()
