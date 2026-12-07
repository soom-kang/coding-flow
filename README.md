![coding-flow wordmark beside two task paths that rejoin at review](docs/assets/coding-flow-title.jpg)

[English](README.md) · [한국어](README.ko.md)

# Coding Flow

Give one coding request to an Astra coordinator in Orca. Astra assigns Tasks by change type, verifies the integrated candidate and returns code and documents in the original chat. The base workflow runs locally.

## Install and start

1. Install Coding Flow for Codex and Claude Code with Git and Node.js 22.20.0 or later.

   ```sh
   npx skills add soom-kang/coding-flow --global --skill coding-flow --agent codex claude-code
   ```

   To pin this release, use `https://github.com/soom-kang/coding-flow/tree/v2.1.0/skills/coding-flow` as the install source. Omit `--global` for a project-only installation. For offline installation use the release's `coding-flow.zip` and `package-manifest.json`. [Verifying a download](docs/validation.md#verify-a-release-download)

2. Open the target project in Orca. Start a **Codex Astra 6.2** chat and select **`xhigh`**. The workflow uses Orca's orchestration skill and CLI, a local Python 3 interpreter for the availability check, and provider access for the roles you run.

3. Invoke the skill explicitly. In Codex, use `$coding-flow`. In an Orca chat configured to route plain-text flow commands, you can also use `/coding-flow`.

   ```text
   $coding-flow Fix the CLI so a blank label returns a validation error.
   Keep valid labels working and test both cases through the CLI.
   ```

For bounded changes with a known solution, Astra can accept the plan inline. The applicable implementation, review, browser test and delivery steps still run.

## Who does what

| Stage | Model and effort | Result |
| --- | --- | --- |
| Run and technical acceptance | Codex Astra 6.2 · xhigh | Assigns Tasks and accepts the exact tested candidate. |
| Planning and architecture | Claude Opus 5.5 · high or xhigh | Defines contracts and acceptance checks. A verified denial can route design to a fresh Astra at the same effort. |
| UI/UX | Codex Astra · adaptive | Defines behavior, screen states and accessibility for UI changes. |
| Implementation | Sol xhigh / Astra xhigh | Sol takes standard features and routine Kubernetes changes. Astra takes structural refactors and complex Kubernetes changes. |
| Test code | Sol high | Adds or updates applicable tests. |
| Independent review | Fresh Astra xhigh | Reviews the frozen integrated candidate. |
| Browser QA | Fresh Sonnet 5.5 high · Playwright CLI | Exercises changed browser behavior on the frozen candidate. A verified denial can route the same QA Task to fresh GPT-6.1 Sol high. |
| Documentation | Sol medium | Writes or updates the delivery document, using `write-me` for Korean. |

[Task routing](skills/coding-flow/references/task-routing.md) · [Browser tests](skills/coding-flow/references/browser-test.md) · [Final documentation](skills/coding-flow/references/delivery-v3.md)

For Browser QA, use an approved local Playwright CLI and browser on the Orca execution host. Check their versions and permissions before assigning QA. The project-owned CLI is sufficient when it supports the needed commands. Use the existing Claude Code or Codex subscription. Standard speed is the default. Fast requires an explicit request in the current task prompt and verified support within the subscription.

## Working in one Run

Each Task has one active implementer. Independent writes can run in parallel in separate Orca worktrees with matching inputs and disjoint write scopes. Dependencies, overlapping changes and shared-folder writes run in order.

To resume, return to the original coordinator with the Run ID. An unknown launch response requires checking the existing Dispatch before starting again. Once the failure cause is resolved and worker exit is confirmed, Astra checks the existing output and reserves at most one automatic retry on the same Task. If Orca returned the Task to `ready`, Astra starts a new Dispatch on it. An eligible `failed` or `blocked` Task uses `--retry-of`. If a required provider is unavailable, the coordinator records the blocker. Pushes and deployments require the user's explicit approval for the destination.

New Runs from this source use policy 4. Resume earlier Runs with [policy 1](skills/coding-flow/references/v1/entry.md), [policy 2](skills/coding-flow/references/v2/entry.md) or [policy 3](skills/coding-flow/references/v3/entry.md) and their original coordinator and workspace. The archived policy 3 keeps its original browser procedure. The last published policy 3 base package is `v2.0.1`.

If you used an earlier `codex-flow` or `roleflow`, keep its original entry and role files for unfinished Runs. [Scheduling details](skills/coding-flow/references/scheduling.md) · [Review and recovery](skills/coding-flow/references/review-recovery.md)

[Model settings](skills/coding-flow/workflow.yaml) · [Validation and limitations](docs/validation.md) · [Changelog](CHANGELOG.md) · [MIT license](LICENSE)
