---
name: coding-flow-for-work
description: Run or resume the company Orca coding workflow with Gemini Web design review, Neon frontend implementation and code cross-review, separate Playwright browser QA, and Sol/Astra worktree tasks. Use for a coding-flow-for-work request.
metadata:
  version: "2.1.0"
---

# Coding Flow for Work

Use the sibling `../coding-flow/` as a read-only dependency in the same install scope. Before a new Run, require its policy 4 and read its [Task routing](../coding-flow/references/task-routing.md) and [workflow.yaml](../coding-flow/workflow.yaml). Use its coordinator, native Tasks, model routing, review and recovery rules with the explicit Gemini Web stages below. Record both versions in one Orca Run.

## Entry and scope

- A live Task/Dispatch follows its assigned packet first. A resume uses the recorded entry, owner, version, workspace and outstanding web requests. Resume a Run using base policy 2 with [the policy 2 work entry](references/v1/entry.md) and one using base policy 3 with [the policy 3 work entry](references/v2/entry.md). Use this entry for policy 4. Resolve unknown versions from the original Run record. A usage question can be answered inline.
- For a new explicit work-flow request in the selected project, establish the bound Orca coordinator as Codex `gpt-6.2-astra` at `xhigh` from session evidence. Use native Orca Tasks/Dispatches and the base skill's scheduling and recovery rules. Run Gemini reviews in the user's signed-in company Chrome profile. A Chrome-capable desktop caller can submit the packet and return the result to the original coordinator. The coordinator owns scheduling and acceptance throughout.
- Record the task, source baseline, acceptance criteria, authorized data/destination, permitted writes, browser executor and evidence location. Default to a standard Run for a coding change. A user explicitly requesting a shortened route may opt out of individual web stages. Record the scope of the opt-out. A read-only usage question requires no Run.

## Standard sequence

| Stage | Owner | Handoff |
| --- | --- | --- |
| 1. Planning and design | Astra xhigh coordinator; Opus 5.5; Astra for UI/UX if needed | Confirm acceptance criteria, architecture and UI behavior. Apply the base policy's same-effort Astra fallback on a confirmed Opus design denial. |
| 2. Design review | Company Gemini Web, fresh chat | Review the approved requirements and design for counterexamples. Resolve blocking findings before implementation. |
| 3. Implementation and test code | Gemini Web 4 Neon → Sol xhigh for frontend; base policy for other Tasks | For frontend changes use a new Neon conversation and have one Sol xhigh worker apply and verify its patch in the worktree. Use Sol high to write applicable tests. |
| 4. Integration | Astra coordinator | Integrate, run appropriate checks, and freeze one code candidate. |
| 5. Independent verification | Fresh Astra xhigh; separate Gemini Web code review; a fresh Sonnet Playwright QA Task for changed browser behavior | Each reads or exercises the same candidate. Web reviews use the approved code excerpts and a fresh chat. Browser QA tests the running application in an isolated Playwright context, using the base role, scoped Sol fallback and evidence contract. The company Chrome conversations have their own executor and evidence. The three checks can run in parallel. |
| 6. Technical acceptance | Astra coordinator | Resolve findings, rerun affected checks, and record each exact candidate. Reopen the design review for a material contract change and the affected code review for a material code change. |
| 7. Final documentation and delivery | Sol medium, then Astra coordinator | Write or update the final document with `write-me` for Korean. Astra checks and delivers the final code, documents, tests and separate verification receipts. |

Follow [the Web review protocol](references/web-review.md) for design and code review and [the Neon frontend handoff](references/frontend-web.md) for implementation. Use a different Chrome conversation for each applicable stage. If a request stalls or cannot be verified, preserve the open gate and continue independent authorized work. Only an explicit user waiver can omit a required Web stage. For the running application and final documents, use the base [Playwright Browser QA](../coding-flow/references/browser-test.md) and [Sol delivery procedure](../coding-flow/references/delivery-v3.md).

Example: `$coding-flow-for-work add a quantity counter and test the interaction`. Use Web for the design review, Neon patch and code cross-review in three conversations. Verify the running local counter in a separate Playwright QA Task.
