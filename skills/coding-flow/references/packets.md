# Worker packets

Run `flow context --run "$R" --paths <paths>` once with relevant paths. Add `--max-entries 50` only when a worker needs a repository map. Give each worker only the approved files for its role. Render with `flow packet --run "$R"` and the options below, inspect the result and use its path as the native task spec. For AGY workers, verify actual agent, model, effort, session and Dispatch before transferring packet or repository data.

| Options | Additional evidence |
| --- | --- |
| `--role build --scope <paths> [--task <objective>]` | Approved subset, checks, change notes. For children include the base and transferable patch requirements. |
| `--role design --task <blocking-question>` | Unresolved alternatives and contract only. |
| `--role review --reviewer primary [--browser <approved-target>]` | Frozen Run diff (from `origin_tree`), current check log, criteria. |
| `--role review --reviewer second` | Same evidence, independent review of contracts, recovery, data and permissions. |
| `--role explore [--task <question>]` | Approved minimal scope only (pre-build M/L unknown cause, read-only). Output goes to the writer only, never to reviewers. |
| `--role capture --browser <approved-target>` | Approved UI target only (read-only visual capture, no acceptance authority). |

Only send approved findings with `--findings <file>`. Use `--session <verified-reviewer-id>` for an eligible standard-profile non-AGY delta experiment. Use `--full` on scope, contract, check, security or identity changes. Keep author rationale and prior verdicts private. Never attach raw logs, binary patches or secrets.
