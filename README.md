![coding-flow wordmark beside two task paths that rejoin at review](docs/assets/coding-flow-title.jpg)

[English](README.md) · [한국어](README.ko.md)

# Coding Flow

Give one coding request to an Astra coordinator in Orca. Astra owns the Run, splits the work into Tasks and assigns a Codex worker to each one. For changes that need design and independent review, Opus designs first and a fresh Opus session reviews the integrated code.

## Install and start

1. With Git and Node.js 22.20.0 or later, run this command to install Coding Flow beta.2 globally for Codex and Claude Code, or to upgrade an existing global installation.

   ```sh
   npx skills@1.7.2 add https://github.com/soom-kang/coding-flow/tree/v0.1.0-beta.2 --global --skill coding-flow --agent codex claude-code --copy
   ```

   For a project-only install, run the command in the project directory and omit `--global`. The [release downloads](https://github.com/soom-kang/coding-flow/releases/tag/v0.1.0-beta.2) also include a ZIP. For a manual global install, extract its inner `coding-flow/` directory into `~/.agents/skills/` and make the same skill available under `~/.claude/skills/`.

2. Open your target project in Orca. Start a **Codex Astra 6.2** chat and select **`xhigh`**. You need Orca's orchestration skill and CLI, plus provider access to the models and efforts below. Installation does not configure provider accounts or change your approval settings.

3. Invoke the skill explicitly. In Codex, use `$coding-flow`. In an Orca chat configured to route plain-text flow commands, you can also use `/coding-flow`.

   ```text
   $coding-flow Fix the CLI so a blank label returns a validation error.
   Keep valid labels working and test both cases through the CLI.
   ```

A small, reversible change with a known fix and a clear check can go to one Sol worker. Astra checks the result. If you explicitly request a design or independent review, the corresponding stage runs.

## Who does what

| Stage | Model and effort | Result |
| --- | --- | --- |
| Run ownership | Codex Astra 6.2 · xhigh | Owns the Run and assigns, retries and accepts Tasks. |
| Discovery | Codex Sol 6.2 · high | Locates the affected code, contracts and tests. |
| Design | Claude Opus 5.5 · high or xhigh | Proposes the architecture and acceptance criteria. |
| Plan validation | Astra coordinator · xhigh | Checks the design, dependencies and write scopes before assigning implementers. |
| Implementation | Codex Sol 6.2 · medium/high/xhigh, or Codex Astra 6.2 · xhigh | Sol handles bounded work. Astra handles difficult changes such as concurrency or interacting contracts. |
| First review | Fresh Codex Sol 6.2 · xhigh | Reviews and tests the integrated candidate. |
| Independent review | Fresh Claude Opus 5.5 · high or xhigh | Reviews the original requirements, accepted criteria and exact candidate in a session separate from the planner. |
| Resolution | Codex workers under Astra | Apply fixes, rerun affected checks and report which version was reviewed. |

## Working in one Run

Each Task has one active implementer. Independent writes can run in parallel in separate Orca worktrees with matching inputs and disjoint write scopes. Dependencies, overlapping changes and shared-folder writes run in order.

To resume, return to the original coordinator with the Run ID. An unknown launch response requires checking the existing Dispatch before starting again. Once the failure cause is resolved and worker exit is confirmed, Astra checks the existing output and reserves at most one automatic retry on the same Task. If Orca returned the Task to `ready`, Astra starts a new Dispatch on it. An eligible `failed` or `blocked` Task uses `--retry-of`. If a required provider is unavailable, the coordinator records the blocker. Pushes and deployments require the user's explicit approval for the destination.

If you used an earlier `codex-flow` or `roleflow`, keep its original entry and role files for unfinished Runs. The beta package supplies the current workflow. [Scheduling details](skills/coding-flow/references/scheduling.md) · [Review and recovery](skills/coding-flow/references/review-recovery.md)

[Model settings](skills/coding-flow/workflow.yaml) · [Validation and limitations](docs/validation.md) · [Changelog](CHANGELOG.md) · [MIT license](LICENSE)
