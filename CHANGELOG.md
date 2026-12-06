# Changelog

## v2.1.0 — 2026-12-06

- New Runs use policy 4. Sonnet 5.5 high runs Browser QA with Playwright CLI. A confirmed scoped denial can route the same Task to GPT-6.1 Sol high.
- Keep Standard speed unless the current task explicitly requests Fast and the native session can use it within the existing subscription.
- Preserve policy 3's original browser procedure for resumption, including the work entry that uses it. New work Runs keep the existing Gemini Web stages alongside independent Playwright QA.
- Check candidate, provider and browser evidence before technical acceptance. Recover on the original Task with the existing one-retry budget. [Native Orca verification](docs/validation.md#policy-4-native-orca-acceptance)

## v2.0.1 — 2026-12-06

- Align the policy 3 reference documents with a fresh, read-only Astra xhigh review and an Opus fallback for design.
- Give policy 2 its own bundled review, scheduling and fallback references so earlier Runs can resume on their recorded policy.
- Remove company Gemini Web instructions and the unused configuration key from the base skill. Publish the base ZIP, identical `.skill` file and checksum manifest.

## v2.0.0 — 2026-12-04

- Both skills ship in the same release. Install `coding-flow` by itself or add `coding-flow-for-work` alongside it. The release includes the existing base downloads and a ZIP containing both skills.
- New Runs use policy 3. Astra xhigh coordinates, Opus 5.5 plans with a scoped Astra fallback, and changes route to Sol or Astra by type. A fresh Astra reviews the integrated candidate. agy Hydrogen tests browser-facing behavior, and Sol medium writes the final document with `write-me` for Korean.
- The work variant uses separate company Chrome conversations for Gemini Web design review, Neon frontend patches, and code cross-review. Sol checks and applies the patches locally. Base Runs omit Gemini Web.
- Both local Orca fixtures reached final acceptance. The work fixture exercised desktop handoff for manual Gemini Web submission and verified agy click and keyboard behavior separately. [Validation and limitations](docs/validation.md#workflow-policy-3-with-and-without-gemini-web)

## 2026-12-04 — Optional work skill

- `npx skills add soom-kang/coding-flow` now offers `coding-flow-for-work` (1.0.3). Select both names on a fresh install or add the work skill alongside an installed `coding-flow` using policy 2. The work variant adds separate design and code reviews in company Gemini Web.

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
