# Changelog

[Documentation](README.md#document-index) · [Previous designs](docs/archive.md)

## v5.0.1 — 2026-12-22

- Use `claude-opus-5-6` for parallel planning, technical decisions and Critical review. Use `claude-sonnet-5-6` for Critical and UI review, non-UI fallback review and separate QA.
- Keep all effort levels, routing conditions and the `adaptive-planning-v1` policy unchanged. Existing Runs keep their original package.
- Show planning, Coder selection, review, QA and acceptance in one [English](docs/assets/architecture.svg) or [Korean](docs/assets/architecture-ko.svg) diagram. The [standalone HTML](docs/assets/coding-flow.html) includes both languages.

## v5.0.0 — 2026-12-21

- Coordinate local work through Orca with `adaptive-planning-v1`. The Lead combines independent drafts for all but settled low-risk fixes.
- Delegate implementation and require independent review on every change. Use separate QA for UI and uncovered journeys. Critical changes need two reviewers.
- Default to zero new tests or verification scripts. Keep mandatory checks and reuse evidence for unchanged inputs.
- Retire the Python runner and policy files. The Lead records acceptance in chat. Finish existing Runs with their pinned installation before upgrading.

Earlier entries describe their respective releases.

## v4.2.0 — 2026-12-18

Policy 8 (Adaptive Balanced Routing).

- Pin policy 8 (`adaptive-balanced-routing`), `--profile standard|economy` (default `standard`) and optional `--agy-approval <id>` in Run bindings. Policy 7 Runs are not auto-converted and return `HOLD` directing completion on `v4.1.0`.
- Default routing: S uses `gpt-6.2-sol medium` (economy: `gemini-4-hydrogen high` with AGY approval and verified ≤3 non-test expected files, otherwise pre-escalated to M); M uses `gpt-6.3-astra medium` (economy: `gpt-6.2-sol high`); L uses `gpt-6.3-astra high` (economy: `gpt-6.2-sol xhigh`); Critical stays `gpt-6.3-astra xhigh` regardless of profile. Ordinary non-UI M/L review defaults to `antigravity` `gemini-4-neon high` (when AGY approved; else `claude-sonnet-5-5 high`), UI changes require `claude-sonnet-5-5 high` with Playwright QA, and AGY-written S requires both checks and `claude-sonnet-5-5 high` review.
- Make `flow route` read-only with ordered candidates, exclusion reasons, paired builder/reviewer checks, same-model self-review prohibition across efforts and AGY-writer exclusion of Gemini reviews and optional support.
- Add scoped quota observations (`quota_block`, `quota_clear`) for `model`, `pool`, `provider`, `unknown` and `global` scopes cleared only with new availability evidence; Codex shared-pool and unknown-scope Codex limits trigger Run `HOLD`, while generic `429` and disconnects are rejected as quota triggers.
- Add `flow decide` to atomically persist frozen `decision_id`, candidates, exclusions and `pending` launch intent before `worker-start` (blocking overlapping pending/active build scopes and pinning `--scope-id` per write scope across continuations). `observe launch_request` binds the native `worker-start` request ID to a pending decision; `observe start` and `observe inline` validate against frozen `decision_id` (enforcing build start scopes within the decided `scope`, review/QA `fingerprint` matching, and `model_verified_evidence` for AGY before data transfer) without re-evaluating started assignments against later quota changes, and `observe release`/`observed()` `HOLD` if actual changed files escape the assigned or decided scope. `settle_intent` requires settled `uncertain` state, `worker_present: false`, matching recorded `launch_request` for `no_dispatch_created`, or no recorded request for `not_sent_before_request`.
- Track cumulative writers across epochs and Run continuations (omitting only workers confirmed exited without writing) and record every Policy 8 Run in the single per-repository Run index `<common>/coding-flow/run-index.json` regardless of `CODING_FLOW_EVIDENCE_ROOT` (storing relative paths for `git` storage so moved repositories keep working, absolute paths for `external` storage, `origin_tree`, and `creating` → `active` → `resolved` status without secrets or PII; `HOLD` without creating a Run if the common directory is unwritable). Block `init` (and `init --continues` for unresolved Runs outside the parent's lineage) across all worktrees and storage settings sharing the same Git common directory, and block `candidate`/`accept` when another Policy 8 Run in the same worktree has unresolved writes or pending build intents; `HOLD` naming the Run ID or path on corrupted Run indices, `creating` entries missing `run.json`, unreadable/corrupted indexed Run files (including pruned worktrees), or missing workspaces. Add user-approved recovery commands `flow index-unlock --approval <id>` (verifying same host and exited owner PID from `<common>/coding-flow/run-index.lock`) and `flow index-resolve --run <id> --resolve-approval <id> [--reason <text>]` (verifying workspace matches `origin_tree` when present, or recording an unverifiable-preservation warning, and marking entries `resolved` without deletion). Lock parent Runs atomically so each parent can be continued at most once, updating `continued_by` last after child `run.json` and `active` index updates succeed (rolling back on any `BaseException` including `KeyboardInterrupt`/`SystemExit`, holding loudly if rollback fails, and verifying the child Run is readable before treating the parent as continued), and copying snapshot objects to keep `origin_tree` readable across continuation chains. Count recovery only on unconsumed denials (so fix rounds on a recovered writer and post-fix re-reviews remain allowed up to the 2-round fix budget while a subsequent denial `HOLD`s), exclude denied models across efforts, apply quota blocks on quota-trigger denials, hold on `policy_refusal`, and enforce reusing the original build Dispatch, session and model during fix rounds.
- Add optional support roles (`gpt-6.1-terra` UI capture prioritized over pre-build `gemini-4-hydrogen` explore for unknown-cause M/L) with no acceptance authority, non-blocking late reports and coordinator-reproduced `confirm_finding` FAIL transitions. Keep `inline_s`, `inline_m`, `parallel_review` and `delta_review` off by default and reject combining them with `economy` or AGY writes.
- **Unmeasured notice:** Neon review quality and Policy 8 token, wall-time or quota savings have **not** been measured in live Orca Runs; no savings claim is made.

## v4.1.0 — 2026-12-14

- Support a private external evidence root and isolate snapshot objects from repository writes. Probe storage and sandboxed Orca access before P4 launches.
- Policy 7 only. Pin owner, workspace, inputs, experiments and policy. Require approved scope, criterion coverage, verified actor observations and current checks before acceptance. Freeze before checks. Use `next` for a compact decision.
- Keep delegated builds. Use Opus design only for a blocking decision. Require Sonnet and Opus for Critical review. Add opt-in Astra builds, parallel reviews and reviewer-specific deltas. Trusted single-user local Runs can opt into inline S and M separately with Astra builds. Both default off. Freeze records owner release. Suspect test changes require M review. Identity and exclusive access rely on operator verification.
- Resume earlier Policy 7 candidates on their original package. The workflow digest and pinned inputs changed.
- Make the repository map optional. Summarize sanitized JSONL offline. No live savings claim.

## v4.0.1 — local Policy 6 patch

Preserve tier floors and Critical routing, require the observed writer model for second review and independent Dispatch/session IDs on current candidates. Hold Critical review when Claude is unavailable.

## v4.0.0 — 2026-12-12

Policy 6 (Lean). New Runs size each request and start only the sessions it needs.

- Astra 6.3 (`gpt-6.3-astra`) at high conducts the Run. Critical-type builds use Astra 6.3 xhigh, and design and review fall back to Astra 6.3 high on a confirmed denial. No role runs at `max`, `ultra` or `persistent`.
- S, M and L tiers replace the fixed nine-stage route. S builds with Sol medium and accepts on check evidence; M builds with Sol high and gets a Sonnet high diff review; L adds parallel builds, and Opus design only when there are several write scopes or the design is unclear.
- `scripts/flow.py` keeps Run state outside the candidate, computes minimum tiers and routes, writes one shared Context pack, renders worker packets, runs the recorded checks, fingerprints candidates by Git tree hash with `candidate.diff` and `delta.diff`, and gates acceptance on matching checks and review verdicts.
- Review findings return to the same build Dispatch, re-review reads only the delta, and fixes stop after two rounds. Browser QA runs in the review session. Documentation runs only on request.
- Breaking: policy 1-5 references, the adaptive router, Browser QA and evidence helpers are removed from the package. Finish older Runs on their original tag. [Legacy resume](https://github.com/soom-kang/coding-flow/blob/d7f3b9b7191cf114de5d476be79b8441fbc75c11/skills/coding-flow/references/legacy.md)
- In a dry-run comparison with v3.0.0 on two requests, the conductor planned 1 instead of 3 worker sessions for a bounded fix and used about 13% fewer planning tokens. Verified with unit tests on temporary Git repositories. No live Orca Run of policy 6 yet. [Validation](https://github.com/soom-kang/coding-flow/blob/b587dc4b33b524bcb7a0413da4e23a44aaf73888/docs/validation.md#policy-6-lean)

## v3.0.0 — 2026-12-07

- Compare native Task assignments with advisory recommendations using scoped subscription windows and host resource evidence. Pin the policy and registry for each Run.
- Apply eligible typed UI/UX, implementation, test-code and documentation routes in new balanced Runs. Explicit Shadow Runs retain the Policy 4 effective route. Record the baseline, recommendation and effective assignment.
- Recommend an independent reviewer using the verified implementation model. Check that Git and CI evidence refers to the same candidate before technical acceptance.
- Distribute a single Coding Flow skill and checkpoint requests for retired variants.
- Bundle the base Policy 4 entry. Preserve isolated writers and the single same-Task recovery budget.
- Limit the local plan to human-reviewed Qwen log summaries at 4K. Automated Ollama inference remains disabled. [Verification](https://github.com/soom-kang/coding-flow/blob/b587dc4b33b524bcb7a0413da4e23a44aaf73888/docs/validation.md#expanded-korean-sample-with-chrome-running)

## v2.1.0 — 2026-12-06

- New Runs use policy 4. Sonnet 5.5 high runs Browser QA with Playwright CLI. A confirmed scoped denial can route the same Task to GPT-6.1 Sol high.
- Keep Standard speed unless the current task explicitly requests Fast and the native session can use it within the existing subscription.
- Preserve policy 3's original browser procedure for resumption.
- Check candidate, provider and browser evidence before technical acceptance. Recover on the original Task with the existing one-retry budget. [Native Orca verification](https://github.com/soom-kang/coding-flow/blob/b587dc4b33b524bcb7a0413da4e23a44aaf73888/docs/validation.md#policy-4-native-orca-acceptance)

## v2.0.1 — 2026-12-06

- Align the policy 3 reference documents with a fresh, read-only Astra xhigh review and an Opus fallback for design.
- Give policy 2 its own bundled review, scheduling and fallback references so earlier Runs can resume on their recorded policy.
- Publish the base ZIP, identical `.skill` file and checksum manifest.

## v2.0.0 — 2026-12-04

- New Runs use policy 3. Astra xhigh coordinates, Opus 5.5 plans with a scoped Astra fallback, and changes route to Sol or Astra by type. A fresh Astra reviews the integrated candidate. agy Hydrogen tests browser-facing behavior, and Sol medium writes the final document with `write-me` for Korean.
- The local base Orca fixture reached final acceptance with seven tests, a fresh independent review and browser checks. [Validation and limitations](https://github.com/soom-kang/coding-flow/blob/b587dc4b33b524bcb7a0413da4e23a44aaf73888/docs/validation.md#workflow-policy-3-local-acceptance)

## v1.0.0 — 2026-12-03

First stable release. Install from `soom-kang/coding-flow` without a tag. New Runs use workflow policy 2. Existing policy 1 Runs resume with the bundled beta.2 contract.

- When a scoped Opus usage or spend limit is exhausted, or the model is unavailable, a fresh Astra worker can take design or independent review at the same effort. Sol xhigh still performs first review and tests on the standard route.
- After launch, a model change uses the same Task's single automatic retry. Uncertain worker exit holds the Task until the coordinator can reconcile it.
- Local Orca tests covered both fallback roles, isolated reviewer sessions, lost launch replies and retry exhaustion. A live spend denial on an externally owned terminal verified the hold on uncertain exit. Resumption after that specific incident remains unverified. [Run evidence](https://github.com/soom-kang/coding-flow/blob/b587dc4b33b524bcb7a0413da4e23a44aaf73888/docs/validation.md#workflow-policy-2-on-orca-14287)

## v0.1.0-beta.2 — 2026-12-01

- Recover a `ready` Task after a confirmed worker process exit by starting a fresh Dispatch on the same Task. Eligible `failed` and `blocked` Tasks use `--retry-of`. Both paths share one automatic retry per Task.
- Check prior Dispatches, reserved starts and surviving output before scheduling a ready Task. Record the original and replacement Dispatch IDs so a resumed coordinator can reconcile them.
- In a local Orca 1.4.284 test, a targeted `SIGKILL` stopped the original worker. One recovery worker delivered one file. Checking the completed Task again produced no additional start. [Run evidence](https://github.com/soom-kang/coding-flow/blob/b587dc4b33b524bcb7a0413da4e23a44aaf73888/docs/validation.md#same-task-recovery-after-a-confirmed-process-exit)

## v0.1.0-beta.1 — 2026-12-01

First public package of Coding Flow for Orca, with workflow policy version 1.

- Astra owns the Run and chooses an implementer for each Task after planning.
- Simple changes can use one Sol worker. Standard changes use Opus for design and a fresh Opus session for final review.
- Review findings return to Codex workers for fixes and verification against an identified candidate.
- Includes English and Korean guides, tagged CLI installation and identical ZIP and `.skill` downloads with SHA-256 hashes.

[Verification scope](https://github.com/soom-kang/coding-flow/blob/b587dc4b33b524bcb7a0413da4e23a44aaf73888/docs/validation.md)
