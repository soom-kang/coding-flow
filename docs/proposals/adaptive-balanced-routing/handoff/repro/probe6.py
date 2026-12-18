"""Recheck5 probes (throwaway repos, synthetic IDs). Run from coding-flow repo root."""
import json, os, shutil, subprocess, unittest
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[5]
s = spec_from_file_location("tp8", str(REPO / "tests/test_policy8.py")); T = module_from_spec(s); s.loader.exec_module(T)
FLOW, git = T.FLOW, T.git


def code_of(fn):
    try:
        r = fn(); return "OK " + (str(r)[:90] if r is not None else "")
    except AssertionError as e:
        return "REJECT " + str(e)[-200:].replace("\n", " ")


def idx(repo):
    p = Path(FLOW._git_common_dir(repo)) / "coding-flow/run-index.json"
    return {k: (v["status"], v.get("resolution", {}).get("preserved_check")) for k, v in json.loads(p.read_text())["runs"].items()}


class P(T.Policy8Base):
    def _write_and_release(self, run, scope="src", session="s-w", repo=None, text=None):
        repo = repo or self.repo
        self.triage(run, feature=True, repo=repo)
        d = self.decide(run, "build", "--scope", scope, repo=repo)
        self.start_worker(run, d, session, scope=[scope], repo=repo)
        (repo / "src/app.py").write_text(text or f"print('{session}')\n")
        self.observe(run, "release", result="PASS", session=session, dispatch="d-" + session,
                     evidence="ev-" + session, repo=repo)
        return d

    # P1: interrupted (KeyboardInterrupt/SIGTERM-like) init --continues leaves 'creating' orphan
    def test_P1_interrupted_continuation_orphan(self):
        run1 = self.init()
        self._write_and_release(run1)
        try:
            with patch.object(FLOW, "_copy_objects", side_effect=KeyboardInterrupt):
                self.init("--continues", run1, "--continue-approval", "ap1")
            print("P1 no interrupt?")
        except KeyboardInterrupt:
            print("P1 KeyboardInterrupt propagated (no rollback)")
        print("P1 index after interrupt:", idx(self.repo))
        _, st1 = FLOW.load_run(run1, self.repo)
        print("P1 parent continued_by:", st1.get("continued_by"))
        orphan = [k for k, v in idx(self.repo).items() if v[0] == "creating"]
        print("P1 init w/o continues:", code_of(lambda: self.init(expect=0)))
        print("P1 index-resolve orphan (workspace holds parent's preserved writes):",
              code_of(lambda: self.run_flow("index-resolve", "--run", orphan[0], "--resolve-approval", "r1")))
        run2 = None
        r = code_of(lambda: self.init("--continues", run1, "--continue-approval", "ap2"))
        print("P1 retry --continues:", r)
        print("P1 init w/o continues after retry:", code_of(lambda: self.init(expect=0)))
        # undocumented manual workaround: stash, resolve, pop
        git(self.repo, "stash", "-u")
        print("P1 index-resolve orphan after stash:",
              code_of(lambda: self.run_flow("index-resolve", "--run", orphan[0], "--resolve-approval", "r2")))
        git(self.repo, "stash", "pop")
        print("P1 index after workaround:", idx(self.repo))

    # P1b: interrupted plain init -> orphan resolvable if tree unchanged
    def test_P1b_interrupted_plain_init(self):
        repo = self._new_repo("r-p1b")
        try:
            with patch.object(FLOW, "index_id", side_effect=KeyboardInterrupt):
                self.init(repo=repo)
        except KeyboardInterrupt:
            pass
        orphan = [k for k, v in idx(repo).items() if v[0] == "creating"]
        print("P1b orphan:", orphan)
        print("P1b init:", code_of(lambda: self.init(repo=repo, expect=0)))
        print("P1b index-resolve:", code_of(lambda: self.run_flow("index-resolve", "--run", orphan[0], "--resolve-approval", "r3", repo=repo)))
        print("P1b init after resolve:", code_of(lambda: self.init(repo=repo)))

    # P2: moved repo (default storage) with unresolved writes
    def test_P2_moved_repo_with_unresolved_writes(self):
        repo = self._new_repo("r-p2")
        run = self.init(repo=repo)
        self._write_and_release(run, repo=repo, text="print('UNREVIEWED')\n")
        moved = Path(self.tmp.name) / "r-p2-moved"
        repo.rename(moved)
        self._extra_repos.append(moved)
        print("P2 init in moved repo:", code_of(lambda: self.init(repo=moved, expect=0)))
        print("P2 --continues in moved repo:", code_of(lambda: self.init("--continues", run, "--continue-approval", "c1", repo=moved)))
        print("P2 discard in moved repo:", code_of(lambda: self.observe(run, "discard", repo=moved, approval="d1")))
        print("P2 index-resolve in moved repo:", code_of(lambda: self.run_flow("index-resolve", "--run", run, "--resolve-approval", "r4", repo=moved)))
        print("P2 index:", idx(moved))
        res = code_of(lambda: self.init(repo=moved))
        print("P2 init after index-resolve:", res)
        print("P2 unreviewed text still in workspace:", (moved / "src/app.py").read_text().strip())

    # P5: --continues on an unrelated non-blocking Run absorbs another Run's AGY write
    def test_P5_continue_wrong_parent_absorbs_agy_write(self):
        run_b = self.init("--profile", "economy", "--agy-approval", "agy-ok", scope=("src/app.py",))  # no writes
        run_a = self.init("--profile", "economy", "--agy-approval", "agy-ok", scope=("src/app.py",))
        self.small(run_a)
        dec = self.decide(run_a, "build", "--scope", "src/app.py")
        print("P5 A builder:", dec["selected"]["model"])
        self.start_worker(run_a, dec, "s-h", scope=["src/app.py"], model_verified_evidence="mv-h")
        (self.repo / "src/app.py").write_text("print('AGY-UNREVIEWED')\n")
        self.observe(run_a, "release", result="PASS", session="s-h", dispatch="d-s-h", evidence="done-h")
        self.observe(run_a, "hold", reason="stop") if False else None
        print("P5 init w/o continues:", code_of(lambda: self.init(expect=0)))
        r = code_of(lambda: self.init("--continues", run_b, "--continue-approval", "cB", scope=("src/app.py",)))
        print("P5 init --continues B (unrelated, no writes):", r)
        if not r.startswith("OK"):
            return
        run_c = r.split()[1] if False else None
        # find child id
        _, stb = FLOW.load_run(run_b, self.repo)
        run_c = stb["continued_by"]
        _, stc = FLOW.load_run(run_c, self.repo)
        print("P5 child inherited writers:", stc["inherited_writers"], "preserved:", stc["preserved"])
        self.small(run_c)
        dc = self.decide(run_c, "build", "--scope", "src/app.py")
        print("P5 C builder:", dc["selected"]["model"])
        self.start_worker(run_c, dc, "s-sol", scope=["src/app.py"])
        (self.repo / "src/app.py").write_text("print('AGY-UNREVIEWED')\nprint('sol')\n")
        self.observe(run_c, "release", result="PASS", session="s-sol", dispatch="d-s-sol", evidence="done-s")
        print("P5 candidate:", code_of(lambda: self.run_flow("candidate", "--run", run_c)))
        print("P5 checks:", code_of(lambda: self.run_flow("checks", "--run", run_c)))
        acc = code_of(lambda: self.run_flow("accept", "--run", run_c))
        print("P5 accept C (diff includes A's AGY line, no review):", acc)
        print("P5 requirements C:", FLOW.requirements(FLOW.load_run(run_c, self.repo)[1]))


if __name__ == "__main__":
    unittest.main(verbosity=0)


class Q(T.Policy8Base):
    def _setup_parent(self):
        run1 = self.init()
        self.triage(run1, feature=True)
        d = self.decide(run1, "build", "--scope", "src")
        self.start_worker(run1, d, "s-w", scope=["src"])
        (self.repo / "src/app.py").write_text("print('w')\n")
        self.observe(run1, "release", result="PASS", session="s-w", dispatch="d-s-w", evidence="ev-w")
        return run1

    def _state(self, run1, tag):
        _, st = FLOW.load_run(run1, self.repo)
        runs_dir = Path(FLOW._git_common_dir(self.repo)) / "coding-flow/runs"
        print(f"{tag} parent continued_by={st.get('continued_by')} index={idx(self.repo)} run_dirs={len(list(runs_dir.iterdir()))}")
        print(f"{tag} init w/o continues:", code_of(lambda: self.init(expect=0))[:140])

    def test_Q6_active_index_write_fails(self):
        run1 = self._setup_parent()
        orig = FLOW._upsert_run_index
        calls = {"n": 0}
        def flaky(common, entry):
            calls["n"] += 1
            if entry["status"] == "active":
                raise FLOW.FlowError("HOLD: simulated index write failure")
            return orig(common, entry)
        with patch.object(FLOW, "_upsert_run_index", side_effect=flaky):
            print("Q6 continue with failing active upsert:", code_of(lambda: self.init("--continues", run1, "--continue-approval", "a1"))[:160])
        self._state(run1, "Q6")
        print("Q6 retry --continues:", code_of(lambda: self.init("--continues", run1, "--continue-approval", "a2"))[:60])

    def test_Q7_parent_save_fails_and_restore_fails(self):
        run1 = self._setup_parent()
        p_path, _ = FLOW.load_run(run1, self.repo)
        real_replace = os.replace
        def bad_replace(src, dst):
            if Path(dst) == p_path:
                raise OSError("simulated parent write failure")
            return real_replace(src, dst)
        with patch.object(FLOW.os, "replace", side_effect=bad_replace):
            print("Q7 continue, parent save+restore fail:", code_of(lambda: self.init("--continues", run1, "--continue-approval", "a1"))[-260:])
        self._state(run1, "Q7")
        print("Q7 retry --continues:", code_of(lambda: self.init("--continues", run1, "--continue-approval", "a2"))[:60])

    def test_Q8_index_resolve_refuses_readable_and_dirty(self):
        run1 = self._setup_parent()
        print("Q8 index-resolve readable active run:", code_of(lambda: self.run_flow("index-resolve", "--run", run1, "--resolve-approval", "x1"))[-120:])
        p_path, _ = FLOW.load_run(run1, self.repo)
        p_path.write_text("{bad")
        print("Q8 index-resolve corrupted run while workspace holds writes:", code_of(lambda: self.run_flow("index-resolve", "--run", run1, "--resolve-approval", "x2"))[-120:])
        git(self.repo, "add", "."); git(self.repo, "commit", "-qm", "commit unreviewed")
        print("Q8 ... after committing the writes:", code_of(lambda: self.run_flow("index-resolve", "--run", run1, "--resolve-approval", "x3"))[-120:])

    def test_Q9_P5_accept_flag(self):
        run_b = self.init("--profile", "economy", "--agy-approval", "agy-ok", scope=("src/app.py",))
        run_a = self.init("--profile", "economy", "--agy-approval", "agy-ok", scope=("src/app.py",))
        self.small(run_a)
        dec = self.decide(run_a, "build", "--scope", "src/app.py")
        self.start_worker(run_a, dec, "s-h", scope=["src/app.py"], model_verified_evidence="mv-h")
        (self.repo / "src/app.py").write_text("print('AGY-UNREVIEWED')\n")
        self.observe(run_a, "release", result="PASS", session="s-h", dispatch="d-s-h", evidence="done-h")
        self.init("--continues", run_b, "--continue-approval", "cB", scope=("src/app.py",))
        run_c = FLOW.load_run(run_b, self.repo)[1]["continued_by"]
        self.small(run_c)
        dc = self.decide(run_c, "build", "--scope", "src/app.py")
        self.start_worker(run_c, dc, "s-sol", scope=["src/app.py"])
        (self.repo / "src/app.py").write_text("print('AGY-UNREVIEWED')\nprint('sol')\n")
        self.observe(run_c, "release", result="PASS", session="s-sol", dispatch="d-s-sol", evidence="done-s")
        self.run_flow("candidate", "--run", run_c); self.run_flow("checks", "--run", run_c)
        acc = self.run_flow("accept", "--run", run_c)
        st = FLOW.load_run(run_c, self.repo)[1]
        diff = Path(st["candidates"][-1]["candidate_diff"]).read_text()
        print("Q9 accepted:", acc.get("accepted"), "| diff has AGY line:", "AGY-UNREVIEWED" in diff, "| verdicts:", len(st["verdicts"]))
        print("Q9 init w/o continues afterwards (A still unresolved):", code_of(lambda: self.init(expect=0))[:120])
        # control: continuing A itself
