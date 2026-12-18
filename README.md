![Coding Flow wordmark with two paths converging at review](docs/assets/coding-flow-title.jpg)

**English** · [한국어](README.ko.md) · [Download v4.2.0](https://github.com/soom-kang/coding-flow/releases/tag/v4.2.0) · [Changelog](CHANGELOG.md)

# Coding Flow 4.2 · Adaptive Balanced Routing

In Orca, **Astra 6.3** assesses a coding request, pairs writers with independent reviewers and verifies the frozen candidate before delivery. A known CLI fix with complete existing coverage can take the S route. M and L delegate implementation to Codex and ordinary non-UI review to AGY (`gemini-4-neon`) when AGY transfer is explicitly approved for the Run, falling back to Claude Sonnet when AGY is unapproved or unavailable.

**Policy 8 defaults** to `--profile standard`, delegated builds and Standard speed. `--profile economy` is opt-in per Run at `init`. **Neon review quality and Policy 8 token, time or quota savings have not been measured in live Runs; do not treat this routing as proven savings.**

[Quick start](#quick-start) · [Architecture](#architecture) · [Tier selection](#tier-selection) · [Economy profile and experiments](#economy-profile-and-experiments) · [Operation and recovery](#operation-and-recovery)

## Quick start

1. With Git and Node.js 22.20.0 or later installed, run this from the repository root.

   ```sh
   npx skills add ./skills --global --skill coding-flow --agent codex claude-code
   ```

   For a project-only install, run the command in the target project, replace `./skills` with the absolute path to this checkout's `skills` directory and omit `--global`. For offline installation, [verify the release checksums](docs/validation.md#verify-a-release-download).

2. Open the target Git project in Orca. Choose Codex **`gpt-6.3-astra` · `high`**. An existing `xhigh` session is also accepted. You need Python 3.10+, the Orca CLI and `orchestration` skill, and access to the models required for your task. AGY candidates (`--agent antigravity --model gemini-4-neon --effort high`, `gemini-4-hydrogen`) require explicit `--agy-approval <id>` at `init`. Fast requires an explicit request for the current task.

3. Describe the behavior and acceptance criteria together. Orca chats that map plain-text commands to skills also accept `/coding-flow`.

   ```text
   $coding-flow Reject empty or whitespace-only CLI labels with exit code 2.
   Preserve valid labels including outer spaces. Verify both cases with existing CLI checks.
   ```

> **Check permissions before starting in a restricted workspace.** The tested macOS `workspace-write` sandbox denied both Git metadata writes and access to the Orca runtime. [Private external storage](docs/validation.md#sandbox-storage-and-access--2026-12-14) addresses Git writes. Stop if the Orca connection returns `EPERM`.

## Architecture

[![Astra pairs each scope with an independent reviewer, records a frozen decision before worker-start, freezes the candidate tree, runs checks, collects required reviews and holds unresolved writes recorded in the Run index.](docs/assets/architecture.svg)](docs/assets/architecture.svg)

- **Coordinate.** Astra applies the [workflow policy](skills/coding-flow/workflow.yaml), evaluates candidates read-only (`flow route`) and freezes a `decision_id` + launch intent (`flow decide`) before every `worker-start`. At most three workers run concurrently.
- **Verify.** After the writer releases the scope, [flow.py](skills/coding-flow/scripts/flow.py) freezes the candidate's Git tree fingerprint and computes `candidate.diff` from `origin_tree`. No model may review its own changes (even at a different effort). Changes invalidate prior receipts.
- **Deliver.** Confirm approvals, checks, required reviews (computed from cumulative write history) and applicable QA. Return the result in the original chat only when `accept` reports `accepted: true`. External transfers, commits, pushes and deployments require separate approval.

## Tier selection

[![Check Critical risks first. Multiple scopes, a complex contract or unresolved design require L. Of the remaining tasks, only those meeting every S criterion take S. The rest take M.](docs/assets/routing.svg)](docs/assets/routing.svg)

These routes assume `--profile standard` with all experiments off. **Critical is an L task with extra safeguards.** Stop writes and reassess if risk increases. A Run cannot drop to a lower tier.

| Tier | Standard builder | Economy builder | Required review after checks |
| --- | --- | --- | --- |
| **S** | `gpt-6.2-sol medium` | `gemini-4-hydrogen high` (when AGY approved & verified ≤3 non-test files; else M) | Existing checks only. If Hydrogen wrote: add `claude-sonnet-5-5 high` |
| **M** | `gpt-6.3-astra medium` | `gpt-6.2-sol high` | `gemini-4-neon high` (if AGY approved & no AGY write; else `claude-sonnet-5-5 high`) |
| **L** | `gpt-6.3-astra high` | `gpt-6.2-sol xhigh` | `gemini-4-neon high` (if AGY approved & no AGY write; else `claude-sonnet-5-5 high`) |
| **M / L UI change** | Tier builder above | Tier builder above | `claude-sonnet-5-5 high` with [Playwright QA](skills/coding-flow/references/review-qa.md) |
| **Critical (L)** | `gpt-6.3-astra xhigh` | Not applicable (`gpt-6.3-astra xhigh`) | `claude-sonnet-5-5 high` (with UI QA if UI) and `claude-opus-5-5 high` |

Opus 5.5 `high` handles design only when a technical decision blocks L/Critical implementation (no fallback for Critical design). Optional support (`gpt-6.1-terra` visual capture prioritized over pre-build `gemini-4-hydrogen` explore for unknown-cause M/L) has no acceptance authority and skips when unavailable; only coordinator-reproduced `confirm_finding` turns a candidate to `FAIL`.

## Economy profile and experiments

- `--profile economy` is chosen at `flow init` and pinned in the Run binding. It cannot be combined with `inline_s`, `inline_m`, `parallel_review`, `delta_review` or `astra_build`. Any AGY write history also disables those experiments and excludes Gemini reviewers and optional support.
- All experiments (`astra_build`, `inline_s`, `inline_m`, `parallel_review`, `delta_review`) remain **off by default** and apply only to `--profile standard` without AGY writes. See [inline builds](skills/coding-flow/references/inline.md).

## Operation and recovery

The [conductor's](skills/coding-flow/references/conductor.md) `flow preflight` checks storage and snapshots without creating a Run. Confirmed `usage_limit_reached`, `spend_limit_reached` and `model_unavailable` denials are recorded by scope (`model`, `pool`, `provider`, `unknown`, `global`) and cleared only with new availability evidence. Generic `429` errors and network disconnects are not quota blocks. Codex shared-pool or unknown-scope Codex limits put the Run on `HOLD`.

| Status | Next action |
| --- | --- |
| `HOLD` | Resolve conductor quota blocks, unresolved launch intents, unresolved writes from another Run (see below), partial writes (`--continues` + `--continue-approval`, or verified `discard` at `origin_tree`), identity, approval or scope conflicts. |
| `BLOCKED` | Restore the missing prerequisite, such as a working environment or fresh QA evidence. |
| `FAIL` | Send consolidated findings (including coordinator-confirmed `confirm_finding` defects) to the same writer. Allow up to two fix rounds and verify each new candidate. |

**Unresolved-write guard.** Every Policy 8 Run in a Git repository is recorded in `<common>/coding-flow/run-index.json`. While a write or an unsettled build launch intent has not been accepted, continued or discarded, these commands return `HOLD`:

- `flow init` without `--continues`, even after switching worktrees, moving the repository or changing the evidence root.
- `flow init --continues` when an unresolved Run exists outside the parent's lineage.
- `flow candidate` and `flow accept` when another Run in the same worktree is unresolved.

Run one active Run per worktree and continue only the Run named in the `HOLD` message. Clear an unreadable index entry only with user approval via `flow index-resolve --run <id> --resolve-approval <id>`. Release a stale lock with `flow index-unlock --approval <id>` after confirming its owner process has exited. [The conductor](skills/coding-flow/references/conductor.md) covers recovery after moving the repository or a forced kill.

Finish existing Policy 7 Runs on `v4.1.0` and earlier Runs on their [original package, owner and workspace](skills/coding-flow/references/legacy.md). [Local metrics](skills/coding-flow/references/metrics.md) summarize verified usage records. The [validation notes](docs/validation.md) distinguish offline checks from unmeasured live verification.

[Skill](skills/coding-flow/SKILL.md) · [Worker packets](skills/coding-flow/references/packets.md) · [Diagram collection in HTML](docs/assets/coding-flow.html#architecture) · [MIT License](LICENSE)
