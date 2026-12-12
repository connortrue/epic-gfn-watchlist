#!/usr/bin/env python3
"""Fetch every free-game source and write data/free-games.json.

This is the half that touches the network, so a schedule can run it alone.
Build the page from the file with build_site.py; that step never fetches.

    python3 fetch_free_games.py
    python3 fetch_free_games.py --services luna,psplus,epic
    python3 fetch_free_games.py --out /tmp/tracker.json

A source that fails keeps the rows from the last good read, and those rows are
marked stale with the date of that read. A source that needs a key can declare
one in freetracker/sources.py: when the environment variable is missing, the
same stale rule applies and nothing is guessed.

No key is needed by any source today.
"""

import argparse
import json
import os
import sys

import toolkit_core as core
from freetracker import promises as P
from freetracker import sources

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_OUT = os.path.join(HERE, "data", "free-games.json")


def load_previous(path):
    try:
        with open(path, encoding="utf-8") as handle:
            payload = json.load(handle)
    except (OSError, ValueError):
        return {}
    if not isinstance(payload, dict) or not isinstance(payload.get("rows"), list):
        return {}
    return payload


def merge_stale(results, previous):
    """Keep the last good rows for a source that failed this run."""
    old_rows = previous.get("rows") or []
    old_meta = {meta["key"]: meta for meta in previous.get("sources") or []}
    for key, result in results.items():
        meta = result["meta"]
        if meta["ok"]:
            continue
        stale_rows = [
            row for row in old_rows
            if row.get("service_key") == key
        ]
        if stale_rows:
            result["rows"] = stale_rows
            meta["count"] = len(stale_rows)
            meta["last_good"] = (old_meta.get(key) or {}).get("last_good")
            meta["stale"] = True
            meta["note"] = (meta.get("note") or "") + (
                " Showing the last good read." if not meta.get("note")
                else " Showing the last good read."
            )
    return results


def check_tokens(results, services):
    """Skip a source whose token is missing instead of reading a half list."""
    for key, result in results.items():
        info = sources.SERVICE_BY_KEY[key]
        token_env = info.get("token_env")
        if token_env and not os.environ.get(token_env):
            result["rows"] = []
            result["meta"].update(
                ok=False, stale=True,
                error=f"{token_env} is not set, so this source was skipped",
            )
    return results


def summarise(results, on_date):
    print(f"Free game tracker fetch -- {on_date.isoformat()}")
    total = 0
    for key, result in results.items():
        meta = result["meta"]
        counts = meta.get("promise_counts") or {}
        state = "ok" if meta["ok"] else "FAILED"
        if meta.get("stale"):
            state += f", stale (last good {meta.get('last_good') or 'unknown'})"
        print(f"  {meta['name']:18s} {meta['count']:3d} rows  "
              f"dated {counts.get('day', 0):2d}  month {counts.get('month', 0):2d}  "
              f"unknown {counts.get('unknown', 0):2d}  {state}")
        if meta.get("error"):
            print(f"      ! {meta['error']}")
        total += meta["count"]
    print(f"  total {total} rows")
    return total


def main(argv=None):
    parser = argparse.ArgumentParser(description="Fetch free game sources")
    parser.add_argument("--out", default=DEFAULT_OUT)
    parser.add_argument("--services", default=None,
                        help="comma separated: " + ",".join(sources.FETCHERS))
    parser.add_argument("--refresh", action="store_true",
                        help="kept for habit; this script always re-reads")
    parser.add_argument("--date", default=None,
                        help="build date to use, ISO, for a reproducible run")
    args = parser.parse_args(argv)

    on_date = (core.dt.date.fromisoformat(args.date) if args.date
               else P.today())
    wanted = None
    if args.services:
        wanted = [part.strip() for part in args.services.split(",") if part.strip()]
        unknown = set(wanted) - set(sources.FETCHERS)
        if unknown:
            print(f"fetch_free_games: unknown services {sorted(unknown)}",
                  file=sys.stderr)
            return 2

    previous = load_previous(args.out)
    results = sources.fetch_all(on_date, services=wanted, force=args.refresh)
    results = check_tokens(results, wanted)
    results = merge_stale(results, previous)

    payload = {
        "built": core.utcnow().replace(microsecond=0).isoformat(),
        "date": on_date.isoformat(),
        "sources": [result["meta"] for result in results.values()],
        "rows": [row for result in results.values() for row in result["rows"]],
    }
    core.atomic_json(args.out, payload)
    total = summarise(results, on_date)
    print(f"  wrote {os.path.relpath(args.out, HERE)}")
    failed = [key for key, result in results.items() if not result["meta"]["ok"]]
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
