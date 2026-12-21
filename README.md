# ![Coding Flow](docs/assets/coding-flow-title-v5.png)

[한국어 안내](README.ko.md) · [Operating rules](skills/coding-flow/SKILL.md) · [Diagrams](docs/assets/coding-flow.html) · [Changelog](CHANGELOG.md) · [Document index](#document-index)

Coding Flow coordinates coding tasks in a local Orca Git worktree. A Planner decides what to build, a separate Coder edits the project, and an independent Reviewer checks the result. The Lead reports what changed, what passed and what remains uncertain.

**5.0.0 · `adaptive-planning-v1`** uses native Orca tasks. The Lead records decisions in the conversation. There is no separate Python runner enforcing these rules.

## Start a task

1. Install the [skill folder](skills/coding-flow) under `~/.agents/skills/coding-flow`. For an existing installation, follow the [upgrade steps](#upgrade-without-interrupting-a-run) first.
2. Open the target Git worktree in Orca. Check that the `orca-cli` and `orchestration` skills, Codex and Claude are available. Choose GPT-6.3 Astra **high** as Lead. An existing **xhigh** session also qualifies.
3. In a fresh session, give the command a concrete outcome and a boundary.

> $coding-flow Add a status filter to the orders page. Keep the selected filter on reload. Leave the API unchanged.

The Lead asks Opus for an independent draft while preparing its own, then gives the Coder one plan. This UI change requires both code review and a separate browser check. Asking how the command works starts no Run.

## Who does what

![The Lead combines plans, delegates implementation and collects independent review and any required QA.](docs/assets/architecture.svg)

| Decision | Assignment |
| --- | --- |
| Known low-risk copy, style or bug fix with a settled solution | Astra plans alone. UI changes still get QA. |
| Other work | Opus 5.5 drafts alongside Astra at medium, or high for complex, structural or Critical work. |
| Technical decision still blocking implementation | A fresh Opus 5.5 high Architect resolves it. |
| Implementation | Use the first matching rule in the chart below. Only the Coder writes code. |
| Ordinary non-UI review | Neon 4 high requires explicit transfer approval for this Run and verified settings. Otherwise use Sonnet 5.5 high. |
| UI review | Sonnet 5.5 high. |
| Critical review | Both Sonnet 5.5 high and Opus 5.5 high must pass, including for UI. |
| Any UI or uncovered key journey | Separate Sonnet 5.5 high QA session. |

![Coder selection in priority order. Critical uses Astra xhigh, complex work or infrastructure uses Astra high, solo fixes use Sol medium, other work uses Astra medium.](docs/assets/routing.svg)

Payment, settlement, identity, access, data loss, concurrency, integrity and major operational impact take priority as Critical. Cross-layer changes, multiple state transitions or partial-failure recovery count as complex.

## Evidence and decisions

**Default to zero new tests or verification scripts.** Use the smallest sufficient check for each criterion and keep mandatory checks. Only an explicit request, a mandatory rule or an otherwise unverifiable important risk or real regression can justify new code. The Coder explains the gap and extends an existing case first. Missing tests alone do not prove a defect.

| Signal | What happens next |
| --- | --- |
| `worker_done` | The Lead reads the report. A successful Task may still report a defect. |
| `FAIL` | The Lead bundles confirmed issues for the assigned Coder. Two rounds total, including QA and successor Runs. |
| `HOLD` | Preserve work and wait for a decision. Examples include increased risk, partial writes and unresolved disagreement. |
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
| Architecture | [Standalone HTML](docs/assets/coding-flow.html) · [English SVG](docs/assets/architecture.svg) · [한국어 SVG](docs/assets/architecture-ko.svg) |
| Coder selection | [English SVG](docs/assets/routing.svg) · [한국어 SVG](docs/assets/routing-ko.svg) |
| Design and implementation | [Design r2 and review notes](docs/superpowers/specs/2026-12-21-adaptive-planning-design-r2.md) · [Original r1](docs/superpowers/specs/2026-12-21-adaptive-planning-design.md) · [Implementation record](docs/superpowers/plans/2026-12-21-adaptive-planning.md) |
| Version history | [Changelog](CHANGELOG.md) · [Previous proposals, plans and handoffs](docs/archive.md) |
| License | [Repository](LICENSE) · [Skill](skills/coding-flow/LICENSE) |
