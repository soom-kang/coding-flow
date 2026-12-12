---
name: coding-flow
description: Run or resume the Lean Astra-led coding workflow in Orca when explicitly asked to use /coding-flow or $coding-flow. Sizes each request as S, M or L, builds with Codex in one session per write scope, and cross-reviews the diff with Claude.
metadata:
  version: "4.0.0"
---

# Coding Flow (Lean, policy 6)

Every conductor wake re-reads the whole chat, so each rule you re-derive there is paid for again on every wake. That is why `scripts/flow.py` holds the Run state and does the mechanical work: tiers, routes, the shared Context pack, packets, checks, candidate fingerprints and the acceptance gate. You make the judgment calls and read its compact JSON. `<skill>` below is the directory that contains this file.

## 1. Identify the caller

1. **Worker.** A prompt with a Task and Dispatch preamble is a worker. Do only the packet, report once with the native `worker_done`, and stop. Ask the conductor with `ask` when blocked. You do not need the rest of this skill.
2. **Existing Run.** `python3 -B <skill>/scripts/flow.py status --run <run>` shows where it stopped. Policy 6 resumes here with its recorded conductor. A Run recorded with policy 1-5 finishes on the package that created it: see [legacy resume](references/legacy.md).
3. **New Run.** Verify the actual session is Codex `gpt-6.3-astra` at `high` (or `xhigh`) from session settings or provider turn metadata; otherwise direct the user to that Orca chat. Questions, examples and references start no Run.

Never launch any role at `max`, `ultra` or `persistent`: they add unbounded reasoning or automatic delegation, which is the cost this workflow exists to avoid. Use Standard speed unless the current task prompt explicitly asks for Fast and the subscription includes it.

## 2. Start

Load the Orca guide with the installed `orchestration` skill, read project instructions and check the worktree status. Preserve unrelated changes. Then:

```sh
F="python3 -B <skill>/scripts/flow.py"
$F init --objective "<request>" --criteria-file <criteria.md> --check "<test command>"
$F triage --run <run> --flags '{"known_fix":true,"deterministic_check":true,"files":1}'
$F context --run <run> --paths <relevant paths>
```

`init` records the Run and an evidence directory under `.git/coding-flow/runs/`, outside the candidate. `triage` flags are `task_types`, `write_scopes`, `browser_change`, `new_tests`, `known_fix`, `deterministic_check`, `design_unclear` and `files`; it returns the minimum tier. Set `new_tests` only for new test files, fixtures or harness: adding cases to an existing test file is ordinary S work, because the existing check already runs them. Raise it with `--tier` when your judgment says so; lowering needs `--reason` and is refused for critical types. `context` writes the one Context pack every worker reads first, so nobody explores the repository twice.

## 3. Route by tier

| Tier | Use when | Route | LLM sessions |
| --- | --- | --- | --- |
| **S** | Known fix, one write scope, existing deterministic check, no browser behavior change | Sol medium builds; `flow.py checks` and `accept` decide | 1 |
| **M** | One feature or write scope, new tests, or changed browser behavior | Sol high builds; Sonnet high reviews the diff (and runs Playwright when the browser changes) | 2 |
| **L** | Several write scopes, unclear design, or a critical type | Opus high designs (only for several scopes or an unclear design); builds run in parallel worktrees; integrate; Sonnet reviews | 3+ |

Critical types (`structural_refactor`, `auth_billing_permissions`, `kubernetes_operations`, `data_migration`, `concurrency`) are always L, because a wrong change there is expensive to find later. Astra 6.3 xhigh builds them, planning inline when the scope is single and the design clear (`route --role design` then returns `skip`), and a second read-only review comes from Astra 6.3 high (Opus high when Astra wrote the code). Take every launch from `$F route --run <run> --role <build|design|review|second_review|documentation>`; its `worker_start_flags` go straight onto `worker-start`.

## 4. Build, review, fix, accept

1. **Build.** `$F packet --run <run> --role build --scope <paths>` writes a short packet that points to the Context pack. Start one writer per scope with it. The builder writes code and tests and returns change notes.
2. **Freeze.** When the builder reports, run `$F checks --run <run>` and then `$F candidate --run <run>`. You run the checks yourself, so the evidence does not depend on the builder's report, and both outputs carry the same fingerprint. Hold writers until review settles.
3. **Review (M, L).** `$F packet --run <run> --role review [--browser "<url and start command>"]` and start the reviewer from `route --role review`. The reviewer sees the Context pack, `candidate.diff` and `checks.log`, never the author's reasoning. Record the result with `$F verdict --run <run> --reviewer primary --verdict <PASS|FAIL|BLOCKED> --fingerprint <fp>`. See [review and QA](references/review-qa.md).
4. **Fix.** Send findings to the **same** build Dispatch (`orca orchestration send --to dispatch:<id> --body-file <findings.md>`): it already holds the code and context. Then repeat step 2 and re-review with `$F packet --role review --findings <findings.md>`, which asks only for `delta.diff`. After 2 fix rounds, ask the user.
5. **Accept.** `$F accept --run <run>` returns `accepted: true` only when the workspace still matches the frozen candidate, checks passed on it and every required review passed on it. Otherwise it lists what is missing. Report code, evidence, change notes and open issues in the original chat.

Write documentation only when the user asked for it (`route --role documentation`, `write-me` for Korean). Orca commands, parallel L builds and recovery: [conductor loop](references/conductor.md).

## 5. Limits

- Local edits and tests do not authorize commits, pushes, deployments or external messages. Get explicit approval with the destination, also under automatic tool approval.
- Up to 3 workers at once. Parallel writers need separate Orca worktrees and disjoint write scopes, because two writers on one scope cannot be reviewed as one candidate.
- One automatic retry per Task. Unknown worker liveness holds the Task rather than risking a second writer.
- Sending code to a different provider needs approval of the data and destination recorded in the Run.

**Example.** "Return a validation error for an empty CLI label" is S: one Sol medium worker edits and tests, `checks` passes, `accept` confirms. "Add a settings page with a new API" is M: Sol high builds both, Sonnet reviews the diff and drives the page with Playwright, findings go back to the same builder, and `accept` checks the final fingerprint.
