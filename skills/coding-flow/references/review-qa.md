# Review and browser QA

## Independence

The reviewer is a fresh session from a different model family than the writer: Claude Sonnet 5.5 high for Codex-written code. A second provider rarely shares the writer's blind spots, and reading a diff instead of the whole candidate keeps the input small. Record the reviewer's Dispatch and provider session, and confirm they differ from every writer's.

Before sending code to Claude, confirm the Run records approval for that data and destination. Without it, use the Codex fallback reviewer from `flow.py route --role review --fallback` and note the reduced independence.

## What the reviewer checks

1. Correctness against each criterion in the Context pack.
2. Regressions in code the diff touches or calls.
3. Tests: do they prove the criteria, and did they run on this fingerprint?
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

## Critical types

Critical-type candidates get a second read-only review from `flow.py route --role second_review --writer <writer-model>`. Record it with `flow.py verdict --reviewer second`; both verdicts must be `PASS` on the same fingerprint.

## Acceptance

`flow.py accept` passes only when the workspace still matches the frozen candidate, `flow.py checks` passed on it, and each required review recorded `PASS` on it with `flow.py verdict`. A finding the user explicitly waives is reported as waived; a change after review requires a new candidate and a delta re-review.
