#!/usr/bin/env python3
"""One weekly run across Epic and GOG.

Runs both store feeds, checks everything against the single GeForce NOW catalog,
and prints one digest split by what you can act on right now versus what is
merely coming. This is the script to put in cron; the per-store scripts stay
useful for drilling into one source.

    python3 weekly.py
    python3 weekly.py --links     # just the claim URLs
    python3 weekly.py --json
    python3 weekly.py --all       # include the skips
    python3 weekly.py --wait      # sleep until the Thursday rotation first
    python3 weekly.py --if-due    # run only if a rotation is unhandled (for cron)

Stdlib only, no API keys.
"""

import toolkit_core as core

import argparse
import datetime
import json
import os
import sys
import time

import gog_watchlist as gog
import watchlist as epic


# Epic's feed lags the 11:00 ET switch by a few minutes. A run before the grace
# period has passed would log last week's games and then consider the week done.
GRACE = datetime.timedelta(minutes=15)

STAMP = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".last_weekly_run")


def settled_rotation(now=None):
    return core.settled_rotation(now)


def last_run(stamp=STAMP):
    return core.last_run(stamp)


def mark_ran(now=None, stamp=STAMP, rotation=None):
    return core.mark_ran(stamp, now=now, rotation=rotation)


def skip_reason(now=None, stamp=STAMP):
    return core.skip_reason(stamp, now=now)


def epic_rows(catalog, owned_slugs):
    payload = epic.fetch_json(epic.EPIC_URL, timeout=35)
    current, upcoming = epic.parse_epic(payload)

    rows = []
    for item in current:
        row = epic.evaluate(item, catalog, owned_slugs)
        row.update(store="Epic", phase="now", window=f"ends {item['until']}",
                   link=epic.product_url(item))
        rows.append(row)
    for item in upcoming:
        row = epic.evaluate(item, catalog, owned_slugs)
        row.update(store="Epic", phase="later",
                   window=f"{item['from']} -> {item['to']}",
                   link=epic.product_url(item))
        rows.append(row)
    return rows


def gog_rows(catalog, owned_slugs, refresh=False, include_demos=False):
    free = gog.load_free(force=refresh)
    if not include_demos:
        free = [i for i in free if not gog.NOISE_RE.search(i["title"])]

    details = gog.load_detail_cache()
    rows = []
    for item in free:
        row = gog.evaluate(item, catalog, owned_slugs, details)
        row.update(
            store="GOG",
            # A giveaway has a deadline; free-to-keep titles never expire, so
            # they belong in the relaxed pile rather than the urgent one.
            phase="now" if item["giveaway"] else "later",
            window="limited-time giveaway" if item["giveaway"] else "free to keep",
            link=item["url"],
        )
        rows.append(row)
    gog.save_detail_cache(details)
    return rows


def print_block(title, rows):
    print(f"\n{title}")
    print("-" * 100)
    if not rows:
        print("  nothing today")
        return
    for r in rows:
        print(f"  [{r['store']:4s}] {r['title'][:40]:40s} {r['verdict']:11s} {r['window']}")
        print(f"         {r['why']}")
        stores = ", ".join(r.get("stores") or []) or "-"
        print(f"         store: {stores} | tier: {r.get('tier', '-')} | "
              f"verified: {r.get('verified', '-')}")
        if r.get("link"):
            print(f"         {r['link']}")


def run(args):
    catalog = set(epic.load_catalog(force=args.refresh))
    owned_by_store, owned_count = core.load_ownership(
        args.owned, args.owned_gog
    )
    rows, failures = [], []
    for label, builder in (
        ("Epic", lambda: epic_rows(catalog, owned_by_store["Epic"])),
        ("GOG", lambda: gog_rows(catalog, owned_by_store["GOG"],
                                 args.refresh, args.include_demos)),
    ):
        try:
            rows.extend(builder())
        except Exception as exc:  # noqa: BLE001 - one dead store should not kill the digest
            failures.append(f"{label}: {type(exc).__name__}: {exc}")

    # Claims that expire beat claims that can wait; owned is its own bucket.
    urgent = [r for r in rows if r["verdict"] == "CLAIM" and r["phase"] == "now"]
    later = [r for r in rows if r["verdict"] == "CLAIM" and r["phase"] == "later"]
    owned = [r for r in rows if r["verdict"] == "OWNED"]
    # An unreadable page is not a verdict. Report it as unchecked rather than
    # filing it with the titles that are genuinely not playable.
    unknown = [r for r in rows if r["verdict"] == "UNKNOWN"]
    ignored = [r for r in rows
               if r["verdict"] not in ("CLAIM", "OWNED", "UNKNOWN")]

    if args.links:
        for r in urgent + later:
            print(f"[{r['store']}] {r['title']}\n  {r['link']}")
        if not urgent and not later:
            print("Nothing to claim today.")
        return 0

    if args.json:
        def clean(rs):
            keep = ("store", "title", "verdict", "why", "window", "stores",
                    "tier", "verified", "link", "owned", "giveaway")
            return [{k: r.get(k) for k in keep if k in r} for r in rs]
        print(json.dumps({
            "generated": datetime.date.today().isoformat(),
            "catalog_size": len(catalog),
            "owned_titles": owned_count,
            "failures": failures,
            "claim_now": clean(urgent),
            "later": clean(later),
            "owned": clean(owned),
            "could_not_check": clean(unknown),
            "ignored": clean(ignored),
        }, indent=2))
        return 0 if not failures and not unknown else 1

    print("=" * 100)
    print(f"WEEKLY DIGEST -- {datetime.date.today():%A %d %B %Y}")
    print(f"GFN catalog: {len(catalog):,} titles | "
          + (f"owned library: {owned_count} titles" if owned_count
             else "owned library: not loaded"))
    if failures:
        print("PARTIAL RUN:")
        for f in failures:
            print(f"  ! {f}")
    print("=" * 100)

    print_block(f"CLAIM NOW -- free and streams on the Chromebook ({len(urgent)})", urgent)
    print_block(f"WORTH GRABBING, NO DEADLINE ({len(later)})", later)
    print_block(f"ALREADY YOURS ({len(owned)})", owned)
    if unknown:
        print_block(f"COULD NOT CHECK ({len(unknown)})", unknown)

    if args.all:
        print_block(f"IGNORED -- not playable via the store giving it away ({len(ignored)})", ignored)
    elif ignored:
        print(f"\n{len(ignored)} more entries are not playable via the store giving them away "
              f"(use --all to see them)")

    print("\nReminder: a store's giveaway only helps where GFN lists that same store.")
    return 0 if not failures and not unknown else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description="Weekly Epic + GOG freebies vs GeForce NOW")
    ap.add_argument("--json", action="store_true", help="emit JSON")
    ap.add_argument("--all", action="store_true", help="also list titles not worth claiming")
    ap.add_argument("--links", action="store_true", help="print claim URLs only")
    ap.add_argument("--owned", metavar="PATH", help="library export to flag titles you own")
    ap.add_argument("--owned-gog", metavar="PATH",
                    help="GOG library export to flag titles you own on GOG")
    ap.add_argument("--refresh", action="store_true", help="ignore the cached GOG catalog")
    ap.add_argument("--include-demos", action="store_true", help="keep GOG demos and prologues")
    ap.add_argument("--wait", action="store_true",
                    help="sleep until the next Thursday 11:00 US Eastern rotation")
    ap.add_argument("--if-due", action="store_true",
                    help="do nothing unless a rotation has happened since the last run")
    args = ap.parse_args(argv)
    try:
        rotation = core.prepare_weekly(args, STAMP)
        if rotation is None:
            return 0
        status = run(args)
        # A PARTIAL RUN deliberately does not count: the next catch-up retries it.
        if status == 0:
            core.mark_ran(STAMP, rotation=rotation)
        return status
    except (OSError, ValueError) as exc:
        print(f"weekly: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
