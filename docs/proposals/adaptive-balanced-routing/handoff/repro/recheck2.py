import unittest
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
P = str(Path(__file__).resolve().parents[5] / "tests/test_policy8.py")
s = spec_from_file_location("tp8", P); T = module_from_spec(s); s.loader.exec_module(T)
FLOW, git = T.FLOW, T.git
class C(T.Policy8Base):
    def test_A2_build_recovery_then_fix(self):
        run = self.init("--agy-approval", "agy-ok")
        self.triage(run, feature=True)
        d1 = self.decide(run, "build", "--scope", "src")
        print("A2 writer1", d1["selected"]["model"])
        self.observe(run, "denied", decision_id=d1["decision_id"], denied_dispatch="dd1", exited=True, reason="worker_crashed", evidence="e1")
        d2 = self.decide(run, "build", "--scope", "src")
        print("A2 recovery writer", d2["selected"]["model"], d2["recovery_count"])
        self.start_worker(run, d2, "s-w", scope=["src"])
        (self.repo / "src/app.py").write_text("print('v1')\n")
        self.observe(run, "release", result="PASS", session="s-w", dispatch="d-s-w", evidence="b1")
        fp = self.run_flow("candidate", "--run", run)["fingerprint"]
        self.run_flow("checks", "--run", run)
        dr = self.decide(run, "review", "--fingerprint", fp)
        mv = {"model_verified_evidence": "mv"} if dr["selected"]["agent"] == "antigravity" else {}
        self.start_worker(run, dr, "s-rev", fingerprint=fp, **mv)
        self.run_flow("verdict", "--run", run, "--reviewer", "primary", "--verdict", "FAIL",
                      "--dispatch", "d-s-rev", "--session", "s-rev", "--fingerprint", fp, "--evidence", "f1")
        self.observe(run, "fix")
        try:
            df = self.decide(run, "build", "--scope", "src")
            print("A2 fix decide OK", df["selected"]["model"], df.get("required_dispatch"))
        except AssertionError as e:
            print("A2 fix decide FAILED:", str(e)[-120:])
    def test_G_disjoint_parallel_children(self):
        run = self.init()
        self.triage(run, feature=True, write_scopes=2)
        try:
            a = self.decide(run, "build", "--scope", "src/app.py")
            b = self.decide(run, "build", "--scope", "src/other.py")
            print("G two disjoint pending OK", a["logical_task"] != b["logical_task"])
        except AssertionError as e:
            print("G FAILED", str(e)[-140:])
if __name__ == "__main__":
    unittest.main(verbosity=1)
