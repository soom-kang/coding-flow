import concurrent.futures
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "skills/coding-flow-for-work/scripts/web_gate.py"
SHA = "a" * 64
URL = "https://gemini.google.com/app/trial"


class WebGateTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.packet = self.root / "packet"
        self.packet.write_text("Review touching intervals.")
        self.directory = Path(self.prepare().stdout.strip())
        self.meta = json.loads((self.directory / "request.json").read_text())
        self.reply = self.root / "reply"
        self.reply.write_text(f"{self.meta['review_id']} {SHA}\nPASS\nNo blockers")

    def cli(self, *args, ok=True):
        result = subprocess.run([sys.executable, "-B", SCRIPT, *map(str, args)],
                                capture_output=True, text=True)
        if ok:
            self.assertEqual(result.returncode, 0, result.stderr)
        return result

    def prepare(self, stage="design"):
        return self.cli("prepare", self.root, "run-A", stage, SHA, self.packet)

    def record(self, url=URL, ok=True):
        return self.cli("record", self.directory, self.reply, url, "Neon High", ok=ok)

    def test_bound_idempotent_receipt(self):
        self.assertEqual(self.prepare().stdout.strip(), str(self.directory))
        self.assertNotEqual(self.prepare("code").stdout.strip(), str(self.directory))
        self.cli("claim", self.directory)
        self.assertEqual(self.record().stdout, self.record().stdout)
        self.assertEqual(json.loads((self.directory / "receipt.json").read_text())["verdict"], "PASS")

    def test_parallel_duplicate_claim(self):
        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            results = list(pool.map(lambda _: self.cli("claim", self.directory, ok=False), range(2)))
        self.assertEqual(sorted(r.returncode for r in results), [0, 1])

    def test_fresh_conversation_for_code(self):
        self.cli("claim", self.directory)
        self.record()
        self.directory = Path(self.prepare("code").stdout.strip())
        new = json.loads((self.directory / "request.json").read_text())
        self.reply.write_text(f"{new['review_id']} {SHA}\nPASS\nAdjacent ranges merge.")
        self.cli("claim", self.directory)
        self.assertNotEqual(self.record("https://gemini.google.com/u/2/app/trial/", ok=False).returncode, 0)
        self.record("https://gemini.google.com/app/separate")

    def test_reject_stale_unclaimed_and_unbound_data(self):
        self.assertNotEqual(self.record(ok=False).returncode, 0)
        self.cli("claim", self.directory)
        self.assertNotEqual(self.record("https://example.org/app/trial", ok=False).returncode, 0)
        self.reply.write_text("PASS for another candidate")
        self.assertNotEqual(self.record(ok=False).returncode, 0)
        self.assertFalse((self.directory / "receipt.json").exists())

    def test_immutable_request_and_receipt(self):
        self.cli("claim", self.directory)
        self.record()
        self.reply.write_text(self.reply.read_text().replace("PASS", "FIX_REQUIRED"))
        self.assertNotEqual(self.record(ok=False).returncode, 0)
        (self.directory / "request.txt").write_text("Changed")
        self.assertNotEqual(self.record(ok=False).returncode, 0)

    def test_service_error_is_not_a_review(self):
        self.cli("claim", self.directory)
        self.reply.write_text("Content could not be generated. Please try again. (1211)")
        self.assertNotEqual(self.record(ok=False).returncode, 0)
        self.assertFalse((self.directory / "receipt.json").exists())

    def test_material_change_has_new_id(self):
        original = self.directory
        self.packet.write_text("Review disjoint intervals as well.")
        new = Path(self.prepare().stdout.strip())
        self.assertNotEqual(original, new)
        self.assertNotEqual((original / "request.txt").read_bytes(),
                            (new / "request.txt").read_bytes())

    def test_saved_heading_or_bare_verdict_is_not_a_review(self):
        self.cli("claim", self.directory)
        for text in ("Gemini의 응답",
                     f"Review ID {self.meta['review_id']}\nSnapshot {SHA}\nVerdict: PASS"):
            with self.subTest(text=text):
                self.reply.write_text(text)
                self.assertNotEqual(self.record(ok=False).returncode, 0)
        self.assertFalse((self.directory / "receipt.json").exists())

    def test_design_to_code_with_separate_snapshots_and_answers(self):
        # Local replay only. The synthetic responses must never enter an Orca Run.
        self.cli("claim", self.directory)
        self.record()
        design_reply = self.reply.read_text()
        original = self.directory
        code = "def merge_ranges(spans):\n    return sorted(spans)\n"
        code_sha = hashlib.sha256(code.encode()).hexdigest()
        self.packet.write_text("Merge adjacent intervals. Review this implementation:\n" + code)
        self.directory = Path(self.cli("prepare", self.root, "run-A", "code",
                                       code_sha, self.packet).stdout.strip())
        code_meta = json.loads((self.directory / "request.json").read_text())
        self.cli("claim", self.directory)
        self.reply.write_text(design_reply)
        code_url = "https://gemini.google.com/app/local-code-fixture"
        self.assertNotEqual(self.record(code_url, ok=False).returncode, 0)
        self.reply.write_text(f"{code_meta['review_id']} {code_sha}\nFIX_REQUIRED\n"
                              "[(1, 2), (2, 3)] must merge into [(1, 3)].")
        self.record(code_url)
        design = json.loads((original / "receipt.json").read_text())
        review = json.loads((self.directory / "receipt.json").read_text())
        self.assertEqual((design["stage"], design["verdict"]), ("design", "PASS"))
        self.assertEqual((review["stage"], review["verdict"], review["snapshot"]),
                         ("code", "FIX_REQUIRED", code_sha))

    def test_frontend_requires_a_bound_patch_and_uses_a_separate_conversation(self):
        self.cli("claim", self.directory)
        self.record()
        self.directory = Path(self.prepare("frontend").stdout.strip())
        meta = json.loads((self.directory / "request.json").read_text())
        self.cli("claim", self.directory)
        head = f"Review ID {meta['review_id']}\nSnapshot {SHA}\n"
        self.reply.write_text(head + "PASS\nLooks good.")
        self.assertNotEqual(self.record("https://gemini.google.com/app/frontend", ok=False).returncode, 0)
        fence = chr(96) * 3
        patch = "--- a/app.js\n+++ b/app.js\n@@ -1 +1 @@\n-  return null;\n+  return 1;\n"
        self.reply.write_text(head + f"Verdict: READY\n{fence}diff\n{patch}{fence}\n")
        self.assertNotEqual(self.record(ok=False).returncode, 0)
        self.record("https://gemini.google.com/app/frontend")
        receipt = json.loads((self.directory / "receipt.json").read_text())
        self.assertEqual((receipt["stage"], receipt["verdict"], receipt["patch"]),
                         ("frontend", "READY", patch))

    def test_frontend_can_report_missing_input_without_a_patch(self):
        self.directory = Path(self.prepare("frontend").stdout.strip())
        meta = json.loads((self.directory / "request.json").read_text())
        self.cli("claim", self.directory)
        head = f"Review ID {meta['review_id']}\nSnapshot {SHA}\nINSUFFICIENT_EVIDENCE\n"
        self.reply.write_text(head)
        self.assertNotEqual(self.record(ok=False).returncode, 0)
        self.reply.write_text(head + "Provide the current counter handler.")
        self.record()
        receipt = json.loads((self.directory / "receipt.json").read_text())
        self.assertNotIn("patch", receipt)


if __name__ == "__main__":
    unittest.main()
