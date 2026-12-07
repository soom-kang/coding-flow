"""Summarize an injected, scoped quota snapshot without I/O.

The trusted collector binds provider ("codex" or "claude"), host, opaque
account, exact model and observed_at (integer epoch seconds) in an envelope.
Its payload is the Codex account/rateLimits/read result or Claude statusline
object. The caller supplies the expected scope independently. If a collector
cannot establish the account or the model's applicable buckets, omit the
observation. Provider account IDs and display names are never bindings.

For Codex, applicable_buckets is the collector's nonempty list of limit IDs
applying to this model. Map keys bind snapshots in rateLimitsByLimitId.
rateLimits requires its own limitId or an explicit envelope legacy_bucket.
For Claude, the scoped statusline supplies rate_limits.five_hour/seven_day.
An absent window is optional. A present malformed or reset applicable window
invalidates the observation. A missing reset bounds the estimate by TTL alone.

The exclusive valid_until is the earliest applicable reset or observation
expiry. The result contains only the state, expiration and normalized windows.
Even 100% utilization is an estimate and supplies no denial or launch receipt.
"""

import re


TTL_SECONDS = 120
_BUCKET_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")


def _epoch(value):
    return type(value) is int and 0 <= value < 2**63


def _bucket_id(value):
    return isinstance(value, str) and _BUCKET_ID.fullmatch(value) is not None


def _windows(snapshot, bucket, provider, now):
    if not isinstance(snapshot, dict):
        raise ValueError
    if provider == "codex":
        names, used_key, reset_key = ("primary", "secondary"), "usedPercent", "resetsAt"
    else:
        names, used_key, reset_key = ("five_hour", "seven_day"), "used_percentage", "resets_at"

    windows = []
    for name in names:
        data = snapshot.get(name)
        if data is None:
            continue
        if not isinstance(data, dict):
            raise ValueError
        used = data.get(used_key)
        allowed_types = (int,) if provider == "codex" else (int, float)
        if type(used) not in allowed_types or not 0 <= used <= 100:
            raise ValueError
        reset = data.get(reset_key)
        if reset is not None and (not _epoch(reset) or reset <= now):
            raise ValueError
        window = {"bucket": bucket, "window": name, "used_percent": used, "resets_at": reset}
        if provider == "codex":
            duration = data.get("windowDurationMins")
            if duration is not None:
                if type(duration) is not int or not 0 < duration < 2**63:
                    raise ValueError
                window["window_duration_minutes"] = duration
        windows.append(window)
    if not windows:
        raise ValueError
    return windows


def _codex_windows(observation, payload, now):
    ids = observation.get("applicable_buckets")
    if not isinstance(ids, list) or not ids or not all(_bucket_id(item) for item in ids):
        raise ValueError
    if len(set(ids)) != len(ids):
        raise ValueError
    mapped = payload.get("rateLimitsByLimitId")
    if mapped is None:
        mapped = {}
    if not isinstance(mapped, dict):
        raise ValueError

    legacy = payload.get("rateLimits")
    legacy_id = observation.get("legacy_bucket")
    if legacy_id is not None and not _bucket_id(legacy_id):
        raise ValueError
    if legacy is not None:
        if not isinstance(legacy, dict):
            raise ValueError
        reported = legacy.get("limitId")
        if reported is not None:
            if not _bucket_id(reported) or (legacy_id is not None and reported != legacy_id):
                raise ValueError
            legacy_id = reported

    result = []
    for bucket in sorted(ids):
        mapped_windows = None
        if bucket in mapped:
            snapshot = mapped[bucket]
            if not isinstance(snapshot, dict) or snapshot.get("limitId") not in (None, bucket):
                raise ValueError
            mapped_windows = _windows(snapshot, bucket, "codex", now)
        if legacy is not None and legacy_id == bucket:
            legacy_windows = _windows(legacy, bucket, "codex", now)
            if mapped_windows is not None and mapped_windows != legacy_windows:
                raise ValueError
            mapped_windows = legacy_windows
        if mapped_windows is None:
            raise ValueError
        result.extend(mapped_windows)
    return result


def summarize(observation, *, provider, host, account, model, now):
    """Return an advisory estimate for the exact caller scope and time."""
    unknown = {"state": "unknown", "valid_until": None, "windows": []}
    if not isinstance(observation, dict) or provider not in ("codex", "claude") or not _epoch(now):
        return unknown
    scope = {"provider": provider, "host": host, "account": account, "model": model}
    for key, value in scope.items():
        if not isinstance(value, str) or not value.strip() or observation.get(key) != value:
            return unknown
    observed = observation.get("observed_at")
    if not _epoch(observed) or not observed <= now < observed + TTL_SECONDS:
        return unknown
    payload = observation.get("payload")
    if not isinstance(payload, dict):
        return unknown
    try:
        if provider == "codex":
            windows = _codex_windows(observation, payload, now)
        else:
            windows = _windows(payload.get("rate_limits"), "claude", "claude", now)
    except ValueError:
        return unknown

    highest = max(item["used_percent"] for item in windows)
    state = "normal"
    for threshold, label in ((70, "conserve"), (85, "protect"), (95, "critical_estimate")):
        if highest >= threshold:
            state = label
    valid_until = observed + TTL_SECONDS
    for item in windows:
        if item["resets_at"] is not None:
            valid_until = min(valid_until, item["resets_at"])
    return {"state": state, "valid_until": valid_until, "windows": windows}
