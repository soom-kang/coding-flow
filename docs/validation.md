# What the beta covers

The standard route was exercised on December 1, 2026 in **Orca 1.4.284** using a disposable Python project. Its label normalization and concurrency-sensitive reservation logic gave the coordinator two different write scopes. The tagged package carries the five workflow files from that installation, including the review-report location clarification made after the run.

| Check | Observed result |
| --- | --- |
| Ownership and routing | One Astra xhigh coordinator created all eight worker Dispatches. Sol high investigated, Opus high designed, Sol medium implemented normalization and a separate Astra xhigh worker implemented reservations. |
| Review and repair | Sol xhigh found two boundary cases beyond the original tests. Astra assigned a repair to an Astra xhigh worker, then a fresh Sol xhigh checked the repaired candidate. |
| Independent final review | A fresh Opus high session received the original requirements, acceptance criteria, baseline, candidate hashes and raw test output. Its provider session differed from the planner's. The three file hashes matched. Its verdict was PASS, with three passing unit tests and zero failures in 200 threaded stress trials. |
| Model identity | Provider turn records matched the requested model and effort for the coordinator and all eight workers. |
| Write ordering | The fixture used one shared folder. Its writers ran in sequence. |
| Review report location | The final reviewer also wrote a report in its provider scratchpad. The published instructions now give the reviewer one explicit output path when a report file is required. A second end-to-end run of that change is pending. |

Separate-worktree parallel writing, a real worker failure and retry, paired-server recovery, provider quota exhaustion, and the optional Opus xhigh route were outside this run. The scheduling and recovery rules were compared with Orca's installed guides. An Orca installation must support the requested models and efforts to execute the corresponding roles.

## Verify a release download

The `.skill` and `.zip` downloads contain identical ZIP bytes. Compare the SHA-256 of the downloaded file to its entry in `package-manifest.json`. The manifest also lists the SHA-256 of each extracted file.

```sh
shasum -a 256 coding-flow.zip coding-flow.skill
unzip -l coding-flow.zip
```

To reproduce the downloads, check out the release tag and run `python3 scripts/package.py`. The packager reads the committed `skills/coding-flow/` tree and writes both downloads and the manifest to `dist/`.
