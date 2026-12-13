# Changelog

## v4.1.0 — 2026-12-14

- Support a private external evidence root and isolate snapshot objects from repository writes. Probe storage and sandboxed Orca access before P4 launches.
- Policy 7 only. Pin owner, workspace, inputs, experiments and policy. Require approved scope, criterion coverage, verified actor observations and current checks before acceptance. Freeze before checks. Use `next` for a compact decision.
- Keep delegated builds. Use Opus design only for a blocking decision. Require Sonnet and Opus for Critical review. Add opt-in Astra builds, parallel reviews and reviewer-specific deltas. Trusted single-user local Runs can opt into inline S and M separately with Astra builds. Both default off. Freeze records owner release. Suspect test changes require M review. Identity and exclusive access rely on operator verification.
- Resume earlier Policy 7 candidates on their original package. The workflow digest and pinned inputs changed.
- Make the repository map optional. Summarize sanitized JSONL offline. No live savings claim.

## v4.0.1 — local Policy 6 patch

Preserve tier floors and Critical routing, require the observed writer model for second review and independent Dispatch/session IDs on current candidates. Hold Critical review when Claude is unavailable.

## v4.0.0 — 2026-12-12

Policy 6 (Lean). New Runs size each request and start only the sessions it needs.

- Astra 6.3 (`gpt-6.3-astra`) at high conducts the Run. Critical-type builds use Astra 6.3 xhigh, and design and review fall back to Astra 6.3 high on a confirmed denial. No role runs at `max`, `ultra` or `persistent`.
- S, M and L tiers replace the fixed nine-stage route. S builds with Sol medium and accepts on check evidence; M builds with Sol high and gets a Sonnet high diff review; L adds parallel builds, and Opus design only when there are several write scopes or the design is unclear.
- `scripts/flow.py` keeps Run state outside the candidate, computes minimum tiers and routes, writes one shared Context pack, renders worker packets, runs the recorded checks, fingerprints candidates by Git tree hash with `candidate.diff` and `delta.diff`, and gates acceptance on matching checks and review verdicts.
- Review findings return to the same build Dispatch, re-review reads only the delta, and fixes stop after two rounds. Browser QA runs in the review session. Documentation runs only on request.
- Breaking: policy 1-5 references, the adaptive router, Browser QA and evidence helpers are removed from the package. Finish older Runs on their original tag. [Legacy resume](skills/coding-flow/references/legacy.md)
- In a dry-run comparison with v3.0.0 on two requests, the conductor planned 1 instead of 3 worker sessions for a bounded fix and used about 13% fewer planning tokens. Verified with unit tests on temporary Git repositories. No live Orca Run of policy 6 yet. [Validation](docs/validation.md#policy-6-lean)

## v3.0.0 — 2026-12-07

- Compare native Task assignments with advisory recommendations using scoped subscription windows and host resource evidence. Pin the policy and registry for each Run.
- Apply eligible typed UI/UX, implementation, test-code and documentation routes in new balanced Runs. Explicit Shadow Runs retain the Policy 4 effective route. Record the baseline, recommendation and effective assignment.
- Recommend an independent reviewer using the verified implementation model. Check that Git and CI evidence refers to the same candidate before technical acceptance.
- Distribute a single Coding Flow skill and checkpoint requests for retired variants.
- Bundle the base Policy 4 entry. Preserve isolated writers and the single same-Task recovery budget.
- Limit the local plan to human-reviewed Qwen log summaries at 4K. Automated Ollama inference remains disabled. [Verification](docs/validation.md#expanded-korean-sample-with-chrome-running)

## v2.1.0 — 2026-12-06

- New Runs use policy 4. Sonnet 5.5 high runs Browser QA with Playwright CLI. A confirmed scoped denial can route the same Task to GPT-6.1 Sol high.
- Keep Standard speed unless the current task explicitly requests Fast and the native session can use it within the existing subscription.
- Preserve policy 3's original browser procedure for resumption.
- Check candidate, provider and browser evidence before technical acceptance. Recover on the original Task with the existing one-retry budget. [Native Orca verification](docs/validation.md#policy-4-native-orca-acceptance)

## v2.0.1 — 2026-12-06

- Align the policy 3 reference documents with a fresh, read-only Astra xhigh review and an Opus fallback for design.
- Give policy 2 its own bundled review, scheduling and fallback references so earlier Runs can resume on their recorded policy.
- Publish the base ZIP, identical `.skill` file and checksum manifest.

## v2.0.0 — 2026-12-04

- New Runs use policy 3. Astra xhigh coordinates, Opus 5.5 plans with a scoped Astra fallback, and changes route to Sol or Astra by type. A fresh Astra reviews the integrated candidate. agy Hydrogen tests browser-facing behavior, and Sol medium writes the final document with `write-me` for Korean.
- The local base Orca fixture reached final acceptance with seven tests, a fresh independent review and browser checks. [Validation and limitations](docs/validation.md#workflow-policy-3-local-acceptance)

## v1.0.0 — 2026-12-03

First stable release. Install from `soom-kang/coding-flow` without a tag. New Runs use workflow policy 2. Existing policy 1 Runs resume with the bundled beta.2 contract.

- When a scoped Opus usage or spend limit is exhausted, or the model is unavailable, a fresh Astra worker can take design or independent review at the same effort. Sol xhigh still performs first review and tests on the standard route.
- After launch, a model change uses the same Task's single automatic retry. Uncertain worker exit holds the Task until the coordinator can reconcile it.
- Local Orca tests covered both fallback roles, isolated reviewer sessions, lost launch replies and retry exhaustion. A live spend denial on an externally owned terminal verified the hold on uncertain exit. Resumption after that specific incident remains unverified. [Run evidence](docs/validation.md#workflow-policy-2-on-orca-14287)

## v0.1.0-beta.2 — 2026-12-01

- Recover a `ready` Task after a confirmed worker process exit by starting a fresh Dispatch on the same Task. Eligible `failed` and `blocked` Tasks use `--retry-of`. Both paths share one automatic retry per Task.
- Check prior Dispatches, reserved starts and surviving output before scheduling a ready Task. Record the original and replacement Dispatch IDs so a resumed coordinator can reconcile them.
- In a local Orca 1.4.284 test, a targeted `SIGKILL` stopped the original worker. One recovery worker delivered one file. Checking the completed Task again produced no additional start. [Run evidence](docs/validation.md#same-task-recovery-after-a-confirmed-process-exit)

## v0.1.0-beta.1 — 2026-12-01

First public package of Coding Flow for Orca, with workflow policy version 1.

- Astra owns the Run and chooses an implementer for each Task after planning.
- Simple changes can use one Sol worker. Standard changes use Opus for design and a fresh Opus session for final review.
- Review findings return to Codex workers for fixes and verification against an identified candidate.
- Includes English and Korean guides, tagged CLI installation and identical ZIP and `.skill` downloads with SHA-256 hashes.

[Verification scope](docs/validation.md)
