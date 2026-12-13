# Conductor loop

Check the live Orca session and provider thread against the same trusted launch receipt, workspace and start time. Use provider settings for model, effort and speed. `agent show` cannot establish those. Reuse verified settings within that unchanged session. Recheck on resume, identity, settings or environment change and on conflicting evidence. HOLD on gaps. Keep fresh permissions, liveness, scope and candidate checks. Avoid repeated CLI discovery and full script reads.

Use the same Git root throughout. Work with trusted local inputs and approved shell commands only. Do not include secrets in any argument. Example for one existing CLI test:

```sh
export CODING_FLOW_OWNER="<verified-coordinator-session>"
flow() { python3 -B "<skill>/scripts/flow.py" "$@"; }
# For restricted Git metadata, use the private absolute path from preflight on every call:
# export CODING_FLOW_EVIDENCE_ROOT="<existing owner-only directory outside the worktree>"
flow init --owner "$CODING_FLOW_OWNER" --objective "Reject empty labels" --scope src tests --check "python3 -m unittest"
R="<returned-run>"
flow record --run "$R" --key coverage --value '[1]'
flow triage --run "$R" --flags '{"known_fix":true,"deterministic_check":true,"files":2,"write_scopes":1}'
flow context --run "$R" --paths src tests
flow next --run "$R"
```

Before launching a new environment, run `flow preflight` once under the target permissions. Add `--source-file src/label.py` for a known edit. Reuse a matching P4 probe. Keep the same evidence root on resume. Never silently relocate evidence or loosen Git permissions.

Repeat `--check` in order. With `--criteria-file`, each nonblank line needs a coverage entry giving its 1-based check number. Default is one objective. Confirm the mapping actually proves each criterion. Record the current dependency/toolchain identifier via `record --key environment --value <id>` before checks and whenever it changes. Preserve dirty paths. Isolate work if they overlap. Use a new Run for a changed contract or approved path set.

Supply observed risk in `task_types` (Critical names only), plus applicable booleans `browser_change`, `feature`, `new_tests`, `complex_contract`, `complex_logic`, `unknown_cause`, `verification_gap`, `design_unclear`. Missing S evidence implies M. Use `--tier` only to raise. Treat unknown boundaries as HOLD. Experiments default off. Compare one variable at a time. Use `--experiment astra_build` for delegated Astra control, or separately test `parallel_review` and `delta_review`.

For an explicit S/M inline experiment, read [inline builds](inline.md) before init.

## Native coordination

Bind a native Run through the version-matched orchestration guide. Record its ID with `flow record --run "$R" --key orca_run --value <id>`. Check the native request receipt before every start or retry. For delegated work use `flow route --run "$R" --role build` (or design, review, second_review with observed `--writer`) for worker_start_flags. Use [packets](packets.md). Verify data/destination approval before transfer. A proposed route grants no permission.

```sh
orca orchestration task-create --environment local --run <native-run> --spec-file <packet> --json
orca orchestration worker-start --environment local --run <native-run> --task <task> --worktree current <worker_start_flags> --json
```

Keep writers available for fixes per installed guide. Use separate new-child worktrees only for independent scopes with stable contracts and a net time benefit. Maximum three simultaneous workers. Use native dependencies and wait for accepted prerequisites. End the turn after dispatch. Never poll worker terminals.

## Record host observations

Use `flow observe --run "$R" --event <unique-native-event-id> --action <action> --data '<JSON>'`. Replays must match exactly. Serialize updates. Exit 2 means stop and inspect the error. Reconcile a stale lock with the owner before recovery.

- start after observing a build, for example `{"role":"build","dispatch":"d1","session":"s1","model":"gpt-6.2-sol","effort":"medium","approval":"a1","scope":["src","tests"]}`. Add `child` with the worktree ID for parallel writers. Design omits scope. Never invent missing values.
- release after verified write cessation and successful handoff, e.g. `{"dispatch":"d1","session":"s1","evidence":"receipt1","result":"PASS"}`. Use STOPPED only for a confirmed stop during reclassification. Check the actual report. A failed report or unresolved design blocks progress. Release does not imply process exit. On risk expansion stop all writers, triage, preserve the delta and release before confirm with `{"approval":"a2"}` and a new assignment.
- For children verify base, scope, preimages and contracts before manual integration. Stop on conflict or partial application. Preserve all changes. For integrated use `{"fingerprint":"<verified-destination-tree>","evidence":"<integration-receipt>"}` after independent destination verification. No automatic apply.
- Freeze with `flow candidate --run "$R"`, then `flow checks --run "$R"`. Check JSON passed even on CLI exit 0. See [review](review-qa.md). Before `flow accept --run "$R"`, recheck approval, provenance, toolchain, QA freshness and absence of open findings at source. Do not proceed on uncertainty.

## Recovery

On lost response record uncertain with `{"request":"r1"}`. Inspect `orca orchestration request-show --environment local --request <id> --json` and worker-show. Reconcile the original Dispatch before settle with `{"request":"r1","evidence":"receipt1"}`. Never relaunch an uncertain writer. One recover observation per logical Task with confirmed exit, e.g. `{"task":"build1","exited":true,"evidence":"receipt2"}`. Use native retry-of only where permitted. No automatic effort promotion. Check progress at the next safe event after 15 minutes.

For FAIL collect all findings and wait for every reviewer to finish or confirm cancellation. Record fix with `{}` once per round (two total). Return findings via native send to the same build Dispatch, repeat triage and start/release observations, then freeze again. Repeated identical failure without new evidence means HOLD. BLOCKED needs new evidence after recovery. Do not change native Task status to force progress.
