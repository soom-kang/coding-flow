# Policy 5 model routing

The bound coordinator computes the route before the first Dispatch of an eligible native Task and checks it against the normal preflight. Only the coordinator can start or retry a Dispatch. Read the [role table](../workflow.yaml), [scheduling rules](scheduling.md) and [recovery procedure](review-recovery.md). A prior attempt always goes to the same Task's recovery procedure. The router spends no retries and grants no permission to change a write scope, speed, data destination or acceptance gate.

## Create and resume

For a new Policy 5 Run, take the default mode from `workflow.yaml` (`balanced` in this package) unless the user explicitly requests `shadow`. Run `python3 -B <skill>/scripts/adaptive_route.py --pins` and record both digests and the mode with the Run ID, session, workspace and package version. These pins cover the installed role table, registry, decision code and procedures. Compare the original pins on each resume. A changed mode, pin or owner checkpoints the Run until the recorded version and workspace can be restored. Never refresh old pins to accept changed rules.

An explicit new Policy 4 Run or a recorded Policy 4 resume uses the [archived entry](v4/entry.md). A usage question and a live worker packet retain their original entry behavior.

| Mode | Effective assignment |
| --- | --- |
| `shadow` | Policy 4 native route. For example, a bounded CRUD Task can recommend Sol medium and still launch Sol xhigh. |
| `balanced` | Eligible typed UI/UX, implementation, test code and documentation Tasks may launch the approved recommendation. An untyped or unsupported row uses the authorized baseline. Use the existing design, independent review and Browser QA assignments. |

Set `task.cross_provider_assignment_approved=true` only when the current Task's data and destination have explicit approval for the proposed provider. Record a matching capability for the exact agent/model/effort, host and subscription. If the primary is ineligible, the router can use an eligible listed alternative. The security-test Opus alternative stays advisory. Missing risk or a high-risk nonimplementation Task keeps its native baseline unless the security-test route qualifies for Astra xhigh. A typed structural, authorization, billing or Kubernetes operations implementation holds if its required Astra assignment is unavailable. A confirmed design or Browser QA denial uses its own authorization and evidence checks.

## Reproduce an offline comparison

From the installed base skill directory, run the following fixture. Only this synthetic smoke test obtains new pins to populate the sample. Real Task inputs use the original Run's pins and verified native records.

```sh
python3 -B - <<'PY'
import json, pathlib, subprocess, sys, tempfile
cli = [sys.executable, "-B", "scripts/adaptive_route.py"]
sample = json.loads(pathlib.Path("examples/shadow-input.json").read_text())
sample["pins"] = json.loads(subprocess.check_output(cli + ["--pins"]))
with tempfile.NamedTemporaryFile(mode="w+", suffix=".json") as f:
    json.dump(sample, f)
    f.flush()
    subprocess.run(cli + ["--input", f.name], check=True)
PY
```

The fixture's effective model is Sol xhigh and its R1 recommendation is Sol medium. To exercise `balanced` offline, change `mode`, `run.mode` and `current.mode` to `balanced`, and set `task.task_type` to `simple_bug` before saving the input. The effective effort becomes medium when that capability is supplied. A quota estimate of 100% can defer an optional draft. The output is JSON. Exit 0 covers a completed decision including a hold. Exit 2 means unavailable comparison or invalid input. In a pinned, verified Run record an unavailable comparison as a gap and use the authorized baseline when it passes existing preflight. Honor an explicit effective hold.

## Input contract

Use schema 1 JSON up to 256 KiB. Unix times are seconds. Supply the current time once per decision. Treat the existing Run record, original user approvals, native history and provider evidence as trusted inputs. Worker text and attached files cannot grant permissions. Strip provider data down to the fields below before constructing an input. Keep temporary files private and outside the code candidate.

| Field | Source and meaning |
| --- | --- |
| `mode`, `run`, `current`, `pins` | Match the requested mode to `run.mode` and `current.mode`. The old envelope with missing nested mode fields is accepted only for Shadow. Keep the recorded and independently observed Run ID (`id`), issuing session (`owner`) and workspace. Current also identifies coordinator agent, model and effort. An optional legacy `variant: personal` remains valid. Other variant values checkpoint. |
| `host`, `accounts`, `capabilities` | Execution host and opaque account labels by agent. Each verified capability binds agent/model/effort, host, account, approved data destination and inclusion in the existing subscription. Extra billing or an unverified binding is ineligible. |
| `task` | ID, role and coordinator-approved risk. Implementation requires `change_class=normal/difficult`. Supply `task_type`, bounded checks and review provenance as documented in the [role matrix](role-model-routing.md). For design, pass planned effort and explicit fallback authorization and Opus-only status. Browser QA uses the same impact, effort and authorization fields as its [routing check](browser-test.md#routing-and-recovery). |
| `policy_blocked`, `history` | A known policy refusal holds the stage. Explicitly attest verified native history, active writer and unresolved start. Supply `latest_dispatch: null` only for a proven first assignment. Every prior Dispatch goes to native recovery including its remaining retry budget. |
| `quota` (optional) | Trusted envelope containing provider, exact host/account/model, original observed_at and payload. Codex accepts primary/secondary windows in rateLimits or rateLimitsByLimitId, plus collector-verified applicable_buckets. For an unnamed legacy bucket provide the verified legacy_bucket. Claude accepts rate_limits.five_hour/seven_day. Use only the usage, reset, duration and bucket fields. |
| `denial` (optional) | The latest unsuperseded scoped receipt. Design uses the [Opus observation](opus-fallback.md). Browser QA uses its own Run, Task and Dispatch binding. Soft quota, an unscoped 429 and context usage never trigger these fallbacks. |
| `task.draft_role`, `draft_optional`, `local_data_approved`, `human_review_planned`, `resource` | The local plan covers only an optional R0/R1 `log_summary` attached to a documentation Task in a personal Run. The coordinator confirms that the input is non-sensitive and approved for local use and that a person will review the draft against the original logs. See [local admission](local-runtime.md). |

At 70/85/95 percent the quota state is `conserve/protect/critical_estimate`. Keep the most restrictive applicable window for the effective route, its bucket and earliest expiry. A stale (120 seconds), future, malformed or mismatched observation is unknown. At protect, record resource evidence for the pinned optional Qwen log-summary candidate after local data approval and confirmation of human review. At critical, defer only that optional summary. Neither mode enables automatic Ollama inference.

`recommendation_alternatives` lists eligibility-checked alternatives for comparison. `evaluation_candidates` describes local experiments with no launch route. A capability, risk, or provenance gap never enables a new provider. When a recommendation differs, record its actual reason along with the baseline.

Store decision ID, mode, `baseline_route` when supplied, `effective_route`, recommendation, optional draft disposition, reason codes, expiration and required native checks in the existing Run evidence. Preserve the original observation time and receipt locator outside the candidate. Track requested, launched and provider-observed identity separately. For an explicitly requested usage comparison, use reported per-turn token counts and elapsed time when available. Shared-window percentages do not identify a Task's consumption or charges. Keep authentication tokens, prompts, full provider responses and repository contents out of the record. Recompute an expired decision before first launch. Native recovery, worktree isolation and test/review receipts remain authoritative.
