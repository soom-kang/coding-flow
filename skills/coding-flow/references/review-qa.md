# Review and browser QA

## Independence

Verify each reviewer against all writers, designers, the coordinator and the other reviewer by provider session and Dispatch. Check approval for the exact evidence and destination before dispatch. For Critical, HOLD if Sonnet or Opus is unavailable or unapproved. For ordinary review or design only, allow approved fresh Astra high with `--fallback` and an observed `fallback` of `transfer_denied` before transfer, or `usage_limit_reached`, `spend_limit_reached`, `model_unavailable` with the original `denied_dispatch`. Record reduced independence. Generic 429s, warnings, policy refusal and uncertain liveness do not qualify.

After verifying host metadata use [observe start](conductor.md) with the review role, e.g. `{"role":"review","dispatch":"d2","session":"s2","model":"claude-sonnet-5-5","effort":"high","approval":"a2","fingerprint":"<tree>"}`. Keep the candidate frozen. For Critical use a separate `second_review` Dispatch. In parallel mode register both before collecting results. Wait for both or confirmed interruption before fixing.

## What the reviewer checks

1. Correctness against each criterion in the Context pack.
2. Regressions in code the diff touches or calls.
3. Compare tests to the original criteria and baseline. Reject weakened expectations, disabled cases or fixture changes that hide a regression. Verify execution on this fingerprint. Inline M always requires a separate reviewer.
4. Security and data handling in the changed lines.

Findings need a location and an expected behavior. Style preferences are not findings unless the project instructions require them.

## Browser QA

When observable browser behavior changes, the same review session also checks the running app with a local Playwright CLI (`playwright-cli` or `npx playwright cli`, whichever the project provides).

```sh
playwright-cli --version
playwright-cli -s="$QA_SESSION" open "$TEST_URL" --browser=chrome
playwright-cli -s="$QA_SESSION" snapshot --filename="$EVIDENCE_DIR/initial.yml"
playwright-cli -s="$QA_SESSION" screenshot --filename="$EVIDENCE_DIR/final.png"
playwright-cli -s="$QA_SESSION" close
```

Use an approved local or test URL, a unique session name and synthetic test data. Confirm the served build matches the fingerprint (build ID or response check) before recording observations. Exercise the changed scenarios: clicks, forms, navigation, empty and error states, keyboard and narrow widths where relevant. Report expected and observed behavior per check with evidence paths. If the browser cannot start, report `BLOCKED` with the reason; the conductor records it and does not accept browser criteria.

## Verdict

```sh
flow verdict --run "$R" --reviewer primary --dispatch d2 --session s2 --fingerprint <tree> --evidence <receipt-id> --verdict PASS
```

Use actual IDs. For a primary browser PASS append `--qa <matching-playwright-receipt-id> --qa-until <unix-seconds>` from verified freshness policy. Otherwise use FAIL for a defect and BLOCKED for missing verification. Use `--reviewer second` for Opus. The command records completion and release. Recheck all open findings before a subsequent PASS. A replaced reviewer reads the full diff. A new check receipt invalidates prior votes.
