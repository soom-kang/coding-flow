import json
import subprocess
import sys
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "skills/coding-flow/scripts/metrics.py"


class MetricsTests(unittest.TestCase):
    def call(self, rows, command="summary", ok=True):
        result = subprocess.run([sys.executable, "-B", SCRIPT, command], text=True,
                                input="".join(json.dumps(row) + "\n" for row in rows),
                                capture_output=True, check=False)
        self.assertEqual(result.returncode, 0 if ok else 2, result.stderr)
        return json.loads(result.stdout) if ok else result.stderr

    def test_response_breakdown(self):
        row = dict(request_id="q", event_id="e", run_id="r", session_id="s", turn_id="a",
                   usage_source="turn", total_tokens=14, first_input_tokens=6, pre_build_tokens=7,
                   input_uncached_tokens=5, cache_read_tokens=7, response_count=2, output_tokens=2)
        second = dict(row, turn_id="b", event_id="f", first_input_tokens=None, pre_build_tokens=0)
        third = dict(row, session_id="s2", event_id="g", result="accepted")
        sample = self.call([row, row, second, third])
        self.assertEqual([sample[k] for k in ("response_count", "first_input_tokens", "pre_build_tokens",
                          "cache_read_tokens", "input_uncached_tokens", "output_tokens", "known_tokens")],
                         [6, 12, 14, 21, 15, 6, 42])
        self.assertIsNone(sample["reasoning_tokens"])
        self.assertIsNone(self.call([row, dict(second, response_count=None)])["response_count"])
        for change in (dict(response_count=0), dict(pre_build_tokens=15), dict(first_input_tokens=True),
                       dict(cache_read_tokens=12), dict(reasoning_tokens=3), dict(cache_write_tokens=1),
                       dict(usage_source="cumulative")):
            self.call([dict(row, **change)], ok=False)

    def test_counters(self):
        rows = [{"event_id": str(i), "run_id": "run", "request_id": "q", "session_id": "s",
                     "turn_id": str(i), "role": "build", "usage_source": "cumulative", "total_tokens": t}
                for i, t in enumerate([20, 35, 1, 5])]
        rows += [rows[-1], dict(rows[-1], event_id="copy")]
        summary = self.call(rows)
        self.assertEqual(summary["known_tokens"], 19)
        self.assertIsNone(summary["tokens_per_accepted"])
        self.assertIsNone(self.call(rows + [dict(rows[-1], result="accepted", event_id="end",
                                                turn_id=None, total_tokens=None)])["tokens_per_accepted"])

    def test_summary(self):
        rows = [{"event_id": str(i), "run_id": "run", "request_id": q, "session_id": "s",
                     "turn_id": str(i), "role": "build", "usage_source": "turn", "total_tokens": t,
                     "wall_ms": ms, "result": r} for i, (q, t, ms, r) in enumerate([
                         ("q", 10, 6, "fail"), ("q", 20, 15, "accepted"), ("other", 0, 5, "blocked")])]
        out = self.call(rows)
        self.assertEqual(out["tokens_per_accepted"], 30)
        self.assertEqual(out["ms_per_accepted"], 20)
        self.assertEqual(out["first_pass_rate"], 0)
        self.assertIsNone(self.call([dict(rows[1], total_tokens=None)])["tokens_per_accepted"])
        self.assertEqual(self.call([dict(rows[1], total_tokens=0)])["tokens_per_accepted"], 0)
        self.assertNotIn("private", self.call([dict(rows[0], prompt="private")], "event", False))

    def test_baseline_and_duplicate_conflict(self):
        start = {"event_id": "a", "run_id": "r", "request_id": "q", "session_id": "s",
                 "kind": "baseline", "usage_source": "cumulative", "total_tokens": 100}
        turn = dict(start, kind="turn", turn_id="t", total_tokens=140, reasoning_tokens=8,
                    event_id="b", result="accepted", wall_ms=0, role="conductor")
        sample = self.call([start, turn, turn])
        self.assertEqual(sample["tokens_per_accepted"], 40)
        self.assertEqual(sample["conductor_share"], 1)
        self.assertEqual(sample["ms_per_accepted"], 0)
        self.call([turn, dict(turn, total_tokens=160)], ok=False)

    def test_policy8_models_and_roles(self):
        rows = [
            {"event_id": "p8-1", "run_id": "r8", "request_id": "q8", "session_id": "s-exp", "turn_id": "t1",
             "role": "explore", "provider": "antigravity", "usage_source": "turn", "total_tokens": 50,
             "observed": {"model": "gemini-4-hydrogen", "effort": "high"}},
            {"event_id": "p8-2", "run_id": "r8", "request_id": "q8", "session_id": "s-rev", "turn_id": "t2",
             "role": "review", "provider": "antigravity", "usage_source": "turn", "total_tokens": 70,
             "observed": {"model": "gemini-4-neon", "effort": "high"}, "wall_ms": 500, "result": "accepted"},
            {"event_id": "p8-3", "run_id": "r8", "request_id": "q8", "session_id": "s-cap", "turn_id": "t3",
             "role": "capture", "provider": "codex", "usage_source": "turn", "total_tokens": 30,
             "observed": {"model": "gpt-6.1-terra", "effort": "medium"}},
        ]
        out = self.call(rows)
        self.assertEqual(out["known_tokens"], 150)
        self.assertEqual(out["tokens_per_accepted"], 150)
