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

## Parallel writes and same-Task retry

On December 1, 2026, an Astra xhigh coordinator ran four fixture Tasks on local Orca 1.4.284 using a disposable Git clone of beta commit `543eb8f`. Each worker start created a Dispatch. The coordinator used six Dispatches in total.

| Case | What the workers did | Observed result |
| --- | --- | --- |
| Two independent writers | Two Sol workers started in Orca-created child worktrees at the same commit. `cf-left` edited `scripts/package.py` and `cf-right` edited `skills/coding-flow/workflow.yaml`. Each flushed its first write and waited for the other before making its final write. | The first-to-final write intervals overlapped by **2.002 seconds** on the same host's monotonic clock. Both Tasks succeeded. Each child contained only its assigned change, and the parent checkout stayed clean. |
| Failure followed by recovery | A missing prerequisite caused the first worker to exit 42 and report failure. After Orca showed the writer had exited and its terminal was released, the coordinator restored the prerequisite and started one retry with `--retry-of`. | Same Task ID, two distinct Dispatches, exit codes **42 → 0**. The retry named the failed Dispatch as its predecessor. Two invocations produced exactly one deliverable. |
| Retry also fails | The first attempt exited 42. After the same exit and release checks, the coordinator restored the first prerequisite. The retry exited 43 on a second missing prerequisite. | Same Task ID, two linked Dispatches, **zero deliverables**. The second prerequisite was then restored. The coordinator left the Task failed and ended the check with no third Dispatch or replacement Task. |

The evidence combines Orca's Task, Dispatch and worker completion records with start and exit records for each invocation, append-only output counts, and the Git diffs in both children. The fixture counted every start and allowed further attempts. The one-retry limit was observed in the coordinator's scheduling decisions.

These were controlled prerequisite failures reported by running workers. Process crashes, ambiguous launch receipts, paired-server recovery, provider quota exhaustion and the optional Opus xhigh route remain outside the live checks. An Orca installation must support the requested models and efforts to execute the corresponding roles.

## Verify a release download

The `.skill` and `.zip` downloads contain identical ZIP bytes. Compare the SHA-256 of the downloaded file to its entry in `package-manifest.json`. The manifest also lists the SHA-256 of each extracted file.

```sh
shasum -a 256 coding-flow.zip coding-flow.skill
unzip -l coding-flow.zip
```

To reproduce the downloads, check out the release tag and run `python3 scripts/package.py`. The packager reads the committed `skills/coding-flow/` tree and writes both downloads and the manifest to `dist/`.
