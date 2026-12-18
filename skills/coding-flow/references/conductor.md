# Conductor loop

Check the live Orca session and provider thread against the same trusted launch receipt, workspace and start time. Use provider settings for model, effort and speed. `agent show` cannot establish those. Reuse verified settings within that unchanged session. Recheck on resume, identity, settings or environment change and on conflicting evidence. HOLD on gaps. Keep fresh permissions, liveness, scope and candidate checks. Avoid repeated CLI discovery and full script reads.

Use the same Git root throughout. Work with trusted local inputs and approved shell commands only. Do not include secrets in any argument. Example for one existing CLI test:

```sh
export CODING_FLOW_OWNER="<verified-coordinator-session>"
flow() { python3 -B "<skill>/scripts/flow.py" "$@"; }
# For restricted Git metadata, use the private absolute path from preflight on every call:
# export CODING_FLOW_EVIDENCE_ROOT="<existing owner-only directory outside the worktree>"
flow init --owner "$CODING_FLOW_OWNER" --objective "Reject empty labels" --scope src tests \
  --check "python3 -m unittest" [--profile standard|economy] [--agy-approval <approval-id>]
R="<returned-run>"
flow record --run "$R" --key coverage --value '[1]'
flow triage --run "$R" --flags '{"known_fix":true,"deterministic_check":true,"files":2,"write_scopes":1}'
flow context --run "$R" --paths src tests
flow next --run "$R"
```

Before launching a new environment, run `flow preflight` once under the target permissions. Add `--source-file src/label.py` for a known edit. Reuse a matching P4 probe. Keep the same evidence root on resume. Never silently relocate evidence or loosen Git permissions.

Repeat `--check` in order. With `--criteria-file`, each nonblank line needs a coverage entry giving its 1-based check number. Default is one objective. Confirm the mapping actually proves each criterion. Record the current dependency/toolchain identifier via `record --key environment --value <id>` before checks and whenever it changes. Preserve dirty paths. Isolate work if they overlap. Use a new Run for a changed contract or approved path set.

`--profile` (`standard` default, `economy` opt-in) and `--agy-approval <id>` are pinned in the Run binding at `init` and cannot change mid-Run. Without `--agy-approval`, all `antigravity` candidates are automatically excluded. Do not combine `--profile economy` or AGY write history with `inline_s`, `inline_m`, `parallel_review`, `delta_review` or `astra_build`.

Supply observed risk in `task_types` (Critical names only), plus applicable booleans `browser_change`, `feature`, `new_tests`, `complex_contract`, `complex_logic`, `unknown_cause`, `verification_gap`, `design_unclear`, `local_search_narrowed`, and optional `expected_files` (used by the economy Hydrogen S pre-check). Missing S evidence implies M. Use `--tier` only to raise. Treat unknown boundaries as HOLD.

For an explicit standard-profile S/M inline experiment, read [inline builds](inline.md) before init.

## Routing, decisions and native coordination

Bind a native Run through the version-matched orchestration guide. Record its ID with `flow record --run "$R" --key orca_run --value <id>`.

1. **Inspect candidates (read-only):** `flow route --run "$R" --role build` (or `design`, `review`, `second_review` with `--writer`, `support`, `explore`, `capture`) returns the ordered `candidates`, `excluded` reasons, `selected` model/effort, `paired_review` and `worker_start_flags` without modifying state. For economy S with AGY approval, `route` checks `expected_files` and `scope` against `needs_review` path/count rules and escalates to M if files exceed 3, match test/config paths or cannot be identified.
2. **Freeze decision and launch intent before `worker-start`:**
   ```sh
   flow decide --run "$R" --role build --scope src
   ```
   `decide` records a `decision_id`, candidates, exclusions, chosen model/effort, logical Task (`<origin_run>:<role>:<scope_id>`), and `launch_state: "pending"` atomically. Write `--scope-id` is pinned on first use across the Run and its continuations: supplying a different `--scope-id` for the same or an overlapping write scope is rejected, and overlapping build scopes cannot have concurrent pending intents or active writers. While an intent is `pending`, overlapping `decide`/`start` calls are blocked and `next` returns HOLD until reconciled. Inline builds (`observe inline`) also record a frozen `decision_id` at start time so later quota changes never retroactively re-evaluate an already started build.
3. **Record request ID and start the worker in Orca:** Record the `worker-start` request ID on the pending decision with `observe --action launch_request --data '{"decision_id":"dec-...","request":"<req-id>"}'` when sending the start request (each request ID binds to at most one decision). AGY uses `--agent antigravity --model gemini-4-neon --effort high` or `--model gemini-4-hydrogen --effort high` (never AGY CLI IDs like `gemini-4-neon-high`). Verify actual agent, model, effort, session and Dispatch before transferring data; pass `model_verified_evidence` on AGY `observe start`.
   ```sh
   orca orchestration task-create --environment local --run <native-run> --spec-file <packet> --json
   orca orchestration worker-start --environment local --run <native-run> --task <task> --worktree current <worker_start_flags> --json
   ```

Keep writers available for fixes per installed guide. Use separate new-child worktrees only for independent scopes with stable contracts and a net time benefit. Maximum three simultaneous workers (including live retained Dispatches and pending intents). Use native dependencies and wait for accepted prerequisites. End the turn after dispatch. Never poll worker terminals.

## Record host observations

Use `flow observe --run "$R" --event <unique-native-event-id> --action <action> --data '<JSON>'`. Replays must match exactly; conflicting payloads with the same event ID return HOLD. Serialize updates. Exit 2 means stop and inspect the error. Reconcile a stale lock with the owner before recovery.

- `start` after verifying the launched worker against its `decision_id`, e.g. `{"role":"build","decision_id":"dec-...","dispatch":"d1","session":"s1","agent":"codex","model":"gpt-6.3-astra","effort":"medium","approval":"a1","scope":["src"]}`. Build start scopes must equal or stay inside the decided `scope`, and review/QA starts must match the decided `fingerprint`. AGY starts must also include `"model_verified_evidence":"<id>"`. Subsequent quota changes never re-evaluate an already started decision.
- `launch_request` binds the native `worker-start` request ID to a `pending` decision: `{"decision_id":"dec-...","request":"<req-id>"}`.
- `settle_intent` settles a `pending` decision as `not_launched` only after all `uncertain` requests are settled and `worker_present: false` is confirmed. If `launch_request` was recorded, pass that exact `request` ID with `"reconciled_result":"no_dispatch_created"`. If interrupted before sending any request (no `launch_request` recorded), omit `request` and pass `"reconciled_result":"not_sent_before_request"`. Unrecorded or foreign request IDs are rejected.
- `quota_block` / `quota_clear` for confirmed `usage_limit_reached`, `spend_limit_reached`, or `model_unavailable` only (never generic 429 or disconnects), scoped to `model`, `pool`, `provider`, `unknown` or `global`. Codex shared pool, unknown-scope Codex or Astra blocks put the Run on HOLD. Clear only with new availability `evidence` (no wall-clock expiry or polling).
- `revoke_agy` with `{"evidence":"<id>"}` immediately halts AGY dispatches and acceptance regardless of frozen decisions.
- `release` after verified write cessation and successful handoff, e.g. `{"dispatch":"d1","session":"s1","evidence":"receipt1","result":"PASS"}`. Any changed file since build start outside the assigned or decided scope triggers `HOLD` and leaves the writer unreleased. Pass `"wrote":false` only when verified unchanged against the pre-start tree; only confirmed non-writers are omitted from cumulative write history. Use `STOPPED` during reclassification.
- `integrated` for children after independent destination verification: `{"fingerprint":"<tree>","evidence":"<receipt>"}`.
- `support_report` records optional support notes without acceptance authority. `confirm_finding` with `{"fingerprint":"<tree>","finding_id":"<id>","source_dispatch":"<d>","reproduced":true|false,"evidence":"<id>"}` turns a frozen candidate to FAIL only when `reproduced: true`.
- Freeze with `flow candidate --run "$R"`, then `flow checks --run "$R"`. Diffs are computed from `origin_tree` across all epochs and continuations. Check JSON `passed` even on CLI exit 0. See [review](review-qa.md). Before `flow accept --run "$R"`, recheck approval, provenance, toolchain, QA freshness and absence of open findings at source.

## Recovery, partial writes and continuation

On lost response record `uncertain` with `{"request":"r1"}`, inspect `orca orchestration request-show` and `worker-show`, then `settle` the uncertain request. Only after `settle` may the linked pending `decision_id` be resolved via `observe start` (if a Dispatch exists) or `settle_intent` matching the recorded `launch_request` (if `no_dispatch_created` and `worker_present: false`).

On post-start denial record `denied` with `{"decision_id":"dec-...","denied_dispatch":"d1","exited":true,"reason":"usage_limit_reached","evidence":"<id>"}` (add `quota_scope` when broader than `model`). One recovery per logical Task (shared across overlapping pinned scopes and continuations; pre-launch exclusions, fix rounds on a recovered writer and post-fix re-reviews do not consume recovery). A model denied on a logical Task is excluded from recovery candidates regardless of effort, confirmed quota-trigger denials also record their quota block, and `policy_refusal` puts the Run on HOLD without bypassing. If a recovered worker or post-fix re-reviewer is denied again, the Run enters HOLD.

Any Policy 8 Run sharing the same Git common directory — tracked in the single per-repository Run index `<common>/coding-flow/run-index.json` regardless of `CODING_FLOW_EVIDENCE_ROOT` (storing only Run ID, storage kind, evidence path relative to `<common>/coding-flow` for `git` storage or absolute for `external` storage, workspace path, `origin_tree` and `status`: `creating`/`active`/`resolved`, with no secrets or PII) across sibling worktrees — that has actual writers or an unsettled `pending` build launch intent (with or without a recorded `launch_request`) and has not been accepted, continued or discarded blocks `flow init` without `--continues` (even after a normal `release` followed by HOLD, after committing changes, after moving the repository directory, or after switching `CODING_FLOW_EVIDENCE_ROOT`). If `<common>/coding-flow/run-index.json` cannot be written, `flow init` returns HOLD without creating a Run. `init` records a `creating` index entry before writing `run.json`, promotes it to `active` after `run.json` succeeds, and updates parent `continued_by` last (rolling back parent, child evidence and index entry on failure, and returning HOLD naming the parent Run ID if rollback itself fails). A parent Run's `continued_by` clears the parent only when the referenced child Run actually exists and is readable (or explicitly resolved). An unsettled `pending` build intent or an active writer whose exit and non-writing (`wrote: false`) have not yet been confirmed is conservatively treated as unresolved and blocks new Runs in sibling worktrees; only after `settle_intent` (`not_launched`), `denied` without partial writes, or confirmed exit with `wrote: false` is it excluded.

Corrupted/unreadable Run indices, `creating` entries without a Run file, unreadable/corrupted indexed Policy 8 Run files (even after the worktree was pruned), or missing workspaces for the repository trigger HOLD naming the Run ID or path. `flow init --continues` also checks for unresolved Runs outside the parent's continuation lineage, and `flow candidate`/`flow accept` HOLD if another Policy 8 Run in the same worktree has unresolved writes or pending build intents.

Operational rules and escape procedures (never auto-delete stale locks or bypass unreadable index entries; recovery commands require explicit user approval):
- **Operational rules:** Run only one active Run per worktree at a time, and pass `--continues` only for the exact Run ID named in the HOLD message.
- **Stale index lock (`<common>/coding-flow/run-index.lock`):** Each lock records owner `pid`, `host` and `created_at`. On `HOLD: busy run index`, verify the owner process has exited on the same host and clear it only with user approval via `flow index-unlock --approval <approval-id>` (rejected if the lock belongs to another host, owner metadata is unverifiable, or the owner PID is still alive). If a lock file is empty (no owner metadata), verify no `flow` process is running and remove it manually.
- **Unreadable or incomplete (`creating`) index entry:** Resolve only with user approval via `flow index-resolve --run <id> --resolve-approval <approval-id> [--reason <text>]`. Readable Runs are rejected (use `--continues` or `observe discard`). If the indexed workspace still exists and `origin_tree` is recorded, the workspace tree must match `origin_tree` (verified clean/discarded); otherwise resolution is rejected and directs `--continues` or restoring `origin_tree`. If the workspace or `origin_tree` is unavailable, resolution succeeds with the approval ID alone and records a `"보존 변경을 확인할 수 없음"` warning. Entries are never deleted; they transition to `status: "resolved"` with approval ID, reason and timestamp and are excluded from subsequent unresolved checks.
- **Moved repository with unresolved writes:** Move the repository directory back to its original path first, then continue with `--continues` or discard with `observe discard`. Use `index-resolve` only as a last resort (it records `"보존 변경을 확인할 수 없음"`).
- **Orphan `creating` entry after `SIGKILL` with preserved workspace edits:** Temporarily stash workspace edits (`git stash -u`) so the worktree matches `origin_tree`, clear the orphan with `flow index-resolve --run <id> --resolve-approval <approval-id>`, then restore edits with `git stash pop`.

Partial writes (`partial_write` or tree change on `denied`/Hydrogen escalation) preserve workspace edits and snapshot objects and put the Run on HOLD. Each parent Run may be continued at most once (locked atomically via `continued_by`; a failed child `init` leaves the parent untouched). Continue only with user approval:

```sh
flow init --owner "$CODING_FLOW_OWNER" --continues "$OLD_RUN" --continue-approval "<approval-id>" \
  --objective "..." --scope src --check "python3 -m unittest"
```

Continuation copies snapshot objects so `origin_tree` remains readable and inherits `origin_run`, `origin_tree`, `scope_bindings`, cumulative writers, recovery counts, fix rounds and open findings across the entire continuation chain. If the user discards preserved changes instead, restore `origin_tree` and record `observe --action discard --data '{"approval":"<id>"}'`.

For FAIL collect all findings and wait for every required reviewer to finish or confirm cancellation. Record `fix` with `{}` once per round (two total). In a fix round, `flow decide --role build` pins the original writer model/effort and `observe start` requires reusing the original build Dispatch and session (HOLD if the original writer is unavailable or lost). Repeat triage and decide/start/release observations, then freeze again.
