---
name: coding-flow
description: Run or resume Coding Flow in Orca only on an explicit /coding-flow or $coding-flow request. Size the task, route scoped work, verify the frozen result and return it in the original chat. Questions and examples start no Run.
metadata:
  version: "4.1.0"
---

# Coding Flow · Adaptive Lean Plus · Policy 7

1. A worker with a Task and Dispatch follows its packet, uses native `ask` for blockers, then reports once with `worker_done` and stops.
2. Resume with the original owner, workspace and pinned package. For policies 1–6 use [legacy](references/legacy.md). For 7 verify the actual coordinator ID, then read `status` and `next`. A conflicting host entry rule means HOLD.
3. For a new Run verify the Orca Codex session is `gpt-6.3-astra` high or existing xhigh. Use Standard unless this request explicitly authorizes included Fast. Never use Fable or low/max/ultra/persistent. Read the installed orchestration guide, project instructions and required startup evidence together. Preserve unrelated changes. Confirm the goal, criteria, safe commands and write scope. Investigate unknown risk read-only. Ask only for consequential missing decisions.

Use [the conductor loop](references/conductor.md) and the installed `scripts/flow.py` from the Git root. It owns routing, receipts and acceptance. One writer per scope. Delegate by default. Only an explicit [local inline experiment](references/inline.md) lets the verified owner build S or M without a worker. Never self-review. Start workers only after confirming actual permissions, destination, observed identities and liveness against host records. Local JSON cannot prove these facts independently.

- S requires a known low-risk fix, one scope, ≤3 files, existing deterministic coverage and no UI behavior change or new test file, fixture or harness. Treat changes to verification inputs or uncertain test coverage as M.
- M covers ordinary features, verification gaps and browser changes. Require an independent review including Playwright for changed UI.
- L covers multiple scopes, complex contracts, unresolved technical design and [Critical types](workflow.yaml). Only an unresolved technical choice triggers design. Critical needs both reviews. Stop writing and repeat triage whenever risk grows.
- Load [packets](references/packets.md) only after selecting a dispatch and [review and QA](references/review-qa.md) when required. Include requested docs before freeze in the existing writer session when possible. Use write-me for Korean docs. No automatic publishing, commits, pushes or deployments.

On each wake reconcile one native event and read `next`. HOLD for human decisions or uncertain identity. BLOCKED requires environmental recovery. FAIL returns findings to the writer within budget. Only a fresh `accept` with `accepted: true` and revalidated host evidence permits delivery. Report changes, tests and limits immediately in the original chat. No wrap-up worker. For an approved comparison see [metrics](references/metrics.md).
