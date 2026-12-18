"""Variant: older no-write Run B in the same worktree used directly (no --continues) after Run A's AGY write."""
import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from probe6 import T, FLOW, code_of


class R(T.Policy8Base):
    def test_R10_old_run_absorbs_agy_write(self):
        run_b = self.init(scope=("src/app.py",))
        run_a = self.init("--profile", "economy", "--agy-approval", "agy-ok", scope=("src/app.py",))
        self.small(run_a)
        dec = self.decide(run_a, "build", "--scope", "src/app.py")
        self.start_worker(run_a, dec, "s-h", scope=["src/app.py"], model_verified_evidence="mv-h")
        (self.repo / "src/app.py").write_text("print('AGY-UNREVIEWED')\n")
        self.observe(run_a, "release", result="PASS", session="s-h", dispatch="d-s-h", evidence="done-h")
        self.small(run_b)
        r = code_of(lambda: self.decide(run_b, "build", "--scope", "src/app.py"))
        print("R10 decide build in old Run B:", r[:100])
        if not r.startswith("OK"):
            return
        dc = FLOW.load_run(run_b, self.repo)[1]["decisions"]
        dc = list(dc.values())[-1]
        print("R10 B builder:", dc["selected"]["model"])
        self.start_worker(run_b, dc, "s-sol", scope=["src/app.py"])
        (self.repo / "src/app.py").write_text("print('AGY-UNREVIEWED')\nprint('sol')\n")
        print("R10 release:", code_of(lambda: self.observe(run_b, "release", result="PASS", session="s-sol", dispatch="d-s-sol", evidence="done-s"))[:120])
        print("R10 candidate:", code_of(lambda: self.run_flow("candidate", "--run", run_b))[:80])
        print("R10 checks:", code_of(lambda: self.run_flow("checks", "--run", run_b))[:40])
        acc = self.run_flow("accept", "--run", run_b); st = FLOW.load_run(run_b, self.repo)[1]
        print("R10 accepted:", acc.get("accepted"), "| verdicts:", len(st["verdicts"]), "| AGY line in diff:", "AGY-UNREVIEWED" in Path(st["candidates"][-1]["candidate_diff"]).read_text())


if __name__ == "__main__":
    unittest.main(verbosity=0)
