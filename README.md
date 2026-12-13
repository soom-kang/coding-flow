![coding-flow wordmark beside two task paths that rejoin at review](docs/assets/coding-flow-title.jpg)

[English](README.md) · [한국어](README.ko.md)

# Coding Flow 4.1 · Adaptive Lean Plus

v4.1.0 · Policy 7. Delegation remains the default. The live S/M comparison is incomplete. Check [sandbox access](docs/validation.md#sandbox-storage-and-access--2026-12-14) before launching in a restricted workspace.

Give one coding request to Astra 6.3 in Orca. It sizes the request as S, M or L and starts only the sessions that tier needs. Codex builds each write scope in one session; Claude cross-reviews the diff.

## Install and start

1. From this checkout, install Coding Flow for Codex and Claude Code with Git and Node.js 22.20.0 or later.

   ```sh
   npx skills add ./skills --global --skill coding-flow --agent codex claude-code
   ```

   For a project-only install, run the command in the target project and omit `--global`. For offline installation, use the bundle and checksum manifest from the matching release. [Verifying a download](docs/validation.md#verify-a-release-download)

2. Open the target project in Orca. Start a **Codex Astra 6.3** (`gpt-6.3-astra`) chat and select **`high`**. `xhigh` is accepted but spends more. The workflow uses Orca's orchestration skill and CLI, Python 3.10+, and provider access for the roles you run.

3. In Codex, ask with `$coding-flow`. Orca chats that map plain-text commands to skills also accept `/coding-flow`.

   ```text
   $coding-flow Return a validation error for an empty CLI label.
   Keep valid labels unchanged and test both cases from the CLI.
   ```

## Routing

Host entry rules and session identity must agree before starting. HOLD on conflict. Default conductor is Astra 6.3 high. [Workflow](skills/coding-flow/workflow.yaml) owns the assignments.

| Tier | When | Default with experiments off |
| --- | --- | --- |
| S | Known low-risk fix, one scope, up to three files, complete existing checks | Sol medium then checks |
| M | Feature, new test file, UI behavior or verification gap | Sol high then Sonnet high review with Playwright for UI |
| L | Several scopes, complex contract or open design | Sol high then Sonnet high review. Opus high designs only for a blocking technical decision |
| Critical (L) | Permissions, billing, data loss, concurrency and other Critical types | Astra xhigh then independent Sonnet high and Opus high reviews |

Default builds are delegated. [Trusted local experiments](skills/coding-flow/references/inline.md) can reuse the Astra conductor for S or M. Both flags default off. M retains independent review and required UI QA. Stop writes on risk expansion. Freeze after release and compare against the starting worktree. Verify approvals, checks, required reviews and QA on that candidate. At most two fix rounds.

## Operation and evidence

If Git metadata is read-only, use a [private external evidence directory](docs/validation.md#sandbox-storage-and-access--2026-12-14) and run `flow preflight` under the intended permissions before starting.

Follow [conductor commands](skills/coding-flow/references/conductor.md) and use `next` for a read-only decision. Verify identity, release and permissions at source. The local helper checks consistency of supplied observations. External transfers, commits, pushes and deployments need approval.

[Local metrics](skills/coding-flow/references/metrics.md) summarize manually supplied observations. See [validation](docs/validation.md) for limitations. [Older Runs](skills/coding-flow/references/legacy.md) retain their owner and workspace. Policy 6 requires the verified v4.0.1 patch.

[SKILL.md](skills/coding-flow/SKILL.md) · [Workflow](skills/coding-flow/workflow.yaml) · [Conductor loop](skills/coding-flow/references/conductor.md) · [Packets](skills/coding-flow/references/packets.md) · [Review and QA](skills/coding-flow/references/review-qa.md) · [Validation](docs/validation.md) · [Changelog](CHANGELOG.md) · [MIT License](LICENSE)
