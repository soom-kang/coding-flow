# Resuming policy 1-7 Runs

Package 4.2.0 contains only policy 8. Runs recorded with an earlier policy keep their original rules, coordinator and workspace, and finish on the package that created them. Never auto-convert an in-flight Run to Policy 8.

| Recorded policy | Package |
| --- | --- |
| 1 | `v0.1.0-beta.2` |
| 2 | `v1.0.0` |
| 3 | `v2.0.1` |
| 4 | `v2.1.0` or `v3.0.0` (`references/v4/entry.md`) |
| 5 | `v3.0.0` |
| 6 | Verified v4.0.1 patch on v4.0.0, or `v4.0.1` once released |
| 7 | `v4.1.0` |

For Policy 7 Runs, `flow.py` in 4.2.0 returns HOLD and directs you to finish on `v4.1.0` with the original owner, workspace and evidence root. For a Policy 8 rollback, route only new Runs back to `v4.1.0` while in-flight Policy 8 Runs finish on `4.2.0`.

Install the required tag for the affected project only, so other projects keep 4.2.0:

```sh
npx skills add https://github.com/soom-kang/coding-flow/tree/<tag>/skills/coding-flow --skill coding-flow --agent codex claude-code
```

Run it from the project root without `--global`. If a global 4.2.0 install is also present, confirm the session loaded the tag's `SKILL.md` (its `metadata.version`) before resuming. Resume with the recorded coordinator (Astra 6.3 high/xhigh for policies 6–7; Astra 6.2 xhigh for policies 3–5). Remove the project install after the Run settles. Do not convert an in-flight Run to policy 8: start a new Run (or use Policy 8 `--continues` only for Policy 8 preserved changes) for remaining work.
