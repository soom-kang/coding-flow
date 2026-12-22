# ![Coding Flow](docs/assets/coding-flow-title-v5.png)

[한국어 안내](README.ko.md) · [Operating rules](skills/coding-flow/SKILL.md) · [Architecture](docs/assets/coding-flow.html#en) · [Changelog](CHANGELOG.md) · [Document index](#document-index)

Coding Flow coordinates coding tasks in a local Orca Git worktree. The Lead plans the work, a Coder implements it, and independent reviewers check the result. The Lead reports changes, evidence and remaining limitations in the original conversation.

**v5.0.1** uses Claude Opus 5.6 and Sonnet 5.6 with the same roles and effort levels as before. The `adaptive-planning-v1` policy runs through native Orca tasks. The Lead records decisions in chat. No separate Python runner enforces the rules.

## Start a task

1. Install the [skill folder](skills/coding-flow) under `~/.agents/skills/coding-flow`. For an existing installation, follow the [upgrade steps](#upgrade-without-interrupting-a-run) first.
2. Open the target Git worktree in Orca. Check that the `orca-cli` and `orchestration` skills, Codex and Claude are available. Confirm that Orca lists `claude-opus-5-6` and `claude-sonnet-5-6` for the workspace.
3. Select GPT-6.3 Astra **high** as Lead. An existing **xhigh** session also qualifies.
4. Describe the outcome you want and what should stay unchanged.

> $coding-flow Add a status filter to the orders page. Keep the selected filter on reload. Leave the API unchanged.

Astra and Opus 5.6 draft plans independently. The Lead combines them into one plan for the Coder. A Sonnet 5.6 reviewer checks the code. A separate Sonnet 5.6 QA session selects a status, reloads the page and checks the selection.

For a settled low-risk button label change, the Lead plans alone. UI review and QA still apply. Asking how the command works starts no Run.

## Who does what

![Coding Flow v5.0.1. The Lead plans and delegates to a Coder. Independent review and any required QA precede acceptance. Confirmed defects return to the Coder for up to two rounds.](docs/assets/architecture.svg)

[Full-size diagram](docs/assets/architecture.svg) · [Bilingual HTML](docs/assets/coding-flow.html#en) · [Coder decision tree](docs/assets/routing.svg)

### Planning and review

| Role | When | Model | Effort |
| --- | --- | --- | --- |
| Lead | Scope, plan, assign work and decide acceptance | GPT-6.3 Astra | `high` or existing `xhigh` |
| Planner Partner | All work except settled low-risk copy, style or bug fixes | Claude Opus 5.6 | `medium` by default, `high` for complex, structural or Critical work |
| Architect | A technical decision still blocks implementation after planning | Claude Opus 5.6 | `high` |
| Reviewer | All Critical work, including UI. Both reviewers must approve. | Claude Sonnet 5.6 + Claude Opus 5.6 | `high` each |
| Reviewer | Other UI changes | Claude Sonnet 5.6 | `high` |
| Reviewer | Other non-UI changes | Gemini 4 Neon or Claude Sonnet 5.6 | `high` |
| QA | Any UI change or a key user or cross-system journey that existing checks miss | Claude Sonnet 5.6 in a separate session | `high` |

**Critical UI changes require three independent PASS verdicts.** Sonnet and Opus each review the code. A separate Sonnet QA session checks behavior on the same frozen change.

To use Gemini, obtain explicit user approval to transfer data to Google Antigravity (AGY), including workspace access. Record that approval when creating the Run and verify the settings before launch. If either condition is unmet or Neon is unavailable, choose Sonnet before sharing any data.

### Choosing the Coder

Only the Coder writes code. Apply the first matching rule from top to bottom.

| Priority | Condition | Model | Effort |
| --- | --- | --- | --- |
| 1 | Critical | GPT-6.3 Astra | `xhigh` |
| 2 | Complex work or infrastructure | GPT-6.3 Astra | `high` |
| 3 | The Lead planned alone | GPT-6.2 Sol | `medium` |
| 4 | All other work | GPT-6.3 Astra | `medium` |

Payment, settlement, identity, access, data loss, concurrency, integrity and major operational impact take priority as Critical. Cross-layer changes, multiple state transitions or partial-failure recovery count as complex.

## Evidence and decisions

**Default to zero new tests or verification scripts.** Use the smallest sufficient check for each criterion and keep mandatory checks. Only an explicit request, a mandatory rule or an otherwise unverifiable important risk or real regression can justify new code. The Coder explains the gap and extends an existing case first. Missing tests alone do not prove a defect.

| Signal | What happens next |
| --- | --- |
| `worker_done` | The Lead reads the report. A successful Task may still report a defect. |
| `FAIL` | The Lead bundles confirmed issues for the assigned Coder. After each fix, freeze the change again and renew all required verdicts. The two-round limit includes QA and successor Runs. |
| `HOLD` | Preserve work and wait for a decision. Examples include increased risk, partial writes, unresolved disagreement and exhausted fix rounds. |
| `BLOCKED` | Restore the missing role, environment or evidence and resume that step. |
| `accepted: true` | The same frozen change meets every criterion and required check, all required reviewers and QA passed, and no issues remain. |

`flow accept` names the Lead’s decision in chat. Do not run it in a shell. The skill does not automatically commit, push or deploy.

## Upgrade without interrupting a Run

List local Runs, then substitute each relevant ID in the second command.

```sh
orca orchestration run-list --environment local --json
orca orchestration run-show --id ID --environment local --json
```

If an existing Run needs the installed version or its status is unclear, defer replacement. Resume it with its original owner, worktree and package. Otherwise move the old folder outside skill discovery to an unused location such as `~/coding-flow-backups/previous`. Copy the new folder without merging and start a fresh session.

## Document index

| Need | Open |
| --- | --- |
| Usage and examples | [한국어 가이드](README.ko.md) · [Run a task](#start-a-task) |
| Execution contract | [SKILL.md](skills/coding-flow/SKILL.md) · [Launcher metadata](skills/coding-flow/agents/openai.yaml) |
| Architecture | [Standalone HTML](docs/assets/coding-flow.html#en) · [English SVG](docs/assets/architecture.svg) · [한국어 SVG](docs/assets/architecture-ko.svg) |
| Coder selection | [English SVG](docs/assets/routing.svg) · [한국어 SVG](docs/assets/routing-ko.svg) |
| v5.0.1 design and implementation | [Claude 5.6 and the integrated diagram](docs/superpowers/specs/2026-12-22-claude-5-6-design.md) · [Implementation plan](docs/superpowers/plans/2026-12-22-claude-5-6.md) |
| Version history | [Changelog](CHANGELOG.md) · [Previous proposals, plans and handoffs](docs/archive.md) |
| License | [Repository](LICENSE) · [Skill](skills/coding-flow/LICENSE) |
