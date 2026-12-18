import os, sys, json, tempfile, unittest
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from pathlib import Path
P = str(Path(__file__).resolve().parents[5] / "tests/test_policy8.py")
s = spec_from_file_location("tp8", P); T = module_from_spec(s); s.loader.exec_module(T)
FLOW, git = T.FLOW, T.git

class C(T.Policy8Base):
    def _build_release(self, run, dec, sess, text, **kw):
        self.start_worker(run, dec, sess, scope=dec["scope"], **kw)
        (self.repo / "src/app.py").write_text(text)
        self.observe(run, "release", result="PASS", session=sess, dispatch=f"d-{sess}", evidence="b-"+sess)

    def test_A_fix_round_after_recovery(self):
        run = self.init("--profile", "economy", "--agy-approval", "agy-ok", scope=("src/app.py",))
        self.small(run)
        d1 = self.decide(run, "build", "--scope", "src/app.py")
        self.observe(run, "denied", decision_id=d1["decision_id"], denied_dispatch="dh", exited=True, reason="model_unavailable", evidence="e1")
        d2 = self.decide(run, "build", "--scope", "src/app.py")
        print("A recovery writer", d2["selected"]["model"])
        self._build_release(run, d2, "s-sol", "print('sol')\n")
        fp = self.run_flow("candidate", "--run", run)["fingerprint"]
        self.run_flow("checks", "--run", run)
        dr = self.decide(run, "review", "--fingerprint", fp)
        print("A reviewer", dr["selected"]["model"])
        mv = {"model_verified_evidence": "mv"} if dr["selected"]["agent"] == "antigravity" else {}
        self.start_worker(run, dr, "s-rev", fingerprint=fp, **mv)
        self.run_flow("verdict", "--run", run, "--reviewer", "primary", "--verdict", "FAIL",
                      "--dispatch", "d-s-rev", "--session", "s-rev", "--fingerprint", fp, "--evidence", "f1")
        self.observe(run, "fix")
        r = self.decide(run, "build", "--scope", "src/app.py", expect=None) if False else None
        out = None
        try:
            out = self.decide(run, "build", "--scope", "src/app.py")
            print("A fix decide OK", out["selected"]["model"], out.get("required_dispatch"))
        except AssertionError as e:
            print("A fix decide FAILED:", str(e)[-160:])

    def test_B_review_recovery_then_rereview(self):
        run = self.init("--agy-approval", "agy-ok")
        self.triage(run, feature=True)
        db = self.decide(run, "build", "--scope", "src")
        self._build_release(run, db, "s-w", "print('v1')\n")
        fp = self.run_flow("candidate", "--run", run)["fingerprint"]
        self.run_flow("checks", "--run", run)
        dr = self.decide(run, "review", "--fingerprint", fp)
        print("B reviewer1", dr["selected"]["model"])
        self.observe(run, "denied", decision_id=dr["decision_id"], denied_dispatch="drv", exited=True, reason="model_unavailable", evidence="e1")
        dr2 = self.decide(run, "review", "--fingerprint", fp)
        print("B reviewer2", dr2["selected"]["model"], dr2["recovery_count"])
        mv = {"model_verified_evidence": "mv"} if dr2["selected"]["agent"] == "antigravity" else {}
        self.start_worker(run, dr2, "s-rev2", fingerprint=fp, **mv)
        self.run_flow("verdict", "--run", run, "--reviewer", "primary", "--verdict", "FAIL",
                      "--dispatch", "d-s-rev2", "--session", "s-rev2", "--fingerprint", fp, "--evidence", "f1")
        self.observe(run, "fix")
        df = self.decide(run, "build", "--scope", "src")
        self.start_worker(run, df, "s-w", dispatch="d-s-w", scope=["src"])
        (self.repo / "src/app.py").write_text("print('v2')\n")
        self.observe(run, "release", result="PASS", session="s-w", dispatch="d-s-w", evidence="b2")
        fp2 = self.run_flow("candidate", "--run", run)["fingerprint"]
        self.run_flow("checks", "--run", run)
        try:
            d3 = self.decide(run, "review", "--fingerprint", fp2)
            print("B re-review decide OK", d3["selected"]["model"])
        except AssertionError as e:
            print("B re-review decide FAILED:", str(e)[-160:])

    def test_C_settle_intent_arbitrary_request(self):
        run = self.init(); self.small(run)
        dec = self.decide(run, "build", "--scope", "src")
        self.observe(run, "settle_intent", decision_id=dec["decision_id"], launch_state="not_launched",
                     request="never-seen-req", reconciled_result="no_dispatch_created", worker_present=False, evidence="x")
        print("C settle_intent with never-recorded request id accepted")

    def test_D_accepted_run_does_not_block(self):
        run = self.init(); self.small(run)
        d = self.decide(run, "build", "--scope", "src")
        self._build_release(run, d, "s-a", "print('acc')\n")
        fp = self.run_flow("candidate", "--run", run)["fingerprint"]
        self.run_flow("checks", "--run", run)
        acc = self.run_flow("accept", "--run", run)
        print("D accepted", acc["accepted"])
        git(self.repo, "commit", "-qam", "accepted")
        r2 = self.init()
        print("D next run after accepted+commit OK", bool(r2))
        r3 = self.init()
        print("D third run OK", bool(r3))

    def test_E_in_progress_run_blocks_other_worktree(self):
        run = self.init(); self.small(run)
        d = self.decide(run, "build", "--scope", "src")
        self.start_worker(run, d, "s-a", scope=["src"])
        wt = Path(self.tmp.name) / "wt2"
        git(self.repo, "worktree", "add", "-q", str(wt), "-b", "other")
        res = self.init(repo=wt, expect=None) if False else None
        import io
        from contextlib import redirect_stdout, redirect_stderr
        o, e = io.StringIO(), io.StringIO()
        with redirect_stdout(o), redirect_stderr(e):
            code = FLOW.main(["--coordinator","owner","--repo",str(wt),"init","--objective","x","--owner","owner","--scope","src","--check","true"])
        print("E init in other worktree while run1 writer active (no writes yet):", code, e.getvalue().strip()[:160])

    def test_F_external_root_other_worktree(self):
        ext = Path(self.tmp.name) / "ext"; ext.mkdir(mode=0o700)
        os.environ["CODING_FLOW_EVIDENCE_ROOT"] = str(ext.resolve())
        try:
            run1 = self.init("--profile", "economy", "--agy-approval", "agy-ok", scope=("src/app.py",))
            self.small(run1)
            dec = self.decide(run1, "build", "--scope", "src/app.py")
            self.start_worker(run1, dec, "s-h", scope=["src/app.py"], model_verified_evidence="mv-h")
            (self.repo / "src/app.py").write_text("print('hydrogen')\n")
            self.observe(run1, "release", result="PASS", session="s-h", dispatch="d-s-h", evidence="done-h")
            git(self.repo, "commit", "-qam", "wip")
            self.init(scope=("src",), expect=2)
            print("F same repo blocked")
            wt = Path(self.tmp.name) / "wt3"
            git(self.repo, "worktree", "add", "-q", str(wt), "HEAD")
            import io
            from contextlib import redirect_stdout, redirect_stderr
            o, e = io.StringIO(), io.StringIO()
            with redirect_stdout(o), redirect_stderr(e):
                code = FLOW.main(["--coordinator","owner","--repo",str(wt),"init","--objective","x","--owner","owner","--scope","src","--check","true"])
            print("F ext-root other worktree with committed hydrogen change init exit:", code, (o.getvalue() or e.getvalue())[:120])
        finally:
            os.environ.pop("CODING_FLOW_EVIDENCE_ROOT", None)

if __name__ == "__main__":
    unittest.main(verbosity=1)
