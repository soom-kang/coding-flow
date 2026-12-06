---
name: coding-flow-for-work
description: Run or resume the company Orca coding workflow with Gemini Web design review, Neon frontend implementation and code cross-review, separate agy browser tests, and Sol/Astra worktree tasks. Use for a coding-flow-for-work request.
metadata:
  version: "2.0.0"
---

# Coding Flow for Work

For this archived Run, use the sibling base [policy 3 entry](../../../coding-flow/references/v3/entry.md), [Task routing](../../../coding-flow/references/v3/references/task-routing.md) and [workflow.yaml](../../../coding-flow/references/v3/workflow.yaml). Use its coordinator, native Tasks, model routing, review and recovery rules with the explicit Gemini Web stages below. Record both versions in one Orca Run.

## Entry and scope

- A live Task/Dispatch follows its assigned packet first. A resume uses the recorded entry, owner, version, workspace and outstanding web requests. For an existing 1.x Run use [the policy 2 work entry](../v1/entry.md) with its original version and stages. A usage question can be answered inline.
- For a new explicit work-flow request in the selected project, establish the bound Orca coordinator as Codex `gpt-6.2-astra` at `xhigh` from session evidence. Use native Orca Tasks/Dispatches and the base skill's scheduling and recovery rules. Run Gemini reviews in the user's signed-in company Chrome profile. A Chrome-capable desktop caller can submit the packet and return the result to the original coordinator. The coordinator owns scheduling and acceptance throughout.
- Record the task, source baseline, acceptance criteria, authorized data/destination, permitted writes, browser executor and evidence location. Default to a standard Run for a coding change. A user explicitly requesting a shortened route may opt out of individual web stages. Record the scope of the opt-out. A read-only usage question requires no Run.

## Standard sequence

| Stage | Owner | Handoff |
| --- | --- | --- |
| 1. Planning and design | Astra xhigh coordinator; Opus 5.5; Astra for UI/UX if needed | Confirm acceptance criteria, architecture and UI behavior. Apply the base policy's same-effort Astra fallback on a confirmed Opus design denial. |
| 2. Design review | Company Gemini Web, fresh chat | Review the approved requirements and design for counterexamples. Resolve blocking findings before implementation. |
| 3. Implementation and test code | Gemini Web 4 Neon → Sol xhigh for frontend; base policy for other Tasks | For frontend changes use a new Neon conversation and have one Sol xhigh worker apply and verify its patch in the worktree. Use Sol high to write applicable tests. |
| 4. Integration | Astra coordinator | Integrate, run appropriate checks, and freeze one code candidate. |
| 5. Independent verification | Fresh Astra xhigh; separate Gemini Web code review; agy Hydrogen for changed browser behavior | Each reads or exercises the same candidate. Web reviews use the approved code excerpts and a fresh chat. agy tests the running application and records its separate browser evidence. The three checks can run in parallel. |
| 6. Technical acceptance | Astra coordinator | Resolve findings, rerun affected checks, and record each exact candidate. Reopen the design review for a material contract change and the affected code review for a material code change. |
| 7. Final documentation and delivery | Sol medium, then Astra coordinator | Write or update the final document with `write-me` for Korean. Astra checks and delivers the final code, documents, tests and separate verification receipts. |

Follow [the Web review protocol](../web-review.md) for design and code review and [the Neon frontend handoff](../frontend-web.md) for implementation. Use a different Chrome conversation for each applicable stage. If a request stalls or cannot be verified, preserve the open gate and continue independent authorized work. Only an explicit user waiver can omit a required Web stage. For the running application and final documents, use the base [agy browser test](../../../coding-flow/references/v3/references/browser-test.md) and [Sol delivery procedure](../../../coding-flow/references/v3/references/delivery-v3.md).

Example: `$coding-flow-for-work add a quantity counter and test the interaction`. Use Web for the design review, Neon patch and code cross-review in three conversations. Use agy separately on the running local counter to verify the interaction.
