---
name: coding-flow
description: Run or resume the global Astra-led coding workflow in Orca when explicitly asked to use /coding-flow or $coding-flow. Coordinates task-specific Codex implementers and fresh independent review with a scoped Opus fallback.
metadata:
  version: "1.1.0"
---

# Coding Flow

Start in the selected project's Orca **Codex Astra 6.2 xhigh** chat. Use the installed `orchestration` skill to resolve the CLI and load the guide for its version. Read project and scoped instructions, check the actual worktree and initial status. Preserve unrelated changes. Apply [workflow.yaml](workflow.yaml) to new Runs. The policy is interpreted by agents using native Orca Tasks and Dispatches.

## Identify the caller before doing any work

1. A live Task/Dispatch preamble takes priority, including in an Astra worker. Verify the assignment, workspace and allowed actions. Perform only the packet, report evidence using the native completion protocol, and stop. Workers can ask their coordinator. Only the bound Astra Coordinator creates Tasks, starts or retries workers, approves handoffs and directs integration. This is a workflow rule; a different model or another Astra session cannot assume ownership based on its name.
2. For an existing Run, inspect its ID, original entry/version, coordinator binding, approvals, active Dispatches and accepted outputs. A version 1 coding-flow Run resumes with the bundled [v0.1.0-beta.2 entry](../v1/entry.md) and its adjacent version 1 policy and references, in its original workspace. A version 2 Run uses this entry. Resolve a missing or unknown version from the original Run record before dispatch. For old global `codex-flow` use `~/.agents/skills/codex-flow/legacy-entry.md`, for `roleflow` use its recorded entry (or `~/.agents/skills/roleflow/legacy-entry.md`). Preserve existing owner, work and settlement; never create a replacement Run to resume an old one.
3. For an explicit new request, verify the actual session is Codex with model `gpt-6.2-astra` and effort `xhigh` using session settings or provider turn metadata linked to the current session. If the caller is Claude, another model, an ordinary shell, or cannot establish those settings, direct the user to the correct Orca Astra chat. Only the verified coordinator creates the Run. References, usage questions and examples do not start one. Resolve an ambiguous old/new request before opening a second Run.

Create one native Run for the new request. Record its ID, coordinator identity, workflow policy version from `workflow.yaml`, package version from this entry, source/worktree baseline, original request, approvals and acceptance criteria in the project's normal Run record (otherwise use a small local record outside tracked sources). Pass explicit Run IDs on mutations. Actual worker and run identities come from Orca receipts. Record requested, launched and provider-observed model/effort separately when verifying them. If the provider omits a field, mark it unverified.

## Choose the route

- **Simple.** All must hold: bounded and reversible, a known implementation, a single unambiguous write scope, deterministic acceptance, and low risk. The user has not requested a specific review, design or evidence that would be skipped. Astra can answer a read-only question inline. For code, use one Sol worker (normally medium) to implement and test, then have Astra check the result against the criteria. Record the skipped stages and reason. If the scope grows, pause writes, accept or checkpoint the current delta, and enter the standard route in the same Run. An explicit stage request always takes precedence.
- **Standard.** Sol high investigates source, existing patterns and tests read-only. Opus high designs, using xhigh for material ambiguity, cross-system architecture or high-impact tradeoffs. For design and independent review, apply [Opus availability and fallback](references/opus-fallback.md) before launch and on interruption. Only these two roles can use a fresh Astra worker at the same effort. Astra xhigh validates the proposal against the source and requirements, resolves actual decision gates, then decomposes it into Tasks. Existing approved decisions are inputs; ask only when a consequential new decision needs the user. No implementer reservation before planning. See [scheduling](references/scheduling.md).
- **Review and integration.** A Codex worker integrates accepted changes as needed. A fresh Sol xhigh worker performs first code review and tests on the integrated candidate. After the Sol gate passes, a separately launched Opus high (xhigh for complex/high-risk review), or its eligible independent Astra replacement, reviews the identified candidate. Hold this route if Sol cannot finish. Astra triages findings and assigns repairs and final integration to Codex workers. See [review and recovery](references/review-recovery.md).

## Final documentation and delivery

For a new writing Run started with package 1.1.0 or later, after the required technical checks pass, run [final documentation](../final-documentation.md) on both the simple and standard routes. The Astra coordinator calls the signed-in Antigravity CLI from Orca with **Gemini 4 Hydrogen Extra High (xhigh)** and `write-me` for Korean writing or editing. Astra verifies and applies the returned text, then delivers the result. Read-only answers stay inline. On resume, use the recorded package version and keep any already-started Runs on their original stages.

Propagate the user's actual permissions to every worker. Local file edits and tests do not authorize commits, pushes, deployments or external messages. Obtain explicit user approval for a push or deployment and its destination, including under automatic tool approval.

**Example.** For a CLI feature with an independent help change and a concurrency-sensitive state change, Sol high locates both call paths, Opus designs, and Astra can assign the help Task to Sol medium and the concurrent state Task to Astra xhigh. A shared generated file or common mutable checkout changes the schedule. A one-line help typo with an exact CLI check can use the simple route.
