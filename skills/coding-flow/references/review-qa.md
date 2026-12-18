# Review and browser QA

## Independence and pairing

Verify each reviewer against all cumulative writers (across all epochs and continued parent Runs), designers, explore/capture helpers, the coordinator and the other reviewer by provider session and Dispatch. **No model may review its own changes, even at a different effort** (`gpt-6.3-astra` cannot review changes written by `gpt-6.3-astra`). Check approval for the exact evidence and destination before dispatch.

Plan builder and required reviewers as a pair before building (`flow route` / `flow decide`):

- **Ordinary M/L (non-UI):** `antigravity` `gemini-4-neon high` (requires `--agy-approval` and no AGY write history) → `claude-sonnet-5-5 high` → fresh `gpt-6.3-astra high` (only when Astra did not write; marks `reduced_independence`).
- **M/L UI changes:** `claude-sonnet-5-5 high` with Playwright QA → fresh `gpt-6.3-astra high` with Playwright QA (only when Sol wrote; if Astra already wrote, HOLD). `gemini-4-neon` is excluded from UI review because AGY reviewers only receive frozen artifacts. If Sonnet is blocked before build, pair a Sol build with fresh Astra review+QA.
- **AGY-written S (economy Hydrogen):** both existing checks and independent review are mandatory (`claude-sonnet-5-5 high` → fresh `gpt-6.3-astra high`). Any AGY write history excludes Gemini reviewers and optional support across the Run and its continuations.
- **Critical:** both `claude-sonnet-5-5 high` (including Playwright QA for UI) and `claude-opus-5-5 high` (distinct session from any Critical designer). No fallback; HOLD if either is blocked.

Record `flow decide --run "$R" --role review --fingerprint <tree>` before starting the reviewer, then `observe start` with that `decision_id` (plus `model_verified_evidence` for AGY). Later quota changes never invalidate an already started review or verdict; AGY revocation, model mismatch or fingerprint drift still trigger HOLD.

## What the reviewer checks

1. Correctness against each criterion in the Context pack.
2. Regressions in code the diff touches or calls (diff covers everything since `origin_tree`).
3. Compare tests to the original criteria and baseline. Reject weakened expectations, disabled cases or fixture changes that hide a regression. Verify execution on this fingerprint.
4. Security and data handling in the changed lines.

Findings need a location and an expected behavior. Style preferences are not findings unless the project instructions require them.

## Browser QA and optional support

When observable browser behavior changes, the required primary review session (`claude-sonnet-5-5 high`, or fresh `gpt-6.3-astra high` when Sol wrote and Sonnet is blocked) checks the running app with a local Playwright CLI (`playwright-cli` or `npx playwright cli`, whichever the project provides).

```sh
playwright-cli --version
playwright-cli -s="$QA_SESSION" open "$TEST_URL" --browser=chrome
playwright-cli -s="$QA_SESSION" snapshot --filename="$EVIDENCE_DIR/initial.yml"
playwright-cli -s="$QA_SESSION" screenshot --filename="$EVIDENCE_DIR/final.png"
playwright-cli -s="$QA_SESSION" close
```

Use an approved local or test URL, a unique session name and synthetic test data. Confirm the served build matches the fingerprint (build ID or response check) before recording observations. Exercise the changed scenarios: clicks, forms, navigation, empty and error states, keyboard and narrow widths where relevant. If the browser cannot start, report `BLOCKED` with the reason; the conductor records it and does not accept browser criteria.

Optional support (`gpt-6.1-terra` visual capture for M/L UI, or pre-build `gemini-4-hydrogen` explore for unknown-cause M/L) has **no acceptance authority**. Acceptance does not wait for late optional support reports. Only when Astra reproduces an optional-support finding on the frozen candidate and records `observe --action confirm_finding` with `"reproduced":true` does the candidate switch to `FAIL` (within the 2-round fix budget). Unreproduced notes are recorded without blocking acceptance.

## Verdict

```sh
flow verdict --run "$R" --reviewer primary --dispatch d2 --session s2 --fingerprint <tree> --evidence <receipt-id> --verdict PASS
```

Use actual IDs. For a primary browser PASS append `--qa <matching-playwright-receipt-id> --qa-until <unix-seconds>` from verified freshness policy. Otherwise use `FAIL` for a defect and `BLOCKED` for missing verification. Use `--reviewer second` for Opus. A replaced reviewer reads the full diff from `origin_tree`. A new check receipt invalidates prior votes.
