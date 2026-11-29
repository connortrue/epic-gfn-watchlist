#!/usr/bin/env python3
"""GOG freebies vs GeForce NOW.

Companion to watchlist.py, which covers Epic. Same rules apply: strict slug
matching, the store column decides playability, and nothing is called playable
unless GFN actually lists GOG for that title.

GOG gives away two different things and they are not the same:

  giveaway      a paid game, free for a limited window (base price above zero,
                final price zero). These are announced on the store front page
                and typically run 48-72 hours.
  free-to-keep  a game whose base price is zero - permanently free, no window.

Both are worth claiming, but only the first disappears if you wait.

Stdlib only, no API keys. Usage:

    python3 gog_watchlist.py
    python3 gog_watchlist.py --all          # include titles not useful on GFN
    python3 gog_watchlist.py --links        # store URLs only
    python3 gog_watchlist.py --json
    python3 gog_watchlist.py --refresh      # ignore the 12h cache
"""

import toolkit_core as core
from decimal import Decimal, InvalidOperation

import argparse
import datetime
import json
import os
import re
import sys
import time

from watchlist import (
    CACHE_DIR,
    CACHE_TTL,
    fetch_json,
    find_owned_file,
    game_detail,
    load_catalog,
    load_owned,
    match,
    variants,
)

CATALOG_URL = (
    "https://catalog.gog.com/v1/catalog?limit=48&page={page}"
    "&countryCode=US&locale=en-US&currencyCode=USD"
    "&productType=in:game&price=between:0,0"
)
PAGE_LIMIT = 12

# The free catalog is dominated by demos and prologues -- 307 of 434 on the day
# this was written -- which are not giveaways and are useless on a watchlist.
NOISE_RE = re.compile(
    r"(?i)\b(demo|prologue|tech demo|playtest|beta|soundtrack|ost|"
    r"artbook|art book|wallpaper|season pass|trial|benchmark)\b"
)


DETAIL_CACHE_VERSION = 2  # bump when parsing changes, so stale parses are dropped


def classify_products(raw):
    items = []
    for product in raw:
        if not isinstance(product, dict):
            continue
        price = product.get("price") or {}
        try:
            base = Decimal(str(price["baseMoney"]["amount"]))
            final = Decimal(str(price["finalMoney"]["amount"]))
        except (KeyError, TypeError, InvalidOperation, ValueError):
            continue
        if (
            not base.is_finite() or not final.is_finite()
            or base < 0 or final != 0
        ):
            continue
        title = (product.get("title") or "").strip()
        if title:
            items.append({
                "title": title,
                "slug": product.get("slug") or "",
                "url": product.get("storeLink") or "",
                "giveaway": base > 0,
                "base_price": float(base),
            })
    return items


def load_free(force=False):
    cache = os.path.join(CACHE_DIR, "gog-free.json")
    cached = None if force else core.read_cache(
        cache, CACHE_TTL,
        validate=lambda x: isinstance(x, list) and all(
            isinstance(i, dict) and isinstance(i.get("title"), str)
            and isinstance(i.get("giveaway"), bool) for i in x
        ),
    )
    if cached:
        return cached["data"]
    raw, seen_pages = [], set()
    for page in range(1, PAGE_LIMIT + 1):
        data = fetch_json(CATALOG_URL.format(page=page), timeout=35)
        batch = data.get("products")
        if not isinstance(batch, list):
            raise ValueError("GOG response has no product list")
        fingerprint = json.dumps(batch, sort_keys=True)
        if batch and fingerprint in seen_pages:
            raise ValueError("GOG pagination repeated a page")
        seen_pages.add(fingerprint)
        raw.extend(batch)
        if len(batch) < 48:
            break
        if page == PAGE_LIMIT:
            raise ValueError("GOG pagination limit reached; refusing partial cache")
        time.sleep(0.3)
    items = classify_products(raw)
    core.write_cache(cache, items)
    return items


def load_detail_cache(force=False):
    # Per-game caches in watchlist.game_detail carry their own TTL.
    # This mapping is deliberately run-local; it cannot renew old entries.
    return {}


def save_detail_cache(details):
    # game_detail persists successful entries individually.
    return None


def evaluate(item, slug_set, owned_slugs, details, force=False):
    return core.evaluate_store(
        item, slug_set, owned_slugs, "GOG", details, force
    )


def print_rows(rows):
    for r in rows:
        label = "GIVEAWAY" if r.get("giveaway") else "free"
        print(f"{r['title'][:40]:40s} {r['verdict']:11s} {r['why']}  [{label}]")
        stores = ", ".join(r["stores"]) if r["stores"] else "-"
        print(f"    store: {stores} | tier: {r['tier']} | verified: {r['verified']}")


def main():
    ap = argparse.ArgumentParser(description="GOG freebies vs GeForce NOW")
    ap.add_argument("--json", action="store_true", help="emit JSON instead of a table")
    ap.add_argument("--all", action="store_true", help="also show rows that are not useful on GFN")
    ap.add_argument("--links", action="store_true", help="print GOG store URLs only")
    ap.add_argument("--include-demos", action="store_true",
                    help="keep demos, prologues and soundtracks (filtered by default)")
    ap.add_argument("--owned", metavar="PATH", help="library export to flag titles you own")
    ap.add_argument("--refresh", action="store_true", help="ignore the cached free catalog")
    args = ap.parse_args()

    try:
        free = load_free(force=args.refresh)
    except Exception as exc:  # noqa: BLE001 - report, do not traceback at the user
        print(f"GOG catalog unreachable: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2

    if not args.include_demos:
        free = [i for i in free if not NOISE_RE.search(i["title"])]

    giveaways = [i for i in free if i["giveaway"]]
    keepers = [i for i in free if not i["giveaway"]]

    if args.links:
        print(f"GOG free -- {datetime.date.today().isoformat()}")
        if giveaways:
            print("\nLIMITED-TIME GIVEAWAYS")
            for i in giveaways:
                print(f"  {i['title']}\n    {i['url']}")
        else:
            print("\nNo limited-time giveaway running right now.")
        print(f"\n{len(keepers)} permanently free titles -- see --all for the full list.")
        return 0

    slug_set = set(load_catalog(force=args.refresh))
    owned_path = args.owned
    if owned_path and not os.path.isfile(owned_path):
        raise FileNotFoundError(owned_path)
    if args.owned and not owned_path:
        print(f"owned-library file not found: {args.owned}", file=sys.stderr)
    owned_slugs, owned_count = load_owned(owned_path)

    details = load_detail_cache()
    rows = [evaluate(i, slug_set, owned_slugs, details, force=args.refresh)
            for i in giveaways + keepers]
    save_detail_cache(details)

    worth = [r for r in rows if r["verdict"] in ("CLAIM", "OWNED")]

    if args.json:
        print(json.dumps({
            "generated": datetime.date.today().isoformat(),
            "catalog_size": len(slug_set),
            "owned_file": owned_path,
            "owned_titles": owned_count,
            "giveaways": len(giveaways),
            "free_to_keep": len(keepers),
            "rows": rows,
        }, indent=2))
        return int(any(r.get("error") for r in rows))

    print(f"GOG free -- {datetime.date.today().isoformat()}")
    print(f"GFN catalog: {len(slug_set):,} titles")
    print(f"Owned library: {owned_count} titles from {os.path.basename(owned_path)}"
          if owned_path else "Owned library: not loaded")
    print(f"Limited-time giveaways: "
          f"{', '.join(i['title'] for i in giveaways) if giveaways else 'none right now'}")
    print(f"Permanently free titles: {len(keepers)}")

    if worth:
        print("\nWORTH CLAIMING -- STREAMS ON THE CHROMEBOOK")
        print("-" * 100)
        print_rows(worth)
    else:
        print("\nNothing in the free list is currently playable on GFN via GOG.")

    hidden = len(rows) - len(worth)
    if hidden and not args.all:
        print(f"\n{hidden} more free titles are not useful on GFN (use --all to see them)")
    elif args.all:
        rest = [r for r in rows if r["verdict"] not in ("CLAIM", "OWNED")]
        if rest:
            print("\nEVERYTHING ELSE")
            print("-" * 100)
            print_rows(rest)

    return int(any(r.get("error") for r in rows))


if __name__ == "__main__":
    sys.exit(main())
