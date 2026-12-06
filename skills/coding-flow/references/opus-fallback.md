# Policy 3 Opus design fallback

The coordinator applies this fallback to Opus design Tasks, including revisions. A confirmed provider denial allows a fresh Astra worker at the planned design effort. An explicit requirement for an Opus-only deliverable takes precedence over automatic substitution.

## Check at the point of assignment

Identify the execution host, selected provider account (an opaque nonsecret label), Opus model and Run. Check the latest trusted evidence for **that binding** before each Opus start and after an Opus failure. Sources include a typed Orca escalation or provider error tied to the Dispatch, and a currently available provider usage report for the bound account. Inspect scoped receipts using `worker-show` and, if needed, `worker-read`. Orca's installed-agent and account lists identify configuration; they cannot establish remaining quota. Claude Code's available usage windows expose percentages and reset times. The session's remaining context percentage measures a different resource. [Claude Code usage fields](https://code.claude.com/docs/en/statusline) · [Provider error codes](https://platform.claude.com/docs/en/api/errors)

Normalize only an explicit denial: an enforced usage limit (e.g. Orca `usageLimitReached`), a confirmed exhausted spend limit (e.g. provider `enforced_spend_limit_reached`), or a definitive provider refusal of the requested model for this binding. Utilization alone, including a rounded 100% when overage status is unknown, cannot establish denial. A generic 429, temporary overload, network error, authentication/permission failure, context exhaustion, unknown model typo or a worker's unsupported assertion follows ordinary error handling. Use existing authorized observations. Do not issue a paid probe or change credentials, accounts, billing or status-line configuration. Record only the scoped classification and source locator.

Use the latest observation in the Run record. For example, an authenticated denial can be represented as:

```json
{"run":"<run>","host":"local","account":"<bound-account-label>","model":"claude-opus-5-5","denial":"usage_limit_reached","source":"<native-receipt-id>","observed_at":1770000000,"resets_at":1770003600}
```

Use Unix epoch seconds. Set `resets_at` only when the provider attributes it to the limit that blocked this request. For example, a weekly window reset shown alongside an individual spend denial leaves the spend reset unknown. Omit the evidence option when no applicable information exists. Supersede a denial immediately on newer evidence of recovery or a change in identity. When the account is indeterminate, use an empty account argument for preflight. A denial directly attributed to the current running Dispatch still applies to that attempt: use its native Dispatch ID as a one-attempt account label in both inputs. Never reuse this label to skip Opus on a later Task. Reuse a denial with no provider reset for at most five minutes from observation; never refresh its timestamp by rereading it. The helper has no side effects:

```sh
python3 <skill>/scripts/opus_route.py --role design --run <run> --host <host> --account <label> --evidence <latest-observation.json>
```

The helper prints `primary` or `fallback`. For a first assignment, missing, unreadable or expired evidence selects the primary. The helper reports unreadable input on stderr. During an already-failed launch, `primary` does not authorize restarting the failed worker. If a current fallback is itself unavailable, hold the stage. Record requested and actual model/effort, evidence time, reset if known, and the native receipt.

## Apply to the same Task

- **No prior start or reservation.** Reconcile native history. A confirmed denial selects a fresh Astra worker as the first assignment at the stage's original effort. This consumes zero retries. If another request is in flight, reconcile it first.
- **An Opus attempt already exists.** Match receipt, latest Dispatch, Task and any accepted output. Accept a complete valid output. If design work remains, transfer verified partial work and outstanding decisions. If the original worker is still live waiting for quota reset, use a guarded `worker-stop --dispatch <id>` only for the positively identified worker owned by this Run under the user's authorization. Check the receipt, Task settlement and execution-host exit. On uncertain liveness, ownership, pending stop, `stop_unknown` or ambiguous launch keep the reservation and hold. Preserve previously accepted work.
- **Confirmed exit and remaining work.** Apply the [same-Task recovery rules](review-recovery.md#failure-and-retry). Reserve the shared one-retry budget durably before issuing the replacement. Repeat the recorded placement and specify `--agent codex --model gpt-6.2-astra --effort <stage-effort>`. For an eligible `failed` or `blocked` Task, use `--retry-of` on its latest Dispatch. For a Task Orca returned to `ready` after confirmed exit and settlement, start a fresh Dispatch on that Task and record the predecessor. Read the actual Task state after a guarded stop and honor the recovery action in its receipt. Never force the state. When there is no safe start, a refusal, an exhausted budget or an ambiguous output, checkpoint. On re-entry consult Task, predecessor, reservation and replacement receipt together. Never add a second automatic recovery slot for changing model.
