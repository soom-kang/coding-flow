# Inline builds

Use the shell helper and native Run binding in [the conductor loop](conductor.md). Only for a trusted, single-user local workspace on `--profile standard` with no AGY write history, competing writes or isolation requirement. `inline_s` and `inline_m` stay off by default and are rejected if combined with `--profile economy` or AGY writes. Confirm the contract, original checks and criteria before editing. If identity, permissions or writer liveness are uncertain, HOLD. These observations provide local consistency checks, not enforced access control.

Append to init for S (replace the file and observed settings):

```sh
--experiment astra_build --experiment inline_s --trusted-local --inline-context reusable --conductor-model gpt-6.3-astra --conductor-effort high --source-file src/label.py
```

For M use `inline_m` instead of `inline_s` and omit source files. Each flag enables only its own tier. Set `write_scopes` to 1 only after confirming one scope. Use the actual high or xhigh setting. A long context, mismatched model or verification gap selects delegation. Missing approval, Run binding or check evidence blocks the start. Never change effort mid-session. Pin the owner to the actual provider session ID and compare reviewer IDs in the same namespace. Record the native Run, environment and criterion coverage first.

1. Check `next`. Only for `execution=inline`, skip the Builder packet, Task and Dispatch. Reconfirm current owner, model and effort. Record an approved start with a unique event ID, for example:
   ```sh
   flow observe --run "$R" --action inline --event start-1 --data '{"session":"owner-id","approval":"approval-id","model":"gpt-6.3-astra","effort":"high"}'
   ```
2. Use actual IDs. Edit only after a fresh successful start. A duplicate event must be reconciled with status. S requires an exact `--source-file` per production path. Exclude tests, fixtures, configuration and mixed source/test files. If uncertain, choose M. Never change acceptance criteria to make a check pass. The helper screens common paths and assertion edits but cannot infer all test semantics.
3. Stop editing. `flow candidate --run "$R"` freezes the tree and records the inline release together. An automatic S expansion to M records the tree and stops before checks. Confirm the expansion before another assignment. For risk found during writing, triage immediately and record release with the owner session, null dispatch, result STOPPED and evidence ID. Preserve the delta and confirm scope. L and Critical always delegate.
4. Run the same checks and acceptance gate. For M render context and require an independent primary verdict and applicable QA. After FAIL and a recorded fix, repeat inline start with a new event if still eligible. Never send to a null Dispatch. To disable inline for new Runs omit its flags. Resume existing Runs with their pinned build.
