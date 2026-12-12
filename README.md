![coding-flow wordmark beside two task paths that rejoin at review](docs/assets/coding-flow-title.jpg)

[English](README.md) · [한국어](README.ko.md)

# Coding Flow

Give one coding request to Astra 6.3 in Orca. It sizes the request as S, M or L and starts only the sessions that tier needs. Codex builds each write scope in one session; Claude cross-reviews the diff.

## Install and start

1. From this checkout, install Coding Flow for Codex and Claude Code with Git and Node.js 22.20.0 or later.

   ```sh
   npx skills add ./skills --global --skill coding-flow --agent codex claude-code
   ```

   For a project-only install, run the command in the target project and omit `--global`. For offline installation, use the bundle and checksum manifest from the matching release. [Verifying a download](docs/validation.md#verify-a-release-download)

2. Open the target project in Orca. Start a **Codex Astra 6.3** (`gpt-6.3-astra`) chat and select **`high`**. `xhigh` is accepted but spends more. The workflow uses Orca's orchestration skill and CLI, Python 3, and provider access for the roles you run.

3. In Codex, ask with `$coding-flow`. Orca chats that map plain-text commands to skills also accept `/coding-flow`.

   ```text
   $coding-flow Return a validation error for an empty CLI label.
   Keep valid labels unchanged and test both cases from the CLI.
   ```

## Tiers

| Tier | Use when | Route | LLM sessions |
| --- | --- | --- | --- |
| S | Known fix, one write scope, existing deterministic check | Sol medium builds and tests; Astra accepts on check evidence | 1 |
| M | One feature, new tests, or changed browser behavior | Sol high builds → Sonnet high reviews the diff (Playwright when the browser changes) | 2 |
| L | Several write scopes, unclear design, or a critical type | Opus high designs (several scopes or unclear design only) → parallel builds → integrate → Sonnet reviews | 3+ |

Structural refactors, auth/billing/permissions, Kubernetes operations, data migrations and concurrency are always L. Astra 6.3 xhigh builds them, and Astra 6.3 high (Opus high when Astra wrote the code) adds a second review.

Review findings go back to the same build session, and re-review reads only the delta. After two fix rounds the conductor asks the user. Documentation runs only on request (Sol medium, `write-me` for Korean). No role runs at `max`, `ultra` or `persistent`.

## How it saves tokens

- **Decisions only.** [`scripts/flow.py`](skills/coding-flow/scripts/flow.py) keeps Run state, computes minimum tiers and role routes, renders packets, runs checks, fingerprints candidates and gates acceptance. Astra reads its output and decides tier and acceptance.
- **One exploration.** `flow.py context` writes a Context pack with the objective, criteria, checks, instruction files and repository map. Every worker reads it first.
- **Diff review.** `flow.py candidate` fingerprints the candidate by its Git tree hash and writes `candidate.diff`, plus `delta.diff` for fix rounds, without touching the real index.

Run records and evidence live under `.git/coding-flow/runs/<run>/`, outside the candidate.

## Rules

One writer per Task. Parallel writes need separate Orca worktrees and disjoint write scopes. Up to three workers run at once, with one automatic retry per Task. Sending code to another provider needs recorded approval of the data and destination. Local edits and tests do not authorize commits, pushes or deployments; pushes and deployments need explicit approval with their destination.

## Resuming older Runs

4.0.0 contains only policy 6. Finish a Run recorded with policy 1-5 on the package tag that created it, installed for that project only. [Legacy resume](skills/coding-flow/references/legacy.md)

[SKILL.md](skills/coding-flow/SKILL.md) · [Workflow](skills/coding-flow/workflow.yaml) · [Conductor loop](skills/coding-flow/references/conductor.md) · [Packets](skills/coding-flow/references/packets.md) · [Review and QA](skills/coding-flow/references/review-qa.md) · [Design proposal (Korean)](docs/proposals/coding-flow-lean/README.md) · [Validation](docs/validation.md) · [Changelog](CHANGELOG.md) · [MIT License](LICENSE)
