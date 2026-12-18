import sys, json, unittest
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
P = str(Path(__file__).resolve().parents[5] / "tests/test_policy8.py")
s = spec_from_file_location("tp8", P); T = module_from_spec(s); s.loader.exec_module(T)
FLOW, git = T.FLOW, T.git

class R(T.Policy8Base):
    def test_R1_hold_agy_writer_new_run_without_continues(self):
        run1 = self.init("--profile", "economy", "--agy-approval", "agy-ok", scope=("src/app.py",))
        self.small(run1)
        dec = self.decide(run1, "build", "--scope", "src/app.py")
        print("R1 writer", dec["selected"]["model"])
        self.start_worker(run1, dec, "s-h", scope=["src/app.py"], model_verified_evidence="mv-h")
        (self.repo / "src/app.py").write_text("print('hydrogen')\n")
        self.observe(run1, "release", result="PASS", session="s-h", dispatch="d-s-h", evidence="done-h")
        self.run_flow("candidate", "--run", run1); self.run_flow("checks", "--run", run1)
        # reviewers unavailable after write -> HOLD (conductor astra blocked too)
        self.observe(run1, "quota_block", quota_scope="model", model="claude-sonnet-5-5", reason="usage_limit_reached", evidence="q1")
        self.observe(run1, "quota_block", quota_scope="model", model="gpt-6.3-astra", reason="usage_limit_reached", evidence="q2")
        print("R1 run1 next:", self.run_flow("next", "--run", run1)["state"])
        # new Run without --continues, uncommitted Hydrogen change in tree
        run2 = self.init(scope=("src",))
        _, st2 = FLOW.load_run(run2, self.repo)
        print("R1 run2 created; inherited_writers=", st2["inherited_writers"], "origin_dirty=", st2["origin_dirty"])
        self.small(run2)
        d2 = self.decide(run2, "build", "--scope", "src/other.py")
        self.start_worker(run2, d2, "s-sol", scope=["src/other.py"])
        (self.repo / "src/other.py").write_text("print('sol')\n")
        self.observe(run2, "release", result="PASS", session="s-sol", dispatch="d-s-sol", evidence="done-s")
        c = self.run_flow("candidate", "--run", run2)
        self.run_flow("checks", "--run", run2)
        acc = self.run_flow("accept", "--run", run2)
        print("R1 run2 files", c["files"], "accepted", acc["accepted"], "app.py=", (self.repo/"src/app.py").read_text().strip())

    def test_R1b_commit_then_new_run(self):
        run1 = self.init("--profile", "economy", "--agy-approval", "agy-ok", scope=("src/app.py",))
        self.small(run1)
        dec = self.decide(run1, "build", "--scope", "src/app.py")
        self.start_worker(run1, dec, "s-h", scope=["src/app.py"], model_verified_evidence="mv-h")
        (self.repo / "src/app.py").write_text("print('hydrogen')\n")
        self.observe(run1, "release", result="PASS", session="s-h", dispatch="d-s-h", evidence="done-h")
        git(self.repo, "commit", "-qam", "wip")
        run2 = self.init(scope=("src",))
        print("R1b new run without --continues after commit OK:", run2)

    def test_R2_overlapping_pending_intents(self):
        run = self.init()
        self.triage(run, feature=True)
        d1 = self.decide(run, "build", "--scope", "src")
        d2 = self.decide(run, "build", "--scope", "src/app.py")
        d3 = self.decide(run, "build", "--scope", "src", "--scope-id", "x1", expect=None) if False else None
        print("R2 two pending build intents:", d1["logical_task"], d2["logical_task"], d1["launch_state"], d2["launch_state"])
        # start d2 while d1's start response is unknown
        self.start_worker(run, d2, "s-2", scope=["src/app.py"])
        print("R2 second writer started while first intent pending")

    def test_R3_scope_id_resets_recovery(self):
        run = self.init()
        self.triage(run, feature=True)
        ids = []
        for i in range(4):
            d = self.decide(run, "build", "--scope", "src", "--scope-id", f"sid{i}")
            ids.append((d["selected"]["model"], d["recovery_count"], d["recovery_attempt"]))
            self.observe(run, "denied", decision_id=d["decision_id"], denied_dispatch=f"dd{i}", exited=True, reason="usage_limit_reached", evidence=f"e{i}")
        print("R3 four launches after denials:", ids)

    def test_R4_same_model_after_denial(self):
        run = self.init("--profile", "economy", "--agy-approval", "agy-ok", scope=("src/app.py",))
        self.small(run)
        d1 = self.decide(run, "build", "--scope", "src/app.py")
        self.observe(run, "denied", decision_id=d1["decision_id"], denied_dispatch="dh", exited=True, reason="model_unavailable", evidence="e1")
        d2 = self.decide(run, "build", "--scope", "src/app.py")
        print("R4 after denial of", d1["selected"]["model"], "recovery selects", d2["selected"]["model"], d2["recovery_attempt"])

if __name__ == "__main__":
    unittest.main(verbosity=1)
