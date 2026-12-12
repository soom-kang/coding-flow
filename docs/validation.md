# Coding Flow validation

## Policy 6 Lean

Package 4.0.0 was checked with `python3 -B -m unittest discover -s tests -v` (10 tests) on temporary Git repositories. The tests cover Run creation outside the worktree, tier minimums and overrides, Astra 6.3 routes and forbidden efforts, Context pack secret filtering, candidate fingerprints with delta diffs that leave the real index untouched, rendered packets, checks bound to the fingerprint, the acceptance gate, and the release package.

A dry-run comparison with the v3.0.0 skill (Sonnet as conductor, no Orca commands, two requests) planned 1 instead of 3 worker sessions for an empty-label fix and 4 sessions in both versions for a billing-permission refactor. Planning used 72,476 tokens on average against 83,574 (about 13% fewer). It led to two changes: `new_tests` no longer counts cases added to an existing test file, and a single-scope critical change with a clear design skips the Opus design session.

Not yet verified: a live Orca Run of policy 6, Sonnet diff review quality compared with the previous fresh Astra xhigh review, and the actual token and time savings. Measure these from provider per-turn token counts on matching tasks before relying on a savings figure.

## Policy 5 shadow

On December 7, 2026 the working tree based on `851249e` passed **67 offline tests** on macOS with Python 3.15.2. Before implementation the v2.1.0 checkout passed 33. The tests use synthetic provider observations, Task histories and a bounded local transport double. No model turn is needed to reproduce them.

| Check | Observed result |
| --- | --- |
| Version isolation | Archived Policy 4 YAML and all six referenced base procedures matched the original Git blobs byte for byte. The parsed active native role, route, scheduling and speed tables matched Policy 4. Archive links resolve in the base and work layouts. |
| Router CLI, 12 tests | R1/R2 can suggest Sol medium/high while keeping effective Sol xhigh. Unclassified difficult work keeps effective Astra xhigh and holds its recommendation. Pin or binding drift holds. A prior Dispatch delegates to the existing recovery procedure. Optional draft deferral leaves its writer active. |
| Quota, 9 tests | Separate applicable Codex buckets and Claude windows retain the highest observed utilization and earliest expiry. Wrong binding, reset, missing data and contradictory windows return unknown. A full window alone retains the primary design role. |
| Local resource and adapter fixtures, 13 tests | Both tags' headroom/GPU boundaries, stale and unknown metrics, changed model digest, company data exclusion, occupied lock, pressure while running and native writer binding were exercised. Malformed or truncated output was rejected. Timeout, lost response and killed fixture owner left the next request quarantined. No HTTP inference client is enabled. |
| Package layout and operator example | The existing archive writer packaged the working base files into a temporary 45-file archive. After extraction elsewhere the CLI produced effective xhigh and recommended medium. The shell example in the router reference also ran successfully. The release packager reads committed files. |
| Independent review | A separate code review reproduced three issues. After correction, a fresh reviewer verified six public-CLI cases covering missing/unknown difficult risk, both orders of duplicate writer flags, and resource evidence either just inside or exactly at expiry. All three findings were resolved in that scope. |

Reproduce the full suite with `python3 -B -m unittest discover -s tests -v`. For a single stage add `-p test_quota_observation.py`, `-p test_local_draft.py` or `-p test_adaptive_route.py` to that command. The [operator example](../skills/coding-flow/references/adaptive-router.md#reproduce-an-offline-comparison) exercises the installed entry.

The machine reported Apple M4 Max, 38,654,705,664 physical bytes and Ollama 0.40.21. Read-only loopback inventory returned the following variants and zero loaded models at the time. Both entries reported `safetensors` and `nvfp4`. The [current registry](../skills/coding-flow/references/model-registry.json) pins the Qwen digest.

| Tag | Digest prefix | Stored bytes |
| --- | --- | ---: |
| `mimo-v2.6:9b` | `0af2fcf0cdba` | 8,711,267,221 |
| `qwen3.5:4b-mlx` | `61aa3858e9d3` | 3,973,305,013 |

The on-demand sampler returned unknown for required resource fields in the test sandbox. Admission stayed closed. The offline suite used synthetic quota observations.

### Native shadow Run and M4 preflight

On December 7, 2026, Orca 1.4.293 ran a personal shadow fixture in a disposable folder. The original checkout and the copy used in `run_481dbb4371c5` produced the same policy and registry digests. The coordinator saved advisory JSON before assignment using real Run and Task bindings. Replaying the saved inputs reproduced the decision IDs and all CLI output fields.

| Task | Effective and provider-observed | Shadow recommendation | Native evidence |
| --- | --- | --- | --- |
| R1 implementation | Sol 6.2 xhigh | Sol 6.2 medium | `task_8a152976db99`, `ctx_1fa8d455e84a` |
| Frozen fixture review | Fresh Astra 6.2 xhigh | Astra 6.2 xhigh | `task_c469c4ce425b`, `ctx_629d0466339c` |
| Documentation | Sol 6.2 medium | Sol 6.2 medium | `task_db261c98e87f`, `ctx_d403e79b387e` |

The fixture reached technical acceptance with a passing review from a separate provider session. All three Tasks settled successfully and all three decisions reported quota `unknown`. This Run measured assignment and recording. Model performance, account-window savings and company-workflow execution remain unmeasured.

The first Ollama preflight reported zero loaded models. A 60-second no-inference baseline sampled macOS memory pressure 13 times and saw `warning` throughout. Swap remained at 4193.94 MiB during that interval. A synthetic SHA-256 workload run once per second returned p50 9.24 ms and p95 12.26 ms over 61 samples. The normal-pressure gate deferred inference at that preflight.

### Sequential Ollama smoke comparison

A later process check captured both models simultaneously resident at 32K context with memory pressure at `warning`. The Ollama runners were the two largest per-process memory footprints observed, at approximately 8.2 GiB and 3.8 GiB. Several Chrome helpers were also among the largest processes. Once both Ollama models were unloaded, pressure returned to `normal` while Chrome processes remained active. The original warning was also observed when Ollama had no loaded models, so the earlier pressure cannot be attributed to these runners alone.

Two standalone Ollama requests used the same synthetic incident-log handoff, 8192 observed context tokens, a 512-token output limit, and `keep_alive: 0`. Each completed response covered all five factual criteria and used the requested JSON shape. Qwen produced the requested Korean draft. MiMo answered in English. Model response time includes load and generation as reported by Ollama.

| Tag | Response time | Peak observable runner size from `/api/ps` | Pressure and swap-out | Synthetic CPU p95, before → during |
| --- | ---: | ---: | --- | ---: |
| `qwen3.5:4b-mlx` | 3.82 s | 3.84 GiB | Normal, 0 MiB increase | 12.31 → 8.47 ms (13 → 4 samples) |
| `mimo-v2.6:9b` | 5.47 s | 8.22 GiB | Normal, 0 MiB increase | 11.61 → 9.60 ms (13 → 6 samples) |

The first MiMo request was canceled after an inventory probe timed out during loading. The server recorded HTTP 499 for that request. On the completed retry, inventory was sampled independently of host pressure so a transient inventory timeout could not interrupt the host measurements. The final inventory was empty and pressure was normal. This single-input trial gives no reliable estimate of application latency or general draft quality. Policy 5 remained in `shadow` with `balanced` and both local auto-routing candidates disabled.

### Expanded Korean sample with Chrome running

The M4 Max ran three Korean log summaries and three Korean document drafts using synthetic inputs. The evaluator scored Korean prose, JSON shape and five predeclared facts per case independently. Chrome remained open. Each request started at normal memory pressure with an empty Ollama inventory, used `keep_alive: 0`, and was canceled if memory pressure reached `warning`.

| Model | Completed at the evaluated context | Korean | Log facts | Document facts |
| --- | --- | --- | --- | --- |
| `qwen3.5:4b-mlx` | 6 of 6 at 4K | 6/6 | 14/15 | 10/15 |
| `mimo-v2.6:9b` | 0 completed in three starts at 8K, 4K and 2K | Unscored | Unscored | Unscored |

Qwen returned valid JSON in all six answers. The drafts omitted an operating deadline and misread a 02:00 maintenance window and 02:30 update as afternoon times. One release note added a support contact absent from the input. Qwen's Ollama response time had a median of 1.99 seconds. The largest sampled runner size was 3.84 GiB. All six requests stayed at normal pressure with zero observed swap-out increases.

The three MiMo starts tested the same first log sample. Each reached `warning` before a draft completed. Swap usage stayed flat in the 8K and 4K attempts until cancellation. At 2K the swap-out counter rose by 89.94 MiB through the trigger sample. The earlier successful MiMo smoke response used a separate input and load interval.

The local plan was narrowed to human-reviewed Qwen log summaries at 4K. The router requires a planned human review before evaluating local admission, and the fixture requires the same confirmation in the request and its approval. MiMo, local documentation drafts and local test-code drafts are outside the allowlist. Policy 5 used `shadow` at this stage, with `balanced` and automated Ollama inference disabled. All 69 offline tests passed after the scope change. The relocated skill produced the new registry pin, and replay with the earlier live Run pin returned `checkpoint_policy_binding`. [Manual procedure and admission rules](../skills/coding-flow/references/local-runtime.md)

### Role-specific Shadow recommendations

On December 7, 2026, the checkout passed **81 offline tests**, including 18 router tests and seven candidate-evidence tests. Reproduce with `python3 -B -m unittest discover -s tests -q`. [Role matrix](../skills/coding-flow/references/role-model-routing.md) · [Candidate evidence](../skills/coding-flow/references/candidate-evidence.md)

| Check | Observed result |
| --- | --- |
| Before and after replay | A bounded R2 CRUD fixture kept effective Sol 6.2 xhigh. Its recommendation changed from high to medium. The archived package reproduced the previous personal and work pins. The new package returned `checkpoint_policy_binding` for those old pins. The native workflow and the Browser QA, Opus fallback, and local-draft helpers matched the original files byte for byte. |
| Router and review | Synthetic cases covered model/effort capability gates, quota-gated Opus fallback, escalation by risk, and the separation of actual assignment from advisory output. A separate reviewer verified that nine typed inputs without a classified risk held their recommendation while preserving the effective route. Candidate review used validated, candidate-bound implementation records and rejected missing scope, unsupported effort, and conflicting session records. |
| Candidate and validation provenance | Temporary Git repositories covered clean and dirty candidates, stale receipts, checked working bytes hidden from `git status`, both paths of a staged rename, and two worktrees with the same fingerprint. Clean CI required the exact commit. CLI receipts from the sibling worktree stayed unverified. |
| Architecture view | Offline HTML and geometry checks passed. Desktop and narrow Chromium renders completed. The desktop render was inspected for the effective routing, Shadow matrix, and local evaluation sections. |

`balanced` and automated Ollama inference remain disabled. Manual local use remains limited to human-reviewed Qwen log summaries.

### Native Run with the role-specific Shadow matrix

On December 7, 2026, Orca 1.4.293 ran `run_9f816f7e68f3` in a disposable local folder with the personal Policy 5 package `2.2.0-dev.2`. The package policy and registry digests matched the checkout. An Astra 6.2 xhigh Coordinator verified its session before creating the Run. The fixture was a synthetic in-memory card create/update API with one approved source file and three existing tests.

| Task | Shadow recommendation recorded before Dispatch | Effective route and requested model/effort | Orca launch receipt | Codex turn metadata | Task · Dispatch |
| --- | --- | --- | --- | --- | --- |
| Bounded R2 CRUD, `crud_api` | Sol 6.2 medium | Sol 6.2 xhigh | Sol 6.2 xhigh | Sol 6.2 xhigh | `task_8742fb9ff89e` · `ctx_b0940e0ea2fb` |
| Frozen candidate review, `candidate_review` | Fresh Astra 6.2 high | Fresh Astra 6.2 xhigh | Astra 6.2 xhigh | Astra 6.2 xhigh, separate provider session | `task_a4d11410f9a9` · `ctx_7b6a5b89bfd5` |
| Documentation control, no task type | Sol 6.2 medium | Sol 6.2 medium | Sol 6.2 medium | Sol 6.2 medium | `task_0f9d793282d2` · `ctx_a76911a142cc` |

The Coordinator saved all three Shadow inputs and decisions with native Run and Task bindings before launch. Replay reproduced all output fields and decision IDs. Each decision was valid at its Dispatch and recorded `mutates_state: false` and quota `unknown`. The implementation recommendation recorded `task_type_shadow`. The review recorded `review_model_shadow` using the writer's provider-observed Sol 6.2 xhigh session and the accepted file path that survived in the frozen candidate. The local account catalog listed the advisory Astra effort. Provider metadata verified execution at the effective efforts shown in the table. The provider service tier was unverified.

The three tests failed as expected before the patch and passed afterward. The test file was byte-identical. A read-only reviewer checked the same two frozen file hashes, reran all three tests, and reported PASS from a provider session distinct from the Coordinator and implementer. The Coordinator rehashed the candidate and accepted it before documentation. All three Tasks succeeded with one Dispatch each. This folder fixture used file hashes and exercised no Git or CI capture. Browser QA, fallback, quota savings, and quality at the advisory efforts were outside this Run. In `2.2.0-dev.2`, a separate offline `balanced` input returned `checkpoint_policy_binding` with a held effective route. The live Run stayed in `shadow` throughout.

### Balanced first assignments

On December 7, 2026, `2.2.0-dev.3` made `balanced` the default for new Policy 5 Runs and kept explicit `shadow` support. All **85 offline tests** passed, including 22 router tests. Reproduce with `python3 -B -m unittest discover -s tests -q`.

| Check | Observed result |
| --- | --- |
| First assignment and mode pins | The router returned Sol medium for a typed, bounded R2 CRUD fixture in balanced. Explicit Shadow with the same capability returned Sol xhigh as the effective route. Missing or mismatched mode bindings, and the prior Shadow package's pins, checkpointed. The prior package snapshot reproduced the base pins. |
| Roles and recovery | Fixtures covered the typed role matrix, provider approval and destination checks, actual-route quota attribution, first starts versus recovery, review and Browser QA, and required Astra escalation. Automatic local inference was disabled. |
| Local installation | Replaced the previously installed skill with `2.2.0-dev.3` and retained the prior package. Orca 1.4.293 discovered the installed skill. Its pins and full balanced and shadow fixture outputs matched the checkout. |

This rollout used offline routing fixtures. Actual balanced Dispatch behavior, model quality and account consumption remain open for the user's live trial. [Model routing and evidence fields](../skills/coding-flow/references/adaptive-router.md)

### Single-skill package

`v3.0.0` distributes one Coding Flow skill. The router checkpoints retired variant inputs and preserves support for legacy personal envelopes. The default packaging command produces the base ZIP, the identical `.skill` archive and the checksum manifest. Balanced and explicit Shadow select the same respective routes as before for the bounded CRUD fixture. [Router](../skills/coding-flow/references/adaptive-router.md)

All **74 offline tests** passed with `python3 -B -m unittest discover -s tests -q`. The candidate release archive contains 49 files under `coding-flow/`. Its extracted pins matched the checkout and the global installation. Orca and the local skills installer each listed only Coding Flow from this project. The 4K manual log-summary scope, fresh independent review and Browser QA procedures remain in effect.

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

The native test used a local synthetic fixture and a test-only denial. Actual provider limits and AGY browser execution were outside this test. The resume check covered a seeded compatibility Run.

## Workflow policy 3 local acceptance

On December 4, 2026, a local base Orca Run implemented and verified a disposable Selection Pad fixture. The original Astra xhigh coordinator assigned fresh Astra high design after a verified Opus spend denial and user approval. Sol xhigh implemented the feature. Seven Node tests, a fresh Astra xhigh independent review and agy Hydrogen click checks in isolated Chrome passed. Sol medium wrote the Korean README using `write-me`. Screen-reader speech was outside this trial.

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

To package the current revision, run `python3 scripts/package.py`. It reads the committed `skills/coding-flow/` tree and writes the downloads and manifest to `dist/`. To reproduce v2.1.0 or v2.0.1, check out the matching tag and run its `python3 scripts/package.py --base-only` command.
