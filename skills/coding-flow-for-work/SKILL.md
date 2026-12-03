---
name: coding-flow-for-work
description: Run or resume the company Orca coding workflow with separate Gemini Web design and code reviews, task-based Sol/Astra implementation, and evidence-based Claude fallback. Use for a coding-flow-for-work request.
metadata:
  version: "1.0.3"
---

# Coding Flow for Work

Use the sibling `../coding-flow/` relative to this installed skill directory as a read-only dependency. This works for both project and global installs. If the base skill is missing, install both names in the same scope with `npx skills add soom-kang/coding-flow --skill coding-flow coding-flow-for-work --agent codex claude-code` (add `--global` for a global install). Before creating a Run, read the base `SKILL.md`, verify that `workflow.yaml` uses policy version 2, and read its scheduling, Opus fallback and review/recovery rules. Resolve a missing or incompatible policy first. Record the work skill version and base policy version. Run the stages below in a single Orca Run.

## Entry and scope

- A live Task/Dispatch follows its assigned packet first. A resume uses the recorded entry, owner, version, workspace and outstanding web requests. A usage question can be answered inline.
- For a new explicit work-flow request in the selected project, establish the bound Orca coordinator as Codex `gpt-6.2-astra` at `xhigh` from session evidence. Use native Orca Tasks/Dispatches and the base skill's scheduling and recovery rules. Run Gemini reviews in the user's signed-in company Chrome profile. A Chrome-capable desktop caller can submit the packet and return the result to the original coordinator. The coordinator owns scheduling and acceptance throughout.
- Record the task, source baseline, acceptance criteria, authorized data/destination, permitted writes, browser executor and evidence location. Default to a standard Run for a coding change. A user explicitly requesting a shortened route may opt out of individual web stages. Record the scope of the opt-out. A read-only usage question requires no Run.

## Standard sequence

| Stage | Owner | Handoff |
| --- | --- | --- |
| 1. Planning and discovery | Astra xhigh, then Sol high | Agree on acceptance criteria; trace current code, tests and constraints. |
| 2. Design | Opus high, xhigh for consequential ambiguity | Propose the contract, alternatives, failure behavior and a test plan. If the base policy establishes a bound Opus denial, dispatch a fresh Astra at the same effort on that Task. |
| 3. Design review | Company Gemini Web, fresh chat | Send the approved requirements and proposed design. Ask for a counterexample, missing constraints and the cheapest decisive test. The coordinator verifies findings, records dispositions and resolves blockers before decomposing or starting writes. |
| 4. Implementation and integration | Sol medium/high by default, Astra xhigh for difficult Tasks | Use Sol for bounded changes with clear contracts and runnable tests. Use Astra for unresolved architecture, coupled state transitions, concurrency or high-impact compatibility decisions. Decompose mixed work and keep one accountable writer per scope. Integrate the accepted changes and run the relevant checks. |
| 5. First code review | Fresh Sol xhigh | Review and test the integrated candidate. Repair and recheck per the base policy. A passing gate identifies the exact candidate for both next readers. |
| 6. Independent reviews | Fresh Opus high/xhigh (or an eligible fresh Astra at the same effort) **and** Gemini Web in a second new chat | Start the two legs independently against the same frozen candidate. Give each the requirements and its permitted artifacts without earlier verdicts. When disclosure covers only an excerpt, label the Gemini review scope. Either result can arrive first. |
| 7. Final delivery | Astra xhigh coordinator | Resolve both reports against local sources/tests, delegate fixes by risk and apply the base recheck policy. Record which candidate each verdict covers. A material change to reviewed behavior needs a new scoped web check; a changed design contract reopens the design gate. Deliver the final revision, tests, both Gemini dispositions, native reviewer/fallback receipts and remaining limitations. |

Follow [the web review protocol](references/web-review.md) at stages 3 and 6. A failed, missing, stale or misbound reply leaves its gate open. Continue independent authorized work. Resume from the durable request when access returns. Only an explicit user waiver can omit a required review; report any waiver in delivery.

Example: `$coding-flow-for-work implement interval merging and verify the boundary cases`. The design review can identify a missing touching-interval rule. The second review gets the accepted contract and submitted code/tests in a different conversation. A request to explain model routing only returns the route.
