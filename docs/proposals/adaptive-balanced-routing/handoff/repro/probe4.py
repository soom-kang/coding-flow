import os, sys, json, shutil, tempfile, subprocess, unittest
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[5]
s = spec_from_file_location("tp8", str(REPO / "tests/test_policy8.py")); T = module_from_spec(s); s.loader.exec_module(T)
FLOW, git = T.FLOW, T.git
SCRATCH = Path(tempfile.mkdtemp(prefix="cf-probe-"))


def code_of(fn):
    try:
        r = fn(); return "OK " + (str(r)[:80] if r is not None else "")
    except AssertionError as e:
        return "REJECT " + str(e)[-170:]


class P(T.Policy8Base):
    def _write_and_release(self, run, scope="src", session="s-w", repo=None):
        repo = repo or self.repo
        self.triage(run, feature=True, repo=repo)
        d = self.decide(run, "build", "--scope", scope, repo=repo)
        self.start_worker(run, d, session, scope=[scope], repo=repo)
        (repo / "src/app.py").write_text(f"print('{session}')\n")
        self.observe(run, "release", result="PASS", session=session, dispatch="d-" + session,
                     evidence="ev-" + session, repo=repo)
        return d

    def test_S1_stale_index_lock_orphans_parent(self):
        run1 = self.init()
        self._write_and_release(run1)
        print("S1 baseline new init w/o continues:", code_of(lambda: self.init(expect=0)))
        common = Path(FLOW._git_common_dir(self.repo))
        lock = common / "coding-flow" / "run-index.lock"
        lock.touch()  # stale lock (e.g. killed process)
        r = code_of(lambda: self.init("--continues", run1, "--continue-approval", "ap1"))
        print("S1 continue with stale index lock:", r)
        _, st1 = FLOW.load_run(run1, self.repo)
        print("S1 parent continued_by after failed child init:", st1.get("continued_by"))
        child = st1.get("continued_by")
        if child:
            print("S1 child evidence exists:", (Path(st1["evidence_dir"]).parent / child).exists())
        lock.unlink()
        print("S1 new init WITHOUT --continues after lock cleared:", code_of(lambda: self.init()))
        print("S1 retry --continues:", code_of(lambda: self.init("--continues", run1, "--continue-approval", "ap2")))

    def test_S2_tmpdir_differs_ext_index_missed(self):
        ext = Path(self.tmp.name).resolve() / "ext"; ext.mkdir(mode=0o700)
        ta = SCRATCH / "tmpA"; tb = SCRATCH / "tmpB"
        for d in (ta, tb):
            shutil.rmtree(d, ignore_errors=True); d.mkdir(mode=0o700)
        old = tempfile.tempdir
        try:
            tempfile.tempdir = str(ta)
            with patch.dict(os.environ, CODING_FLOW_EVIDENCE_ROOT=str(ext)):
                run1 = self.init()
                self._write_and_release(run1)
            print("S2 ext index files under tmpA:", sorted(p.name for p in (ta).rglob("*.json")))
            print("S2 git-common index exists:", (Path(FLOW._git_common_dir(self.repo)) / "coding-flow/run-index.json").exists())
            print("S2 same TMPDIR, root unset:", code_of(lambda: self.init()))
            tempfile.tempdir = str(tb)
            print("S2 different TMPDIR, root unset:", code_of(lambda: self.init()))
        finally:
            tempfile.tempdir = old
            shutil.rmtree(ta, ignore_errors=True); shutil.rmtree(tb, ignore_errors=True)

    def test_S3_deleted_evidence_permanent_hold(self):
        run1 = self.init()  # no writes at all
        path, st = FLOW.load_run(run1, self.repo)
        shutil.rmtree(path.parent)
        print("S3 init after evidence of never-written Run deleted:", code_of(lambda: self.init()))
        # accepted Run whose ext evidence root was cleaned up
        repo2 = self._new_repo("r-s3b")
        ext = Path(self.tmp.name).resolve() / "ext-s3"; ext.mkdir(mode=0o700)
        with patch.dict(os.environ, CODING_FLOW_EVIDENCE_ROOT=str(ext)):
            r = self.init(repo=repo2)
            self.small(r, ) if False else None
        shutil.rmtree(ext)
        print("S3 init (root unset) after ext evidence root removed:", code_of(lambda: self.init(repo=repo2)))

    def test_S4_moved_repo(self):
        repo2 = self._new_repo("r-s4")
        self.init(repo=repo2)
        moved = Path(self.tmp.name) / "r-s4-moved"
        repo2.rename(moved)
        self._extra_repos.append(moved)
        print("S4 init in moved repo (no unresolved Runs):", code_of(lambda: self.init(repo=moved)))

    def test_S5_parallel_children_same_workspace(self):
        run = self.init()
        self.triage(run, feature=True, write_scopes=2)
        da = self.decide(run, "build", "--scope", "src/app.py")
        self.start_worker(run, da, "s-a", scope=["src/app.py"], child="ch-a")
        db = self.decide(run, "build", "--scope", "src/other.py")
        print("S5 start child b:", code_of(lambda: self.start_worker(run, db, "s-b", scope=["src/other.py"], child="ch-b")))
        (self.repo / "src/app.py").write_text("print('A')\n")
        (self.repo / "src/other.py").write_text("print('B')\n")
        print("S5 release child a:", code_of(lambda: self.observe(run, "release", result="PASS", session="s-a", dispatch="d-s-a", evidence="ev-a")))

    def test_S6_concurrent_init(self):
        repo2 = self._new_repo("r-s6")
        env = dict(os.environ)
        cmd = [sys.executable, "-B", str(REPO / "skills/coding-flow/scripts/flow.py"), "--coordinator", "owner",
               "--repo", str(repo2), "init", "--objective", "x", "--owner", "owner", "--scope", "src",
               "--check", "true"]
        procs = [subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env) for _ in range(8)]
        outs = [(p.wait(), p.stdout.read().decode(), p.stderr.read().decode()) for p in procs]
        ok = [json.loads(o)["run"] for c, o, e in outs if c == 0]
        errs = [e.strip()[:100] for c, o, e in outs if c != 0]
        idx = Path(FLOW._git_common_dir(repo2)) / "coding-flow/run-index.json"
        data = json.loads(idx.read_text())
        runs_dirs = sorted(p.name for p in (Path(FLOW._git_common_dir(repo2)) / "coding-flow/runs").iterdir())
        print("S6 ok", len(ok), "errs", errs, "indexed", len(data["runs"]), "missing", sorted(set(ok) - set(data["runs"])), "dirs", len(runs_dirs))

    def test_S7_policy7_style_run_and_missing_fields(self):
        run1 = self.init()
        self._write_and_release(run1)
        path, st = FLOW.load_run(run1, self.repo)
        for k in ("decisions", "candidates", "epoch", "inherited_writers"):
            st.pop(k, None)
        path.write_text(json.dumps(st))
        print("S7 init with run.json lacking fields:", code_of(lambda: self.init()))


if __name__ == "__main__":
    unittest.main(verbosity=0)
