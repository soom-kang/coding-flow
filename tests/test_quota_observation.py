"""Offline fixtures for scoped, advisory subscription windows."""

import importlib.util
import json
import unittest
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / "skills/coding-flow/scripts/quota_observation.py"
spec = importlib.util.spec_from_file_location("quota_observation", SCRIPT)
quota = importlib.util.module_from_spec(spec)
spec.loader.exec_module(quota)


class QuotaObservationTests(unittest.TestCase):
    scope = {"host": "fixture-host", "account": "binding-a", "model": "fixture-model"}
    unknown = {"state": "unknown", "valid_until": None, "windows": []}

    def observation(self, payload, provider="codex", **extra):
        return {**self.scope, "provider": provider, "observed_at": 1000, "payload": payload, **extra}

    def read(self, observation, provider="codex", now=1010, **overrides):
        return quota.summarize(observation, provider=provider, now=now, **{**self.scope, **overrides})

    def codex(self, used=70, **window):
        return self.observation({"rateLimits": {"limitId": "codex",
            "primary": {"usedPercent": used, **window}, "secondary": None}}, applicable_buckets=["codex"])

    def claude(self, used=85, **window):
        return self.observation({"rate_limits": {
            "five_hour": {"used_percentage": used, **window}, "seven_day": None}}, provider="claude")

    def test_two_approved_buckets_use_peak_and_earliest_expiration(self):
        windows = {
            "codex": {"limitId": "codex", "primary": {"usedPercent": 11, "resetsAt": 1100},
                      "secondary": {"usedPercent": 82, "windowDurationMins": 10080}},
            "extra": {"primary": {"usedPercent": 94, "resetsAt": 1200}},
            "unused": {"primary": {"usedPercent": 100, "resetsAt": 1000}},
        }
        observation = self.observation({"rateLimits": windows["codex"], "rateLimitsByLimitId": windows},
                                       applicable_buckets=["extra", "codex"])
        expected = {"state": "protect", "valid_until": 1100, "windows": [
            {"bucket": "codex", "window": "primary", "used_percent": 11, "resets_at": 1100},
            {"bucket": "codex", "window": "secondary", "used_percent": 82, "resets_at": None,
             "window_duration_minutes": 10080},
            {"bucket": "extra", "window": "primary", "used_percent": 94, "resets_at": 1200},
        ]}
        self.assertEqual(self.read(observation), expected)
        observation["applicable_buckets"].reverse()
        self.assertEqual(self.read(observation), expected)

    def test_claude_consumes_both_named_windows_and_keeps_fraction(self):
        observation = self.claude(37.5, resets_at=1140)
        observation["payload"]["rate_limits"]["seven_day"] = {"used_percentage": 94.9, "resets_at": 1090}
        result = self.read(observation, "claude")
        self.assertEqual(result["state"], "protect")
        self.assertEqual(result["valid_until"], 1090)
        self.assertEqual(result["windows"], [
            {"bucket": "claude", "window": "five_hour", "used_percent": 37.5, "resets_at": 1140},
            {"bucket": "claude", "window": "seven_day", "used_percent": 94.9, "resets_at": 1090}])

    def test_inclusive_thresholds_and_full_is_only_an_estimate(self):
        for percent, expected in ((0, "normal"), (69.99, "normal"), (70, "conserve"),
                                  (84.99, "conserve"), (85, "protect"), (94.99, "protect"),
                                  (95, "critical_estimate"), (100, "critical_estimate")):
            with self.subTest(percent=percent):
                result = self.read(self.claude(percent, resets_at=None), "claude")
                self.assertEqual(result["state"], expected)
                self.assertEqual(result["valid_until"], 1120)
                self.assertEqual(set(result), {"state", "valid_until", "windows"})

    def test_ttl_reset_and_future_are_exclusive(self):
        self.assertEqual(self.read(self.codex(), now=1000)["state"], "conserve")
        self.assertEqual(self.read(self.codex(), now=1119)["state"], "conserve")
        for now in (999, 1120, 1121, True, 1001.5, None):
            with self.subTest(now=now):
                self.assertEqual(self.read(self.codex(), now=now), self.unknown)
        for reset in (1000, 1009, 1010):
            self.assertEqual(self.read(self.codex(resetsAt=reset)), self.unknown)
        self.assertEqual(self.read(self.codex(resetsAt=1011))["valid_until"], 1011)
        for observed in (None, True, -1, 1000.0, "1000"):
            self.assertEqual(self.read({**self.codex(), "observed_at": observed}), self.unknown)

    def test_scope_must_match_trusted_bindings(self):
        for key in ("provider", "host", "account", "model"):
            for replacement in (None, [], "", "other"):
                self.assertEqual(self.read({**self.codex(), key: replacement}), self.unknown)
        for key in ("host", "account", "model"):
            self.assertEqual(self.read({**self.codex(), key: " "}, **{key: " "}), self.unknown)
        for value in (None, [], False):
            self.assertEqual(self.read(value), self.unknown)

    def test_explicit_binding_required_for_unnamed_legacy_bucket(self):
        observation = self.codex(resetsAt=None, windowDurationMins=None)
        observation["payload"]["rateLimitsByLimitId"] = None
        observation["payload"]["rateLimits"]["limitId"] = None
        self.assertEqual(self.read(observation), self.unknown)
        self.assertEqual(self.read({**observation, "legacy_bucket": "codex"})["state"], "conserve")
        self.assertEqual(self.read({**observation, "legacy_bucket": "unused"}), self.unknown)

    def test_unbound_missing_or_conflicting_buckets_fail_closed(self):
        payload = {"rateLimitsByLimitId": {"codex": {"primary": {"usedPercent": 5}}}}
        for buckets in (None, [], ["absent"], ["codex", "absent"], ["codex", "codex"],
                        "codex", [{}], ["bad\nbucket"]):
            self.assertEqual(self.read(self.observation(payload, applicable_buckets=buckets)), self.unknown)
        observation = self.observation(payload, applicable_buckets=["codex"])
        payload["rateLimitsByLimitId"]["codex"]["limitId"] = "other"
        self.assertEqual(self.read(observation), self.unknown)
        del payload["rateLimitsByLimitId"]["codex"]["limitId"]
        payload["rateLimits"] = {"limitId": "codex", "primary": {"usedPercent": 90}}
        self.assertEqual(self.read(observation), self.unknown)
        payload["rateLimitsByLimitId"] = []
        self.assertEqual(self.read(observation), self.unknown)

    def test_invalid_applicable_values_do_not_create_partial_estimates(self):
        for used in (False, None, "10", [], -1, 101, float("inf"), float("nan")):
            with self.subTest(used=used):
                self.assertEqual(self.read(self.codex(used)), self.unknown)
                self.assertEqual(self.read(self.claude(used), "claude"), self.unknown)
        self.assertEqual(self.read(self.codex(1.2)), self.unknown)
        for bad in (False, 1100.0, "1100", [], 2**64):
            self.assertEqual(self.read(self.codex(resetsAt=bad)), self.unknown)
        for duration in (0, False, "300", -1):
            self.assertEqual(self.read(self.codex(windowDurationMins=duration)), self.unknown)
        for window in (False, {}, {"usedPercent": 50, "resetsAt": 1010}):
            observation = self.codex()
            observation["payload"]["rateLimits"]["secondary"] = window
            self.assertEqual(self.read(observation), self.unknown)
        for limits in ([], {}, {"seven_day": None}, {"five_hour": {"used_percentage": True}}):
            self.assertEqual(self.read(self.observation({"rate_limits": limits}, "claude"), "claude"), self.unknown)

    def test_unknown_provider_fields_and_denials_do_not_leak(self):
        sentinel = "ignored-fixture-text"
        observation = self.codex(100)
        payload = observation["payload"]
        payload.update({"ordinaryUsageAllowed": False, "accountId": sentinel, "error": {"code": 429}})
        payload["rateLimits"].update({"limitName": sentinel, "credits": {"display": sentinel}})
        result = self.read(observation)
        self.assertEqual(result["state"], "critical_estimate")
        self.assertNotIn(sentinel, json.dumps(result))
        for payload in ({"error": {"status": 429}}, {"context_window": {"used_percentage": 100}},
                        {"ordinaryUsageAllowed": False}, {"rateLimits": {"credits": {"display": sentinel}}}):
            self.assertEqual(self.read(self.observation(payload, applicable_buckets=["codex"])), self.unknown)


if __name__ == "__main__":
    unittest.main()
