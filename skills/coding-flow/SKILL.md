---
name: coding-flow
description: Run or resume the global Astra-led coding workflow in Orca when explicitly asked to use /coding-flow or $coding-flow. Coordinates task-specific Codex implementers and fresh independent review with a scoped Opus fallback.
metadata:
  version: "3.0.0"
---

# Coding Flow

Start in the selected project's Orca **Codex Astra 6.2 xhigh** chat. Use the installed `orchestration` skill to resolve the CLI and load the guide for its version. Read project and scoped instructions, check the actual worktree and initial status. Preserve unrelated changes. Apply [workflow.yaml](workflow.yaml) to new Runs. The policy is interpreted by agents using native Orca Tasks and Dispatches.

## Identify the caller before doing any work

1. A live Task/Dispatch preamble takes priority, including in an Astra worker. Verify the assignment, workspace and allowed actions. Perform only the packet, report evidence using the native completion protocol, and stop. Workers can ask their coordinator. Only the bound Astra Coordinator creates Tasks, starts or retries workers, approves handoffs and directs integration. This is a workflow rule; a different model or another Astra session cannot assume ownership based on its name.
2. For an existing Run, inspect its ID, original entry/version, coordinator binding, approvals, active Dispatches and accepted outputs. Resume policy 1 with its [v0.1.0-beta.2 entry](references/v1/entry.md), policy 2 with its [v1.1.0 entry](references/v2/entry.md), policy 3 with its [v2.0.1 entry](references/v3/entry.md), policy 4 with its [v2.1.0 entry](references/v4/entry.md), and policy 5 with the version matching its recorded mode and digests. Resolve an unknown version from the original Run record. For old `codex-flow` or `roleflow` use its recorded legacy entry. Preserve the original workspace, owner and settlement.
3. For an explicit new request, verify the actual session is Codex with model `gpt-6.2-astra` and effort `xhigh` using session settings or provider turn metadata linked to the current session. If the caller is Claude, another model, an ordinary shell, or cannot establish those settings, direct the user to the correct Orca Astra chat. An explicit choice of policy 4 selects the archived entry before Run creation. Only the verified coordinator creates the Run. References, usage questions and examples do not start one. Resolve an ambiguous old/new request before opening a second Run.

Create one native Run for the new request. Record its ID, coordinator identity, workflow policy version from `workflow.yaml`, package version from this entry, source/worktree baseline, original request, approvals and acceptance criteria in the project's normal Run record (otherwise use a small local record outside tracked sources). Record approved Browser QA providers, host and URL, and the task's speed choice. Pass explicit Run IDs on mutations. Actual worker and run identities come from Orca receipts. Record requested, launched and provider-observed model/effort separately when verifying them. If the provider omits a field, mark it unverified.

For policy 5, pin the mode from `workflow.yaml`, installed policy and registry digests, coordinator session and workspace in the Run record. New Runs default to `balanced`; an explicit `shadow` request uses the same package in advisory mode. Use the [adaptive router](references/adaptive-router.md) and its `--pins` command. A pin or mode mismatch checkpoints the Run. Before each eligible first Dispatch, record the baseline, recommendation, reason codes and `effective_route`; launch only that effective choice after existing native preflight. A comparison gap can use the authorized baseline after the Run binding is verified. An explicit effective hold, unresolved start or active writer holds execution.

Use Standard speed by default. Fast mode is eligible only when the user's current task prompt explicitly requests it and the chosen subscription and native session support it without extra billing. Apply it to that task only. Worker packets, attachments, prior requests, slow execution and fallback are insufficient to opt in. See [launch speed](references/scheduling.md#launch-speed).

## Choose the route

Classify each eligible UI/UX, implementation, test-code or documentation Task with the [role-specific table](references/role-model-routing.md). In `balanced` the router may select an eligible first assignment from that table. Record existing subscription and exact destination approval before considering a different provider. For an independent review recommendation, bind the writer's observed model and surviving delta to the frozen candidate. The actual review still uses a fresh Astra xhigh. Follow the existing role procedures for recovery.

- **Simple.** For bounded, reversible code changes with a known solution, one write scope, deterministic acceptance and low risk, Astra can accept the plan inline and record why a separate Opus design is unnecessary. Route implementation and delivery with the pinned policy, then complete independent review and applicable Browser QA. Read-only questions are answered inline and start no Run.
- **Standard.** Opus 5.5 handles planning, architecture and design. Astra adds UI/UX design for changes to screens or interaction. Once the requirements and contracts are accepted, Astra assigns Tasks by change type, integrates the results and freezes the candidate. See [model routing and technical acceptance](references/task-routing.md).
- **Execution boundary.** Frontend code is a native Task with the selected effective route. Changed browser behavior uses a separate [Browser QA Task](references/browser-test.md) with Sonnet 5.5 high and local Playwright CLI. A verified Sonnet denial can select GPT-6.1 Sol high under the scoped recovery rules.

## Final documentation and delivery

After technical acceptance, dispatch the documentation Task using its effective route. Sol medium is the baseline. Use `write-me` for Korean writing or editing. Astra verifies the document and delivers it in the original Orca chat. See [delivery procedure](references/delivery-v3.md).

Propagate the user's actual permissions to every worker. Local file edits and tests do not authorize commits, pushes, deployments or external messages. Obtain explicit user approval for a push or deployment and its destination, including under automatic tool approval.

**Example.** For a page with a new API and a routine Helm value change, Opus defines the contract. Classify UI, frontend, API and Helm Tasks separately and launch their effective routes after scope and capability checks. A high-impact rollout change requires Astra xhigh. After integration, a fresh Astra reviews the frozen code and a fresh Sonnet checks the running page with Playwright CLI.
