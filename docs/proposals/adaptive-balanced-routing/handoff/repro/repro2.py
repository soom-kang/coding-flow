import unittest
from pathlib import Path
from importlib.util import module_from_spec, spec_from_file_location
P = str(Path(__file__).resolve().parents[5] / "tests/test_policy8.py")
s = spec_from_file_location("tp8", P); T = module_from_spec(s); s.loader.exec_module(T)
FLOW, git = T.FLOW, T.git
class R(T.Policy8Base):
    def test_R5_double_continue(self):
        run1 = self.init("--profile", "economy", "--agy-approval", "agy-ok", scope=("src/app.py",))
        self.small(run1)
        dec = self.decide(run1, "build", "--scope", "src/app.py")
        self.start_worker(run1, dec, "s-h", scope=["src/app.py"], model_verified_evidence="mv-h")
        (self.repo / "src/app.py").write_text("print('hp')\n")
        self.observe(run1, "partial_write", dispatch="d-s-h", session="s-h", evidence="ev-p", reason="usage_limit_reached", expect=2)
        r2 = self.init("--continues", run1, "--continue-approval", "c1", scope=("src",))
        r3 = self.init("--continues", run1, "--continue-approval", "c2", scope=("src",))
        print("R5 two children of one parent:", r2, r3)


if __name__ == "__main__":
    unittest.main(verbosity=1)
