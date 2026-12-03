"""Read one scoped provider observation and print the preferred worker route."""
import argparse
import json
import math
import sys
import time
from pathlib import Path

OPUS = "claude-opus-5-5"
FALLBACK_ROLES = {"design", "independent_review"}
DENIALS = {"usage_limit_reached", "spend_limit_reached", "model_unavailable"}


def route(role, run, host, account, observation, now):
    if role not in FALLBACK_ROLES:
        return "primary"
    if not isinstance(observation, dict) or not account:
        return "primary"
    scope = {"run": run, "host": host, "account": account, "model": OPUS}
    if not all(scope.values()) or any(observation.get(k) != v for k, v in scope.items()):
        return "primary"
    denial = observation.get("denial")
    source = observation.get("source")
    if not isinstance(denial, str) or denial not in DENIALS:
        return "primary"
    if not isinstance(source, str) or not source.strip():
        return "primary"

    # A provider reset bounds reuse. A denial without a reset must be recent.
    def timestamp(value):
        return type(value) is int or (type(value) is float and math.isfinite(value))

    observed = observation.get("observed_at")
    if not timestamp(observed) or observed > now:
        return "primary"
    reset = observation.get("resets_at")
    if reset is None:
        valid = now - observed < 300
    else:
        valid = timestamp(reset) and now < reset
    return "fallback" if valid else "primary"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--role", required=True, choices=sorted(FALLBACK_ROLES | {"first_review"}))
    for field in ("run", "host", "account"):
        parser.add_argument("--" + field, required=True)
    parser.add_argument("--evidence", type=Path)
    args = parser.parse_args()
    observation = None
    if args.role in FALLBACK_ROLES and args.evidence:
        try:
            observation = json.loads(args.evidence.read_text(encoding="utf-8"))
        except (OSError, ValueError) as error:
            print(f"Quota evidence unavailable ({type(error).__name__}).", file=sys.stderr)
    print(route(args.role, args.run, args.host, args.account, observation, time.time()))


if __name__ == "__main__":
    main()
