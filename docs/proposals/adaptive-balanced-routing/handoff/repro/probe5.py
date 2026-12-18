import os, sys, shutil, tempfile, unittest
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from unittest.mock import patch
REPO = Path(__file__).resolve().parents[5]
s = spec_from_file_location("tp8", str(REPO / "tests/test_policy8.py")); T = module_from_spec(s); s.loader.exec_module(T)
FLOW, git = T.FLOW, T.git
SCRATCH = Path(tempfile.mkdtemp(prefix="cf-probe-"))

def code_of(fn):
    try:
        r = fn(); return "OK " + str(r)[:60]
    except AssertionError as e:
        return "REJECT " + str(e)[-140:]

class P(T.Policy8Base):
    def test_M4_tmpdir_variant(self):
        ext = Path(self.tmp.name).resolve() / "ext"; ext.mkdir(mode=0o700)
        ta = SCRATCH / "tA5"; tb = SCRATCH / "tB5"
        for d in (ta, tb):
            shutil.rmtree(d, ignore_errors=True); d.mkdir(mode=0o700)
        wt = Path(self.tmp.name) / "wt"
        git(self.repo, "worktree", "add", "-q", str(wt), "-b", "b5")
        old = tempfile.tempdir
        try:
            with patch.dict(os.environ, CODING_FLOW_EVIDENCE_ROOT=str(ext)):
                tempfile.tempdir = str(ta)
                run = self.init(scope=("src",), repo=wt)
                path, _ = FLOW.load_run(run, wt)
                path.write_text("{bad")
                shutil.rmtree(wt); git(self.repo, "worktree", "prune")
                print("M4 same TMPDIR:", code_of(lambda: self.init(scope=("src",), expect=2)["error"][:60]))
                tempfile.tempdir = str(tb)
                print("M4 different TMPDIR (expect HOLD):", code_of(lambda: self.init(scope=("src",))))
        finally:
            tempfile.tempdir = old
            shutil.rmtree(ta, ignore_errors=True); shutil.rmtree(tb, ignore_errors=True)

if __name__ == "__main__":
    unittest.main(verbosity=0)
