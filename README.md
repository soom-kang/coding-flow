![Coding Flow wordmark with two paths converging at review](docs/assets/coding-flow-title.jpg)

**English** · [한국어](README.ko.md) · [Download v4.1.0](https://github.com/soom-kang/coding-flow/releases/tag/v4.1.0) · [Changelog](CHANGELOG.md)

# Coding Flow 4.1 · Adaptive Lean Plus

In Orca, **Astra 6.3** assesses a coding request, assigns the work and checks the result. A known CLI fix with complete test coverage can take the S route. If that same fix needs a new test file, it moves to at least M and gets an independent review.

**Policy 7 defaults** to delegated builds and Standard speed. Direct S/M builds are off by default. The live comparison is incomplete, so token and time savings remain unverified.

[Quick start](#quick-start) · [Architecture](#architecture) · [Tier selection](#tier-selection) · [Experiments](#experiments) · [Operation and recovery](#operation-and-recovery)

## Quick start

1. With Git and Node.js 22.20.0 or later installed, run this from the repository root.

   ```sh
   npx skills add ./skills --global --skill coding-flow --agent codex claude-code
   ```

   For a project-only install, run the command in the target project, replace `./skills` with the absolute path to this checkout's `skills` directory and omit `--global`. For offline installation, [verify the release checksums](docs/validation.md#verify-a-release-download).

2. Open the target Git project in Orca. Choose Codex **`gpt-6.3-astra` · `high`**. An existing `xhigh` session is also accepted. You need Python 3.10+, the Orca CLI and `orchestration` skill, and access to the models required for your task. Fast requires an explicit request for the current task.

3. Describe the behavior and acceptance criteria together. Orca chats that map plain-text commands to skills also accept `/coding-flow`.

   ```text
   $coding-flow Reject empty or whitespace-only CLI labels with exit code 2.
   Preserve valid labels including outer spaces. Verify both cases with existing CLI checks.
   ```

> **Check permissions before starting in a restricted workspace.** The tested macOS `workspace-write` sandbox denied both Git metadata writes and access to the Orca runtime. [Private external storage](docs/validation.md#sandbox-storage-and-access--2026-12-14) addresses Git writes. Stop if the Orca connection returns `EPERM`.

## Architecture

[![Astra delegates each scope. After checks on a frozen candidate, S goes to acceptance while M and L require independent review.](docs/assets/architecture.svg)](docs/assets/architecture.svg)

- **Coordinate.** Astra applies the [workflow policy](skills/coding-flow/workflow.yaml) and assigns one writer per scope. At most three workers run concurrently.
- **Verify.** After the writer releases the scope, [flow.py](skills/coding-flow/scripts/flow.py) freezes the candidate's Git tree fingerprint. Checks and reviews must refer to that same fingerprint. Changes invalidate the previous result.
- **Deliver.** Confirm approvals, checks, required reviews and applicable QA. Return the result in the original chat only when `accept` reports `accepted: true`. External transfers, commits, pushes and deployments require separate approval.

## Tier selection

[![Check Critical risks first. Multiple scopes, a complex contract or unresolved design require L. Of the remaining tasks, only those meeting every S criterion take S. The rest take M.](docs/assets/routing.svg)](docs/assets/routing.svg)

These routes assume all experiments are off. **Critical is an L task with extra safeguards.** Stop writes and reassess if risk increases. A Run cannot drop to a lower tier.

| Tier | Selection criteria | Builder | Required review after checks |
| --- | --- | --- | --- |
| **Critical (L)** | Structural refactoring, authentication, billing, permissions, Kubernetes operations, data migration or loss, concurrency, privacy exposure or permission boundaries | Astra 6.3 `xhigh` | Independent Sonnet 5.5 and Opus 5.5 reviews, both `high` |
| **L** | Multiple write scopes, a complex contract or an unresolved design decision | Sol 6.2 `high` | Sonnet 5.5 `high` |
| **S** | Known low-risk fix, one scope, up to three files and complete existing deterministic checks. No feature, UI change, new tests or complex logic | Sol 6.2 `medium` | No separate reviewer |
| **M** | Below L and missing any S criterion. Examples include a feature, unknown cause, coverage gap or change to test expectations | Sol 6.2 `high` | Sonnet 5.5 `high` |

Opus 5.5 `high` handles design only when a technical decision blocks implementation. Changes to UI behavior require [Playwright QA](skills/coding-flow/references/review-qa.md). Critical work goes on hold if either reviewer is unavailable.

## Experiments

All experiments default to off. Supply `--experiment` once per option at `flow init`.

| Option | Behavior and limits |
| --- | --- |
| `astra_build` | Use Astra 6.3 for ordinary delegated builds. Effort is `medium`, rising to `high` for L, unknown causes or complex logic. Critical stays at `xhigh`. |
| `inline_s` / `inline_m` | Enable the matching tier alongside `astra_build` to let an eligible Astra coordinator implement directly. M still requires independent review. |
| `parallel_review` | Request both Critical reviews concurrently. Both verdicts remain mandatory. |
| `delta_review` | Supply changes since the prior candidate for eligible repeat reviews. Full review remains the default. |

[Direct builds](skills/coding-flow/references/inline.md) require a trusted single-user local workspace, one write scope, reusable context, verified identity and approval. S requires explicit production file paths. A verification gap or long context routes work to a delegate. Unclear identity or approval puts the Run on hold.

## Operation and recovery

The [conductor's](skills/coding-flow/references/conductor.md) `flow preflight` checks storage and snapshots without creating a Run. If you set `CODING_FLOW_EVIDENCE_ROOT`, resume with the same private directory. The repository's [P4 guard](scripts/p4.py) is only for separately approved comparisons.

| Status | Next action |
| --- | --- |
| `HOLD` | Resolve uncertainty about identity, approval or scope before proceeding. |
| `BLOCKED` | Restore the missing prerequisite, such as a working environment or fresh QA evidence. |
| `FAIL` | Send consolidated findings to the same writer. Allow up to two fix rounds and verify each new candidate. |

Resume existing Runs with their [original package, owner and workspace](skills/coding-flow/references/legacy.md). [Local metrics](skills/coding-flow/references/metrics.md) summarize verified usage records. The [validation notes](docs/validation.md) distinguish offline checks from live evidence.

[Skill](skills/coding-flow/SKILL.md) · [Worker packets](skills/coding-flow/references/packets.md) · [Diagram collection in HTML](docs/assets/coding-flow.html#architecture) · [MIT License](LICENSE)
