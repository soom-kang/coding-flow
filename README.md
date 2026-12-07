![coding-flow wordmark beside two task paths that rejoin at review](docs/assets/coding-flow-title.jpg)

[English](README.md) · [한국어](README.ko.md)

# Coding Flow

Give one coding request to an Astra coordinator in Orca. Astra assigns native Tasks by change type, verifies the integrated candidate and returns code and documents in the original chat.

## Install and start

1. From this checkout, install Coding Flow for Codex and Claude Code with Git and Node.js 22.20.0 or later.

   ```sh
   npx skills add ./skills --global --skill coding-flow --agent codex claude-code
   ```

   To install the published v3.0.0 package, replace `./skills` with `https://github.com/soom-kang/coding-flow/tree/v3.0.0/skills/coding-flow`. For a project-only install, run the command in the target project and omit `--global`. For offline installation, use the bundle and checksum manifest from the matching release. [Verifying a download](docs/validation.md#verify-a-release-download)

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
| UI/UX | Astra baseline; approved Sonnet high for UI design in balanced | Defines behavior, screen states and accessibility for UI changes. |
| Implementation | Sol or Astra, selected by the approved task type and risk | Normal bounded work may use Sol medium. High-impact structural and operations work requires Astra xhigh. |
| Test code | Sol high baseline; typed balanced route when eligible | Adds or updates applicable tests. |
| Independent review | Fresh Astra xhigh | Reviews the frozen integrated candidate. |
| Browser QA | Fresh Sonnet 5.5 high · Playwright CLI | Exercises changed browser behavior on the frozen candidate. A verified denial can route the same QA Task to fresh GPT-6.1 Sol high. |
| Documentation | Sol medium baseline; typed balanced route when eligible | Writes or updates the delivery document, using `write-me` for Korean. |

[Task routing](skills/coding-flow/references/task-routing.md) · [Browser tests](skills/coding-flow/references/browser-test.md) · [Final documentation](skills/coding-flow/references/delivery-v3.md)

For Browser QA, use an approved local Playwright CLI and browser on the Orca execution host. Check their versions and permissions before assigning QA. The project-owned CLI is sufficient when it supports the needed commands. Use the existing Claude Code or Codex subscription. Standard speed is the default. Fast requires an explicit request in the current task prompt and verified support within the subscription.

[Role model table](skills/coding-flow/references/role-model-routing.md) · [Candidate evidence](skills/coding-flow/references/candidate-evidence.md)

## Working in one Run

Each Task has one active implementer. Independent writes can run in parallel in separate Orca worktrees with matching inputs and disjoint write scopes. Dependencies, overlapping changes and shared-folder writes run in order.

To resume, return to the original coordinator with the Run ID. An unknown launch response requires checking the existing Dispatch before starting again. Once the failure cause is resolved and worker exit is confirmed, Astra checks the existing output and reserves at most one automatic retry on the same Task. If Orca returned the Task to `ready`, Astra starts a new Dispatch on it. An eligible `failed` or `blocked` Task uses `--retry-of`. If a required provider is unavailable, the coordinator records the blocker. Pushes and deployments require the user's explicit approval for the destination.

New Runs from this checkout default to **Policy 5 balanced**. A bounded CRUD Task can launch Sol medium when the capability is verified. A cross-provider route needs explicit approval for the Task's data and destination. Ask for `shadow` when starting a new Run to keep the Policy 4 native assignment and record the recommendation alongside it. Each Run pins the selected mode and digests. The required fresh Astra xhigh review, Browser QA, Orca recovery and manual-only Qwen log-summary plan retain their procedures. Inspect `baseline_route`, `recommendation`, `effective_route` and the actual provider turn receipt when comparing launches. [Router and offline example](skills/coding-flow/references/adaptive-router.md) · [Local resource criteria](skills/coding-flow/references/local-runtime.md)

Resume with the original owner and workspace using the recorded [Policy 1](skills/coding-flow/references/v1/entry.md), [Policy 2](skills/coding-flow/references/v2/entry.md), [Policy 3](skills/coding-flow/references/v3/entry.md) or [Policy 4](skills/coding-flow/references/v4/entry.md) entry. New Runs can explicitly select Policy 4. The published v2.1.0 base download contains Policy 4.

If you used an earlier `codex-flow` or `roleflow`, keep its original entry and role files for unfinished Runs. [Scheduling details](skills/coding-flow/references/scheduling.md) · [Review and recovery](skills/coding-flow/references/review-recovery.md)

[Model settings](skills/coding-flow/workflow.yaml) · [Validation and limitations](docs/validation.md) · [Changelog](CHANGELOG.md) · [MIT license](LICENSE)
