# Resuming policy 1-6 Runs

Package 4.1.0 contains only policy 7. Runs recorded with an earlier policy keep their original rules, coordinator and workspace, and finish on the package that created them.

| Recorded policy | Package |
| --- | --- |
| 1 | `v0.1.0-beta.2` |
| 2 | `v1.0.0` |
| 3 | `v2.0.1` |
| 4 | `v2.1.0` or `v3.0.0` (`references/v4/entry.md`) |
| 5 | `v3.0.0` |
| 6 | Verified v4.0.1 patch on v4.0.0, or `v4.0.1` once released |

For Policy 6 use the protected patch with original owner and workspace. Re-establish writer and reviewer identities before acceptance. If the patch is unavailable, HOLD. For a Policy 7 regression route only new requests to that patch. Never convert an in-flight record.

Install that tag for the affected project only, so other projects keep 4.1.0:

```sh
npx skills add https://github.com/soom-kang/coding-flow/tree/<tag>/skills/coding-flow --skill coding-flow --agent codex claude-code
```

Run it from the project root without `--global`. If a global 4.1.0 install is also present, confirm the session loaded the tag's `SKILL.md` (its `metadata.version`) before resuming. Resume with the recorded coordinator (Astra 6.2 xhigh for policies 3-5). Remove the project install after the Run settles. Do not convert an in-flight Run to policy 7: start a new Run for the remaining work instead.
