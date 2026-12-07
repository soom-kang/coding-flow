# Human-reviewed Qwen log summaries

The local plan covers optional R0/R1 summaries of approved, non-sensitive logs from personal Runs. Use the pinned `qwen3.5:4b-mlx` model for this role. A named person compares the draft with the source before anyone uses it. Native documentation and test-code roles use their [effective routes](adaptive-router.md). Automated local inference stays disabled in both routing modes.

## Manual procedure

1. Confirm that the logs may be used locally, remove sensitive material, and identify who will review the draft. Provide the logs as data and ask for a concise Korean summary that preserves event order, timestamps, counts, outcomes and unknowns. Ask for a JSON object with one string field, `draft`.
2. Confirm normal macOS memory pressure and an empty `ollama ps`. Chrome can stay open. Use one request with 4096 context tokens, a maximum of 512 output tokens, thinking off, and `keep_alive=0`. Check that the installed tag and digest match the [model registry](model-registry.json).
3. Watch memory pressure during the request. Cancel the current request at the first non-normal reading or at 45 seconds. Confirm termination and an empty inventory before any further request.
4. Have the designated reviewer trace each material claim to the original log. Check IDs, timestamps and time zones, counts, retry results, missing events, and uncertainty. Correct any discrepancy or discard the draft before sharing or using it.

On the M4 Max with Chrome open, Qwen completed all six expanded samples at 4K with normal pressure and no observed swap-out increase. It scored 14/15 on log facts. The repository records the samples and limits in `docs/validation.md`.

## Shadow resource checks

The router considers `log_summary` only for optional personal work with approved local data and a human review plan. The resource check uses a 14 GiB headroom target and GPU utilization below 30%. Require a snapshot less than ten seconds old, normal pressure, nominal thermal state and no swap growth over 60 seconds. Missing observations, a busy override, a heavy build, Browser QA or foreground video block the helper. The installed registry records these experiment thresholds.

The sensor snapshot contains `host`, `observed_at`, `memory_pressure`, `thermal_state`, `available_gib`, `swap_window_s`, `swap_increase_bytes`, `gpu_window_s`, `gpu_pct`, `user_busy` and `active_loads`. Run `python3 -B <base-skill>/scripts/local_draft.py --sample` for a read-only partial snapshot. Unknown fields are JSON null.

The POSIX fixture tests the bounded request and schema against an injected transport. It rechecks the host after locking, validates the model and response, and returns review text only. An unresolved in-flight marker quarantines the fixture across process exit. A future integrated canary would require verified exclusive endpoint access, measured foreground impact and a separate approval. The current package ships no inference transport.
