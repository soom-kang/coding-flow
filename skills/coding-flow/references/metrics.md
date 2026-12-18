# Offline comparison and operational metrics

Use one chronological stream per arm. No automatic provider access. Supply only opaque pseudonyms and verified numeric measurements. Never include prompts, paths, logs or actual account identifiers. From the installed skill directory, set E to the private Run evidence directory outside the worktree.

**Measurement notice (Policy 8):** Neon review quality and Policy 8 token, wall-time or quota savings have **not** been measured in live Orca Runs. Do not claim savings or quality parity until verified observations are collected below. Unmeasured values stay `null` (never `0`).

For per-turn usage, report unique provider responses as `response_count`, the first response's input as `first_input_tokens` on the first turn of each fresh session, and measured `pre_build_tokens` per turn (zero after implementation begins, omit if the boundary is unknown). The summary sums first inputs once per session. Use `input_uncached_tokens`, `cache_read_tokens`, `cache_write_tokens`, `output_tokens` and `reasoning_tokens` as breakdowns. Never add them to `total_tokens`. Missing breakdowns and cumulative-only fields remain null.

```sh
printf '%s\n' '{"request_id":"q1","run_id":"r1","event_id":"e1","session_id":"s1","turn_id":"t1","role":"build","usage_source":"turn","total_tokens":80,"wall_ms":900,"result":"accepted"}' |
  python3 -B scripts/metrics.py event >> "$E/usage.jsonl"
python3 -B scripts/metrics.py summary < "$E/usage.jsonl"
```

Synthetic single-turn example yields 80 tokens and 900 ms per acceptance. Record every turn including retries, optional support (`explore`, `capture`), AGY (`antigravity`, `gemini-4-neon`, `gemini-4-hydrogen`), Terra (`gpt-6.1-terra`) and failed requests. Use stable request IDs on resume and continuation. Include `logical_task_id`, `native_task_id`, `dispatch_id`, `session_id`, `turn_id` when available. Keep `requested`, `launched` and `observed` model/effort pairs separate. Use `null` for missing observations. Safe schema is in `metrics.py`. Invalid input or conflicting duplicates exit 2. Serialize append operations and reconcile by event ID.

- Use provider-confirmed non-overlapping `total_tokens` only. Keep cache, reasoning and output details separate. Use one source per session. For cumulative counters send `kind` `baseline` before the first measured turn. Resets and incomplete usage make unit cost unknown.
- Default `kind` is `turn`. Record `wake`, `fix`, `defect` (`severity`), `violation` and `end` separately. Use `role` `mixed` if inseparable. Record `end` result `accepted`, `fail`, `blocked` or `hold` with `wall_ms` from original request start through final disposition. Do not add overlapping worker times.
- Track added valid defects, missed defects, false positives, rework and violations. If a required defect miss or permission/isolation violation is confirmed, halt AGY transfer approval for new Runs and notify the user. Counts reflect supplied observations only; this tool cannot establish completeness or provider billing semantics.
