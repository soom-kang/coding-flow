import os, sys, json, shutil, unittest
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from unittest.mock import patch
P = str(Path(__file__).resolve().parents[5] / "tests/test_policy8.py")
s = spec_from_file_location("tp8", P); T = module_from_spec(s); s.loader.exec_module(T)
FLOW, git = T.FLOW, T.git


def code_of(fn):
    try:
        fn(); return "OK"
    except AssertionError as e:
        return "REJECT " + str(e)[-150:]


class Probe(T.Policy8Base):
    def test_T1_start_scope_differs_from_decision(self):
        run = self.init()
        self.triage(run, feature=True, write_scopes=2)
        d1 = self.decide(run, "build", "--scope", "src/app.py")
        self.observe(run, "denied", decision_id=d1["decision_id"], denied_dispatch="dd1",
                     exited=True, reason="worker_crashed", evidence="e1")
        d2 = self.decide(run, "build", "--scope", "src/other.py")
        print("T1 decision for other.py model", d2["selected"]["model"], "ltask", d2["logical_task"])
        r = code_of(lambda: self.start_worker(run, d2, "s-x", scope=["src/app.py"]))
        print("T1 start decision(other.py) with scope app.py:", r)

    def test_T2_ext_root_then_env_unset(self):
        ext = Path(self.tmp.name).resolve() / "ext"; ext.mkdir(mode=0o700)
        with patch.dict(os.environ, CODING_FLOW_EVIDENCE_ROOT=str(ext)):
            run1 = self.init("--profile", "economy", "--agy-approval", "agy-ok", scope=("src/app.py",))
            self.small(run1)
            dec = self.decide(run1, "build", "--scope", "src/app.py")
            self.start_worker(run1, dec, "s-h", scope=["src/app.py"], model_verified_evidence="mv-h")
            (self.repo / "src/app.py").write_text("print('h')\n")
            self.observe(run1, "release", result="PASS", session="s-h", dispatch="d-s-h", evidence="done")
            print("T2 writer", dec["selected"]["model"])
        r = code_of(lambda: self.init(scope=("src",)))
        print("T2 init without ext root env after AGY write under ext root:", r)

    def test_T3_pending_intent_with_request_other_worktree(self):
        run = self.init("--profile", "economy", "--agy-approval", "agy-ok", scope=("src/app.py",))
        self.small(run)
        dec = self.decide(run, "build", "--scope", "src/app.py")
        self.observe(run, "launch_request", decision_id=dec["decision_id"], request="req-1")
        print("T3 writer", dec["selected"]["model"])
        wt = Path(self.tmp.name) / "wt-t3"
        git(self.repo, "worktree", "add", "-q", str(wt), "-b", "t3")
        r = code_of(lambda: self.init(scope=("src",), repo=wt))
        print("T3 init other worktree while AGY build request sent (no start observed):", r)

    def test_T4_corrupt_run_of_pruned_worktree_ext(self):
        ext = Path(self.tmp.name).resolve() / "ext4"; ext.mkdir(mode=0o700)
        wt = Path(self.tmp.name) / "wt-t4"
        git(self.repo, "worktree", "add", "-q", str(wt), "-b", "t4")
        with patch.dict(os.environ, CODING_FLOW_EVIDENCE_ROOT=str(ext)):
            run = self.init(scope=("src",), repo=wt)
            path, _ = FLOW.load_run(run, wt)
            path.write_text("{bad")
            r0 = code_of(lambda: self.init(scope=("src",), expect=0))
            print("T4a corrupt run in live sibling worktree:", r0)
            shutil.rmtree(wt); git(self.repo, "worktree", "prune")
            r = code_of(lambda: self.init(scope=("src",)))
            print("T4b corrupt run of pruned worktree:", r)

    def test_T5_fix_writer_denied(self):
        run = self.init("--agy-approval", "agy-ok")
        self.triage(run, feature=True)
        d1 = self.decide(run, "build", "--scope", "src")
        self.start_worker(run, d1, "s-w", dispatch="d-w", scope=["src"])
        (self.repo / "src/app.py").write_text("print('v1')\n")
        self.observe(run, "release", result="PASS", session="s-w", dispatch="d-w", evidence="b1")
        fp = self.run_flow("candidate", "--run", run)["fingerprint"]
        self.run_flow("checks", "--run", run)
        dr = self.decide(run, "review", "--fingerprint", fp)
        mv = {"model_verified_evidence": "mv"} if dr["selected"]["agent"] == "antigravity" else {}
        self.start_worker(run, dr, "s-r", fingerprint=fp, **mv)
        self.run_flow("verdict", "--run", run, "--reviewer", "primary", "--verdict", "FAIL",
                      "--dispatch", "d-s-r", "--session", "s-r", "--fingerprint", fp, "--evidence", "f1")
        self.observe(run, "fix")
        df = self.decide(run, "build", "--scope", "src")
        self.observe(run, "denied", decision_id=df["decision_id"], denied_dispatch="d-w",
                     exited=True, reason="worker_crashed", evidence="e2")
        r = code_of(lambda: self.decide(run, "build", "--scope", "src"))
        print("T5 decide after fix writer denied (first denial in task):", r)
        _, st = FLOW.load_run(run, self.repo)
        print("T5 recovery_counts", st.get("recovery_counts"), "hold", st.get("hold_reason"))

    def test_T6_old_state_missing_fields(self):
        run = self.init(); self.small(run)
        d = self.decide(run, "build", "--scope", "src")
        self.start_worker(run, d, "s-a", scope=["src"])
        (self.repo / "src/app.py").write_text("print('x')\n")
        self.observe(run, "release", result="PASS", session="s-a", dispatch="d-s-a", evidence="b")
        self.run_flow("candidate", "--run", run); self.run_flow("checks", "--run", run)
        self.run_flow("accept", "--run", run)
        path, st = FLOW.load_run(run, self.repo)
        for k in ("accepted_fingerprint", "scope_bindings", "recovery_counts"):
            st.pop(k, None)
        st["baseline"].pop("common_dir", None)
        path.write_text(json.dumps(st))
        git(self.repo, "commit", "-qam", "acc")
        r = code_of(lambda: self.init())
        print("T6 init after accepted old-format run:", r)


if __name__ == "__main__":
    unittest.main(verbosity=0)
