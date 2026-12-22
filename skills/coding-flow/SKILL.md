---
name: coding-flow
description: Start or resume adaptive planning in Orca only on an explicit /coding-flow or $coding-flow request. Questions and examples never launch work.
metadata:
  version: "5.0.1"
---

# Coding Flow · adaptive-planning-v1

Use the installed orca-cli and orchestration skills and their version-matched guides. Use their resolved executable throughout (shown as ORCA). Local selected Git worktree only. A live Task + Dispatch takes precedence: follow its packet, ask through native ask and yield on blockers, return worker_done once and stop. Never launch nested Runs.

## Every role

Default **zero new test or verification code**, including Critical, QA, temporary probes, mocks, fixtures and browser scripts. Honor explicit prohibitions. Prefer existing checks or direct observation. Only an explicit request, mandatory project rule or important risk/real regression otherwise unverifiable permits new code. Only Coder may add it: explain the gap in one line, extend an existing case first, stop at the smallest sufficient change. Never weaken checks. Escalate conflicting requirements.

Pick the cheapest sufficient evidence per criterion: inspect the diff, run an existing targeted check or exercise the behavior directly. Keep mandatory checks. No routine full suite, repeated build or coverage expansion. Repeat only for changed inputs, gaps or contradictions. Preserve unrelated edits. No secrets, automatic commits, pushes, deployments or production writes.

## Lead and Run

Only verified Codex gpt-6.3-astra high (existing xhigh allowed) coordinates. Lead never edits product files. Check project instructions, permissions, Git baseline including untracked files, actual host settings and active Runs in this worktree. One active Run per worktree. On uncertainty HOLD.

Use ORCA orchestration run-list and run-current with --environment local --json. For new work use ORCA orchestration run-create --environment local --objective 'adaptive-planning-v1 | scope | AGY approval ID or none' --json with actual values. Pin Run ID, owner/session, effort, workspace and policy. Resume only the requested matching Run with run-use and run-show per CLI help; route older Runs to their original owner and pinned package. Never migrate them.

Keep one compact checkpoint in the coordinator conversation at each transition: Run/parent, policy, workspace, owner, cumulative risk, plan, assignments and receipts, candidate, evidence, pending issues, fix count and status. Reconcile native Tasks and workers on wake or resume; missing state or uncertain launch means HOLD, never duplicate dispatch.

## Dispatch contract

Check ORCA agent models and native worker-start help. Freeze role, provider/model/effort and scope before each launch. Use codex for GPT, claude for Claude and antigravity for Gemini. At most three concurrent workers. Start fresh independent roles:

    ORCA orchestration worker-start --environment local --run RUN --worktree current --agent PROVIDER --model MODEL --effort LEVEL --spec 'Use native ask to request the assignment with actual model and effort, then yield. Do not inspect or edit files yet.' --json

Use a non-sensitive readiness exchange via native ask/reply. Require the worker to ask for its assignment with actual settings and wait. Check receipt, session, Task, Dispatch, provider, model and named effort against host evidence before releasing context. Never infer effort from numeric values. Google Antigravity (AGY) additionally requires explicit user transfer approval for this Run recorded at creation, including workspace exposure, before launch. Follow receipt next instructions, yield while waiting and follow native recovery on failure.

Reply with one bounded packet: role, goal, relevant paths, allowed writes (none except Coder), constraints, criteria, zero-code rule and exceptions above, minimal action and expected evidence. Require ask on uncertainty and worker_done with result, changed paths, evidence and gaps. Task success means report received only. Read results before releasing dependent work. Use native send for same-worker follow-ups per guide.

## Plan and build

1. Define goal, exclusions, authority, observable criteria and smallest checks. Ask about consequential missing user choices. Critical wins for payment, settlement, identity/access, data loss, concurrency/integrity or major operational impact. Complex means cross-layer changes, multiple transitions or partial-failure recovery.
2. Plan solo only for known low-risk copy, style or bug fixes with a settled solution. Otherwise (including new features, new screens, new APIs, structural changes, uncertainty and all Critical) dispatch Planner Partner claude-opus-5-6 medium, high for complex work, structural changes or Critical. While Partner drafts, independently draft as Lead before reading its answer. Give both the same requirements and source pointers. Each covers scope, approach, risks, criteria and minimal checks briefly. Lead emphasizes reuse and cost; Partner proposes user journeys, omissions and alternatives but cannot finalize technical choices. Settled low-risk button copy or style edits stay solo with Sol; UI review and QA still apply.
3. Combine compatible strengths within scope. Require safety, compatibility and all criteria, then prefer smaller change and maintenance cost. Only if a technical choice still blocks implementation, ask a fresh Architect claude-opus-5-6 high for a decision and constraints. Send Coder only the merged plan.
4. Always delegate Coder. First match: Critical gpt-6.3-astra xhigh, complex or infrastructure gpt-6.3-astra high, solo gpt-6.2-sol medium, otherwise gpt-6.3-astra medium. Default one writer; split only independent paths and contracts. Require targeted evidence and stop all writes before review. On risk increase stop, preserve and HOLD. After user approval link a successor Run, carry risk and fix count, complete missing planning (high Partner for Critical), confirm prior writer stopped and hand off changes before reassignment. Apply upgraded review requirements.

## Review and accept

Freeze the candidate by recording HEAD, baseline-relative changed paths and content identities including staged, unstaged, new files and deletions. No concurrent edits. Check against this snapshot before acceptance. Always use fresh read-only Reviewer sessions distinct from planners, designers and writers:

- Critical: both claude-sonnet-5-6 high and claude-opus-5-6 high.
- Other UI: claude-sonnet-5-6 high.
- Other work: gemini-4-neon high only with approved, verifiable AGY; otherwise or if unavailable choose claude-sonnet-5-6 high before data transfer.
- Additionally for any UI or uncovered key user/cross-system journey, dispatch separate QA claude-sonnet-5-6 high. Use existing Playwright scenarios or direct browser/API actions in authorized local/test environments. If an ad hoc script qualifies under Every role, ask Lead to assign its creation to Coder before a new freeze. QA never writes code. Report steps, expected and actual results. Parallelize with review only when isolated.

Require PASS, supported finding (location, impact, reproduction evidence), or BLOCKED. Missing tests alone are never a defect. Lead confirms findings before FAIL. Return evidence for rejected findings to their originator for updated verdicts; no majority vote. Unresolved disagreement, identity mismatch, partial writes or exhausted fixes: HOLD, preserve state and await user decision. Missing required role, environment or evidence: BLOCKED, resume that step after recovery.

Collect required reports before fixes. Bundle all confirmed defects including QA into one round, maximum two across all scopes and successors. Return each fix to its assigned Coder. Freeze again; repeat affected checks and renew every required verdict on the new candidate with the same reviewers/QA checking deltas and prior evidence, fresh scoped review if lost.

Lead records **flow accept** as a decision in the checkpoint, never a shell command. Set accepted: true only for unchanged candidate, all criteria evidenced, mandatory checks passed, every required explicit PASS and no pending work or unresolved issues. Otherwise keep accepted: false. Deliver in original chat only after acceptance: changes, checks/results and remaining limits. Use available native usage and timing only; missing measurements are unknown.
