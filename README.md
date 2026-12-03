![coding-flow wordmark beside two task paths that rejoin at review](docs/assets/coding-flow-title.jpg)

[English](README.md) · [한국어](README.ko.md)

# Coding Flow

Give one coding request to an Astra coordinator in Orca. Astra owns the Run, assigns each Task to a Codex worker and checks the result. On the standard route, Opus designs the change, Sol reviews and tests the implementation, and a fresh session reviews the integrated code.

## Install and start

1. Install Coding Flow for Codex and Claude Code with Git and Node.js 22.20.0 or later.

   ```sh
   npx skills add soom-kang/coding-flow --global --skill coding-flow --agent codex claude-code
   ```

   To also review the design and code in company Gemini Web, install both skills in the same scope. The optional work skill reads the base skill's workflow policy.

   ```sh
   npx skills add soom-kang/coding-flow --global --skill coding-flow coding-flow-for-work --agent codex claude-code
   ```

   If Coding Flow is already installed globally, select just `--skill coding-flow-for-work` to add the work variant. To preview the choices, run `npx skills add soom-kang/coding-flow --list`.

   This command installs from the default branch (`main`). Run it again to update or switch an existing beta install to `main`. For a project-only install, run it in the project directory and omit `--global`. For a fixed release, download `coding-flow.zip` and its checksum manifest. [Latest stable release](https://github.com/soom-kang/coding-flow/releases/latest) · [Verifying a download](docs/validation.md#verify-a-release-download)

2. Open the target project in Orca. Start a **Codex Astra 6.2** chat and select **`xhigh`**. The workflow uses Orca's orchestration skill and CLI, a local Python 3 interpreter for the availability check, and provider access for the roles you run.

3. Invoke the skill explicitly. In Codex, use `$coding-flow`. In an Orca chat configured to route plain-text flow commands, you can also use `/coding-flow`.

   ```text
   $coding-flow Fix the CLI so a blank label returns a validation error.
   Keep valid labels working and test both cases through the CLI.
   ```

A small, reversible change with a known fix and a clear check can go to one Sol worker. Astra checks the result. If you explicitly request a design or independent review, the corresponding stage runs.

To use the work variant, invoke `$coding-flow-for-work` in the same kind of Orca chat. It uses a separate conversation for each review in your signed-in company Chrome profile. A Chrome-capable desktop can submit and collect the reviews automatically. You can also submit the prepared request in Chrome and return the saved reply. [Work workflow and prerequisites](skills/coding-flow-for-work/SKILL.md)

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

### When Opus is unavailable

Only design and independent review can switch from Opus 5.5 to a fresh Astra 6.2 worker at the same effort, after confirmed usage or spend exhaustion or explicit model unavailability. Unknown availability selects Opus first. Switching after launch uses the Task’s one recovery allowance. A blocked Sol first review holds the standard route. The final reviewer uses a session distinct from every earlier participant. [Availability and recovery](skills/coding-flow/references/opus-fallback.md)

## Working in one Run

Each Task has one active implementer. Independent writes can run in parallel in separate Orca worktrees with matching inputs and disjoint write scopes. Dependencies, overlapping changes and shared-folder writes run in order.

To resume, return to the original coordinator with the Run ID. An unknown launch response requires checking the existing Dispatch before starting again. Once the failure cause is resolved and worker exit is confirmed, Astra checks the existing output and reserves at most one automatic retry on the same Task. If Orca returned the Task to `ready`, Astra starts a new Dispatch on it. An eligible `failed` or `blocked` Task uses `--retry-of`. If a required provider is unavailable, the coordinator records the blocker. Pushes and deployments require the user's explicit approval for the destination.

Release `v1.0.0` ships workflow policy 2 for new Runs. A Run started under policy 1 resumes with its original coordinator and the bundled beta.2 policy. [Previous Run policy](skills/coding-flow/references/v1/entry.md)

If you used an earlier `codex-flow` or `roleflow`, keep its original entry and role files for unfinished Runs. [Scheduling details](skills/coding-flow/references/scheduling.md) · [Review and recovery](skills/coding-flow/references/review-recovery.md)

[Model settings](skills/coding-flow/workflow.yaml) · [Validation and limitations](docs/validation.md) · [Changelog](CHANGELOG.md) · [MIT license](LICENSE)
