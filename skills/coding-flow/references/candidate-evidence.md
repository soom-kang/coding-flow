# Bind Git and validation evidence to a candidate

For macOS or Linux Git worktrees, the coordinator can use `candidate_evidence.py` to capture a scoped manifest and check that CLI and CI receipts match it. The helper reads file paths and hashes. Existing project CLI commands and CI run the checks. Keep outputs in the Run evidence directory outside the candidate.

1. The coordinator selects exact approved repository-relative files, including both sides of a rename and relevant untracked files. Git can report an unstaged move as a deletion and an addition. Include both paths in that case too. The helper excludes unrelated files from the manifest. It holds unmerged paths, symbolic links, submodule paths and a Git-reported rename with one endpoint missing. Use the existing native procedure for those cases or for folder workspaces.
2. Capture the candidate immediately before running validation. Run the approved Typecheck, Lint, Build, Test, Helm render and schema checks applicable to the change. If a formatter or generator changes a scoped file, capture again and rerun affected verification.
3. Collect a JSON check plan with `required`, `optional`, and `receipts` arrays. IDs are unique per plan. Each receipt has an `id`, `source` (`cli` or `ci`), and `status` (`passed` or `failed`). CLI receipts also carry the captured `workspace` and `fingerprint`. CI receipts for a clean checkout carry the exact `commit`. For a dirty workspace, CI requires the same `fingerprint`.
4. Recheck after validation and before technical acceptance. A stale candidate, duplicate receipt, failed or missing required check holds this evidence gate. Optional checks are recorded separately. Inspect the raw results and apply the existing technical acceptance procedure.

```sh
python3 -B <skill>/scripts/candidate_evidence.py --repo <repo> capture --path src/app.py --path tests/test_app.py
python3 -B <skill>/scripts/candidate_evidence.py --repo <repo> verify --frozen <frozen.json> --checks <checks.json>
```

Save the first command's JSON as `frozen.json`. Verification emits `ready` only when all required receipts match and pass. Exit 0 can include `pending` on stale or failed evidence; exit 2 means input or capture failed. Git can have different index and worktree bytes at the same path. The manifest records the index object and current worktree hash separately. The coordinator confirms receipt provenance and owns the final acceptance.
