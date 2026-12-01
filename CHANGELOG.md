# Changelog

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
