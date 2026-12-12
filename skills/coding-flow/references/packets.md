# Worker packets

`flow.py packet` renders every packet from the Run record, so packets stay short and consistent and the conductor does not spend a turn composing them. Each packet starts with the Context pack path: the pack already holds the objective, criteria, checks, instruction files and repository map.

| Role | Command | Adds |
| --- | --- | --- |
| build | `flow.py packet --run <run> --role build --scope <paths> [--task "<scope objective>"]` | write scope, checks, report fields |
| review | `flow.py packet --run <run> --role review [--browser "<url, start command>"] [--findings <file>]` | fingerprint, `candidate.diff`, `checks.log`; with `--findings`, `delta.diff` and the findings to close |
| design | `flow.py packet --run <run> --role design [--task "<question>"]` | `plan.md` contents |

Packets land in `<evidence>/packets/`. Pass the file to `task-create --spec-file`.

## When to edit a rendered packet

- **L child worktrees:** add the base revision and ask for a transferable delta (patch path or branch).
- **Scope-specific constraints** the Context pack does not cover, such as an API contract from `plan.md`.

Keep the author's reasoning, planner transcripts and earlier verdicts out of review packets; only the findings a re-review must close belong there. A reviewer that reads the author's case tends to agree with it.

The build report's "files you had to read" line tells you what the next Context pack should list with `context --paths`.
