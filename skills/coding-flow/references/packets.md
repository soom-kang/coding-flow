# Worker packets

Run `flow context --run "$R" --paths <paths>` once with relevant paths. Add `--max-entries 50` only when a worker needs a repository map. Give each worker only the approved files for its role. Render with `flow packet --run "$R"` and the options below, inspect the result and use its path as the native task spec.

| Options | Additional evidence |
| --- | --- |
| `--role build --scope <paths> [--task <objective>]` | Approved subset, checks, change notes. For children include the base and transferable patch requirements. |
| `--role design --task <blocking-question>` | Unresolved alternatives and contract only. |
| `--role review --reviewer primary [--browser <approved-target>]` | Frozen Run diff, current check log, criteria. |
| `--role review --reviewer second` | Same evidence, independent review of contracts, recovery, data and permissions. |

Only send approved findings with `--findings <file>`. Use `--session <verified-reviewer-id>` for an eligible delta experiment. Use `--full` on scope, contract, check, security or identity changes. Keep author rationale and prior verdicts private. Never attach raw logs, binary patches or secrets.
