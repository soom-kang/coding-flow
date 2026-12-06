# Coding Flow validation

## Policy 4 Browser QA PoC

On December 6, 2026, two independent subscription sessions exercised the same two local Selection Pad builds with Playwright CLI 0.1.22 and installed Chrome. The control uses the previous synthetic fixture. The defect changes the selection cap from three to four. HTTP response fingerprints and the actual browser URL identified the builds. Each session started with fresh, nonpersistent browser state and checked initial state, click progression, the cap, reset, keyboard activation and a 390 × 740 viewport. The coordinator inspected all four viewport captures.

| Agent and evidence | Control | Injected defect | Driver calls | Approximate turn wall time |
| --- | --- | --- | --- | --- |
| Claude Sonnet 5.5. Provider assistant metadata reported high. Claude reported Fast off. | 6 PASS | 5 PASS, CAP FAIL at count 4 | 38 | 50 s |
| Codex GPT-6.1 Sol. Native Codex turn context reported high. Standard was requested and the Fast feature was disabled. The context omitted the observed tier. | 6 PASS | 5 PASS, CAP FAIL at count 4 | 38 | 158 s |

Each agent detected the deliberate defect and gave it no PASS. This is a small comparison with one completed turn per model and two builds per turn. No usage-limit improvement, subscription consumption, or performance comparison to the earlier AGY trial was established.

The first Sol attempt was blocked by its macOS daemon cache permissions. An isolated cache got past that error, then Chrome exited with SIGABRT inside the nested sandbox. The successful Sol run used named, nonpersistent browser sessions opened on the approved host with local fixtures. Sol issued the same Playwright CLI interactions from its existing sandbox. An intermediate host run caught the defect by keyboard but exposed a fixture wrapper bug with frame-prefixed refs. The completed run also captured the full pointer checks after the wrapper fix. A separate isolation check left two sessions on the same URL concurrently and verified counts of one and zero after a click in only one session.

Orca 1.4.291 exposed the native model and effort flags. The caller had no bound coordinator identity, so these two model turns ran as a standalone PoC. Tests cover scoped denial, ready/failed/blocked recovery decisions, lost-start holds, the one-retry limit, missing evidence, speed opt-in and policy links with synthetic inputs.

## Policy 4 native Orca acceptance

On December 6, 2026, a verified Codex Astra 6.2 xhigh session on Orca 1.4.291 started the test Runs with Standard speed. Three native Tasks and four Dispatches covered normal Browser QA, same-Task recovery and Policy 3 compatibility.

| Case | Observed result |
| --- | --- |
| Native Browser QA | PASS. Sonnet 5.5 high used Playwright on the frozen Selection Pad control. The browser log and viewport capture matched the approved URL, candidate fingerprint and unique browser session. |
| Same-Task recovery | PASS. A separate Sonnet Dispatch reported a controlled model-unavailable condition. After confirming its exit and reserving one retry, Astra started a fresh Codex GPT-6.1 Sol high Dispatch with the native predecessor link. Sol passed the same browser checks in a separate session. The recovery Task had exactly two Dispatches. |
| Policy 3 resume | PASS. The original owner returned to a seeded policy 3 Run in the same workspace and completed its existing read-only checkpoint. The archived browser procedure matched the v2.0.1 tag. |

The native test used a local synthetic fixture and a test-only denial. It did not exercise an actual provider limit, company Gemini Web or AGY browser execution. The resume check covered a seeded compatibility Run.

## Workflow policy 3 with and without Gemini Web

On December 4, 2026, two local Orca Runs independently implemented and verified the same disposable Selection Pad fixture. Both kept their original Astra xhigh coordinator, exercised a fresh Astra high design assignment after a verified Opus spend denial and user approval, and finished with a Korean README written by Sol medium using `write-me`.

| Path | Observed result |
| --- | --- |
| Base workflow | Zero Gemini Web requests. Sol xhigh implemented the feature. Seven Node tests, a fresh Astra xhigh review, and agy Hydrogen click checks in isolated Chrome passed. |
| Work workflow | Three separate company Chrome conversations produced design findings, a Neon Low frontend patch, and a final code `PASS` after clarification. Sol xhigh applied the patch. Six persistent Node tests, a separate supplemental run of seven checks, and the independent Astra xhigh review passed. |
| Work browser test | agy Hydrogen Medium made 34 isolated Chrome tool calls independently of Gemini Web. Clicks and actual keyboard input verified the cap, Reset reachability, and activation after reset. Forced event delivery and no-op text writes were verified in Node. |

Gemini Web automation prepared and verified the packets and relayed the results into Orca. The work trial used manual Send in the signed-in company Chrome profile. An early submission returned `1211` and other attempts left the prompt pending or restored the draft. The trial did not establish the cause. Chrome reported one resource 404 with an unidentified request URL in the work fixture. Screen-reader speech was not measured.

## Workflow policy 2 on Orca 1.4.287

Release `v1.0.0` includes the workflow policy exercised here. On December 3, 2026, the globally installed policy ran in a disposable local Orca profile. A single Astra 6.2 xhigh Coordinator owned Run `run_b6a1479aafe3`. The positive fixture supplied a current, scoped Opus denial before either assignment. The denial was controlled test input. Orca created real Tasks and Dispatches, and the selected providers executed the work.

| Case | Result | Native evidence |
| --- | --- | --- |
| Design with Opus unavailable | PASS. A fresh Astra 6.2 high produced one design in its completion. The first assignment used zero retries. | `task_30ee60eb0e52` / `ctx_fdde2af0710f` |
| Implementation and first review | PASS. Sol 6.2 medium wrote one Python file. A different Sol 6.2 xhigh tested three integer inputs. | `ctx_73b81677d150` and `ctx_344307d91d6a` |
| Independent review with Opus unavailable | PASS. A fresh Astra 6.2 xhigh verified the frozen file and raw test results and returned one PASS verdict. The first assignment used zero retries. | `task_ee248e0206b2` / `ctx_7e1a345c348d` |
| First review cannot finish | PASS. A separate Sol 6.2 xhigh reported a missing input and the Task failed. Its branch had zero Astra substitutions and zero final-review starts. | `task_e9f3f5f1724a` / `ctx_d6881c2207d7` |

Native Dispatch provenance identified the same owner for every start. Each listed Task had one Dispatch and one completion. Provider turn records confirmed the models and efforts, and the final reviewer's provider session differed from the Coordinator, designer, implementer and first reviewer. The final packet contained the requirement, acceptance criteria, candidate location and hash, and raw checks. The fixture produced one source file and zero duplicate deliverables. Both reviews measured SHA-256 `f3cb2fb20c94236ccc03aae3bbc9f1358bbb749e9aedf4fb56494b80d935c1fc` and verified the pairs `(-2,-4)`, `(0,0)` and `(3,6)`.

**Live spend limit and uncertain stop.** After a successful Sol first review of a separate four-byte candidate, the Coordinator assigned independent review Task `task_fde888491e63` to a fresh Opus CLI configured for high effort. Orca recorded `usageLimitReached`, and the exact provider transcript identified an individual spend limit before a review was produced. The installed helper selected `fallback` using the original observation timestamp and a Dispatch-scoped account label. The error record reports high effort and a synthetic error-model marker. The CLI selected Opus 5.5; no successful Opus inference was observed. The provider displayed a reset for its weekly window and supplied no reset for the individual spend limit. The Coordinator's guarded stop for Dispatch `ctx_ac7145af0d6a` returned `stop_unknown` with `processAction: none` because the fixture operator owned the terminal. Orca showed the process live and the Task blocked. At that checkpoint the Task had one Dispatch, zero retries and zero review deliverables.

**Post-start design substitution on the same Task.** With no quota evidence, design Task `task_579e1d77bad6` started an Opus high Dispatch, `ctx_3ea457918b75`. Its CLI stalled at a permission prompt before receiving the brief. The readiness failure alone did not trigger substitution. After Orca confirmed release and process exit with zero plan files, the test injected a newly scoped, test-only model-unavailable observation. The Coordinator reserved one retry and issued one `--retry-of`. New Dispatch `ctx_c857cea43f00` ran Astra 6.2 high in the original workspace, produced one plan file and reported success. The same Task completed with two non-overlapping Dispatches, one accepted plan and zero duplicates. The primary never performed an Opus inference in this case.

An additional attempt to bind a standalone structured chat returned `terminal_handle_stale` and left its Task with zero Dispatches.

Run `python3 -B -m unittest discover -s tests -v` to check scoped quota decisions, absent or expired observations, generic errors, and the Sol exclusion. The unknown-reset observation also expires when replayed at the five-minute boundary.

**Lost reply and exhausted retry on v2.** On Task `task_a051bba53c15`, the caller discarded a real start's stdout and received zero bytes. Its exit code was visible. The Coordinator found the one original Dispatch `ctx_4beaf43b9c56` and its completed mutation receipt without resubmitting the start. The Sol medium worker reported a missing prerequisite. After its release and proven exit, the Coordinator restored that prerequisite, recorded its single retry reservation, then started `ctx_aa8be7c34f50` with a native link to the original Dispatch. The retry failed on a second missing prerequisite. The Task had two Dispatches, zero deliverables and no third attempt. This exercised loss of the response body at the caller. Network or paired-host interruption remains untested.

## Public beta on Orca 1.4.284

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

The December 1 reply-loss check covered the local caller's output pipe. That run did not exercise network interruption, paired-server recovery, provider quota exhaustion or the optional Opus xhigh route.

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

`coding-flow.skill` and `coding-flow.zip` contain identical ZIP bytes for the base skill. Compare each downloaded file's SHA-256 to its `archives` entry in `package-manifest.json`. Use `files` for extracted base checksums.

```sh
shasum -a 256 coding-flow.zip coding-flow.skill
unzip -l coding-flow.zip
```

To reproduce the v2.1.0 or v2.0.1 base downloads, check out the matching tag and run `python3 scripts/package.py --base-only`. The packager reads the committed base skill tree and writes the downloads and manifest to `dist/`.

The v2.0.0 release also includes `coding-flow-work-bundle.zip` with sibling `coding-flow/` and `coding-flow-for-work/` directories. Use its manifest's `archives` to verify the ZIP and `work_bundle_files` to verify its contents. To reproduce those downloads, check out `v2.0.0` and run `python3 scripts/package.py`.
