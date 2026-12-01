# What the beta covers

The standard route was exercised on December 1, 2026 in **Orca 1.4.284** using a disposable Python project. Its label normalization and concurrency-sensitive reservation logic gave the coordinator two different write scopes. The first beta, `v0.1.0-beta.1`, packaged that workflow with a clarification about the review-report location. The [process-exit recovery test](#same-task-recovery-after-a-confirmed-process-exit) covers the updated procedure shipped in `v0.1.0-beta.2`.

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

Both retry cases above began with a worker reporting its own failure.

## Worker process exit and lost launch replies

On December 1, 2026, an Astra 6.2 xhigh coordinator ran two Tasks in one local Orca 1.4.284 Run (`run_cf0d15eb0a01`) against a disposable clone at `d5d499a`. Both original workers ran Sol 6.2 medium.

| Fault injected | What Orca and the coordinator did | Result |
| --- | --- | --- |
| Lost launch reply | The caller closed the read end of the CLI output pipe before submitting one real `worker-start`. It received **0 bytes**. The coordinator matched the Task and original Dispatch to a `completed` request using `request-show`, confirmed the worker was `live`, and replied to that worker's pending question. | **PASS.** One Dispatch, zero retry requests, one recorded output. The original worker completed the Task. |
| Worker process killed | A turn-finished notification arrived while the dedicated terminal worker was still alive. The coordinator kept its write scope reserved. After `SIGKILL`, the OS confirmed the worker PID was gone and Orca recorded `failed / process_exited` without a worker completion report. With zero writers remaining, the coordinator submitted one `--retry-of` request on the same Task. | **Exit detection and duplicate prevention passed. Linked retry failed.** The Task was `ready`. Orca returned `task_not_startable`, which requires a `failed` or `blocked` Task for this operation. The crash Task had one original Dispatch, zero retry Dispatches and zero outputs. |

For the killed worker, the provider transcript records one invocation of the entry probe. The terminal sandbox denied its optional `ps` call before the probe wrote its entry record. The observer independently matched the process to the Dispatch by executable, working directory, TTY and start time, then verified its exit. The coordinator stopped at the rejected retry. It left the Task and its Dispatch history intact.

The reply-loss check covers the local caller's output pipe. Network interruption, paired-server recovery, provider quota exhaustion and the optional Opus xhigh route remain untested.

## Same-Task recovery after a confirmed process exit

Orca 1.4.284 explains the earlier `task_not_startable` result in its installed `worker-teardown` guide. When a terminal worker exits without `worker_done`, Orca fails its Dispatch and ordinarily returns the Task to `ready`. A tripped circuit breaker fails the Task instead. The CLI accepts `--retry-of` only for an eligible latest Dispatch on a `failed` or `blocked` Task. The revised [recovery procedure](../skills/coding-flow/references/review-recovery.md) uses a fresh Dispatch on the existing ready Task and records its predecessor in the Run. Both start paths share one recovery allowance per Task.

**PASS on December 1, 2026.** An Astra 6.2 xhigh coordinator used the revised global skill in local Run `run_f822137a6ce4`. The fixture wrote a uniquely named file on every delivery, so a duplicate would have been visible.

| Stage | Evidence on Task `task_e2e6afc5d423` |
| --- | --- |
| Original worker | Dispatch `ctx_27299bc21f8e` recorded one entry and zero deliverables. After a targeted `SIGKILL`, the OS confirmed the PID had disappeared. Orca reported `failed / process_exited`, execution-host liveness `exited` and Task state `ready`. |
| Recovery | After confirming exit, the coordinator reserved the Task’s one retry and submitted one local `worker-start --run … --task …` with the original placement. Orca created `ctx_4cd2f6527739` on the same Task. Its native `retry_of_dispatch_id` was null. The Run record linked it to `ctx_27299bc21f8e`. |
| Completion | The recovery worker entered once, wrote one deliverable and reported success. The Task completed. The Run had one Task, two accepted starts, two Dispatches and one output file. The coordinator rechecked the completed Task and its two Dispatches. No third start or second output appeared. |

This test killed the worker before it produced an output. Recovery after a crash during an external side effect still requires independently reconciling that effect.

## Verify a release download

The `.skill` and `.zip` downloads contain identical ZIP bytes. Compare the SHA-256 of the downloaded file to its entry in `package-manifest.json`. The manifest also lists the SHA-256 of each extracted file.

```sh
shasum -a 256 coding-flow.zip coding-flow.skill
unzip -l coding-flow.zip
```

To reproduce the downloads, check out the release tag and run `python3 scripts/package.py`. The packager reads the committed `skills/coding-flow/` tree and writes both downloads and the manifest to `dist/`.
