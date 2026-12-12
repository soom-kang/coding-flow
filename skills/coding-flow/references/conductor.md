# Conductor loop

Resolve the Orca executable as the installed `orchestration` skill says; `orca` below stands for it. Put `--environment local` on every local command. Write multiline text to a file and pass it with `--spec-file` or `--body-file`.

## Create the Run

```sh
orca orchestration run-current --environment local --full --json
orca orchestration run-create --environment local --objective "<objective>" --json
python3 -B <skill>/scripts/flow.py record --run <run> --key orca_run --value <orca-run-id>
```

Check `run-current` first so a resume never opens a second Run. Record the Orca Run ID before creating Tasks.

## Launch a worker

Render the packet with `flow.py packet`, take agent, model and effort from `flow.py route`, then create the Task and start it once:

```sh
orca orchestration task-create --environment local --run <orca-run> --spec-file <packet.md> --json
orca orchestration worker-start --environment local --run <orca-run> --task <task> --worktree current --agent codex --model gpt-6.2-sol --effort high --json
python3 -B <skill>/scripts/flow.py record --run <run> --key dispatch.build --value <dispatch-id>
```

For parallel L builds use `--worktree new-child --name <slug>` per disjoint write scope and start the group from one shell command with the guide's parallel-start pattern. Dependent Tasks use `--deps` and start only after the prerequisite's output is accepted. Then end your turn: Orca wakes you. Never poll a terminal or read a worker's mailbox.

## On wake

Run `flow.py status --run <run>` and act on the one message Orca delivered:

- **`worker_done` from build:** run `flow.py checks`, then `flow.py candidate`. Orca may mark a Task done while its report lists failing tests; `checks` is the evidence that counts.
- **`worker_done` from review:** record it with `flow.py verdict`. `PASS` goes to `flow.py accept`; `FAIL` findings go to the builder (below).
- **`question`:** answer with `orca orchestration reply --id <id>` when the answer follows from the request; otherwise ask the user.
- **`escalation`:** see recovery.

## Fix loop

```sh
orca orchestration send --environment local --to dispatch:<build-dispatch> --subject "review findings" --body-file <findings.md>
python3 -B <skill>/scripts/flow.py record --run <run> --key fix_round --value <n>
```

The same build session already holds the code and context, so the fix costs only the delta. After it reports, run `flow.py checks` and `flow.py candidate` again, render `flow.py packet --role review --findings <findings.md>` and send it to the reviewer (`send --to dispatch:<review-dispatch> --body-file <packet>`). After round 2, stop and ask the user.

## Integrate (L only)

One assigned Codex worker applies accepted child-worktree deltas to the destination in order, checks preimages, resolves conflicts in an explicit Task and runs the affected checks. No implicit commit, merge to a published branch or push.

## Recovery

- An unknown reply to a mutation is not a failed attempt. Inspect it with `orca orchestration request-show --environment local --request <id> --json` and follow the printed action with the same request ID.
- `escalation` with `stopReason: lost`: run `worker-show` first. Unverifiable liveness holds the Task; report it instead of retrying.
- Confirmed exit or a failed Task: retry once on the same Task. For `failed` or `blocked` use `worker-start ... --retry-of <dispatch>`; for `ready` after a settled, exited Dispatch start the same Task again and record the predecessor with `flow.py record`. A second failure checkpoints the Run and goes to the user.
- **Provider denial** (`usage_limit_reached`, `spend_limit_reached`, `model_unavailable` scoped to that Dispatch): design and review may use their fallback from `flow.py route --fallback`. Soft quota warnings, generic 429s and context limits are not denials.
- A policy or safety refusal holds the stage. Never change Task status to force a start, change owner, or use another account or API key.
