#!/usr/bin/env python3
"""
Epic freebies -> GeForce NOW watchlist.

Pulls Epic's current and upcoming free games, then checks each one against the
GeForce NOW catalog (gfndb.info, ~6,200 titles) and reports whether claiming it
on Epic will actually make it appear in your GFN library.

Optionally takes your own Epic library export and flags freebies you already
own, so the "claim this" list only contains things that are actually new to you.

Key rule: GFN support is per-title AND per-store. A game can be on GFN but
listed Steam-only -- an Epic claim then does nothing.

No API keys. Standard library only.

Usage:
    python3 watchlist.py                        # current + upcoming freebies
    python3 watchlist.py --owned epic.csv       # also flag titles you own
    python3 watchlist.py --json                 # machine-readable
    python3 watchlist.py --all                  # include SKIP rows
"""

import toolkit_core as core
from urllib.parse import urlencode

import argparse
import datetime
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from zoneinfo import ZoneInfo

EPIC_URL = (
    "https://store-site-backend-static.ak.epicgames.com/freeGamesPromotions"
    "?locale=en-US&country=US&allowCountries=US"
)
SITEMAP_URL = "https://gfndb.info/sitemap.xml"
GAME_URL = "https://gfndb.info/game/{slug}/"
UA = {"User-Agent": "Mozilla/5.0 (compatible; epic-gfn-watchlist/1.1)"}

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE_DIR = os.path.join(HERE, ".cache")
CACHE_TTL = 12 * 3600  # catalog changes slowly; refresh twice a day

# Auto-detected library exports, checked in order when --owned isn't given.
OWNED_CANDIDATES = ("owned.txt", "epic-games.csv", "legendary.csv", "library.csv")


# ---------------------------------------------------------------- http helpers

def fetch(url, timeout=30):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read()
    return raw.decode("utf-8", "replace")


def fetch_json(url, timeout=30):
    return json.loads(fetch(url, timeout=timeout))


# ---------------------------------------------------------------- title input

def read_titles(path=None, inline=None):
    return core.read_titles(path, inline)


# ---------------------------------------------------------------- epic parsing

def parse_dt(s):
    return core.parse_datetime(s)


def _windows(groups):
    out = []
    for g in groups or []:
        for o in (g or {}).get("promotionalOffers") or []:
            out.append((o.get("startDate"), o.get("endDate")))
    return out


def parse_epic(payload, now=None):
    now = core.aware(now)
    els = payload["data"]["Catalog"]["searchStore"]["elements"]
    current, upcoming, seen = [], [], set()

    for el in els:
        title = (el.get("title") or "").strip()
        if not title or title.lower() in seen:
            continue

        price = ((el.get("price") or {}).get("totalPrice") or {}).get("discountPrice")
        promos = el.get("promotions") or {}

        active = []
        for start, end in _windows(promos.get("promotionalOffers")):
            s, e = parse_dt(start), parse_dt(end)
            if s and e and s <= now < e:
                active.append((s, e))

        soon = _windows(promos.get("upcomingPromotionalOffers"))

        if active and price == 0:
            seen.add(title.lower())
            current.append({
                "title": title,
                "until": active[0][1].strftime("%Y-%m-%d"),
                "epic_slug": el.get("productSlug") or "",
            })
        elif soon:
            seen.add(title.lower())
            s, e = parse_dt(soon[0][0]), parse_dt(soon[0][1])
            upcoming.append({
                "title": title,
                "from": s.strftime("%Y-%m-%d") if s else "?",
                "to": e.strftime("%Y-%m-%d") if e else "?",
                "epic_slug": el.get("productSlug") or "",
            })

    return current, upcoming


# ---------------------------------------------------------------- gfn catalog

def load_catalog(force=False):
    from urllib.parse import urlsplit
    import xml.etree.ElementTree as ET

    cache = os.path.join(CACHE_DIR, "gfn-slugs.json")
    cached = None if force else core.read_cache(
        cache, CACHE_TTL,
        validate=lambda x: core.string_list(x) and bool(x),
    )
    if cached:
        return cached["data"]

    pending, visited, slugs = [SITEMAP_URL], set(), set()
    while pending:
        url = pending.pop()
        if url in visited:
            continue
        visited.add(url)
        if len(visited) > 100:
            raise ValueError("GFN sitemap traversal exceeded safety limit")
        root = ET.fromstring(fetch(url, timeout=60))
        locations = [
            node.text.strip()
            for node in root.iter()
            if node.tag.rsplit("}", 1)[-1] == "loc" and node.text
        ]
        if root.tag.rsplit("}", 1)[-1] == "sitemapindex":
            for location in locations:
                parsed = urlsplit(location)
                if parsed.scheme != "https" or parsed.hostname != "gfndb.info":
                    raise ValueError("unexpected external sitemap URL")
                pending.append(location)
            continue
        for location in locations:
            parsed = urlsplit(location)
            parts = parsed.path.strip("/").split("/")
            if (
                parsed.hostname == "gfndb.info"
                and len(parts) == 2 and parts[0] == "game"
                and re.fullmatch(r"[a-z0-9-]+", parts[1])
            ):
                slugs.add(parts[1])

    if not slugs:
        raise ValueError("GFN sitemap returned no game entries")
    result = sorted(slugs)
    core.write_cache(cache, result)
    return result


def slugify(title, drop_apostrophe=True):
    t = title.lower().replace("\u2019", "'").replace("&", "and")
    t = re.sub(r"[\u00ae\u2122\u00a9]", "", t)
    # Catalogs usually drop apostrophes entirely ("Sorry We're Closed" ->
    # sorry-were-closed) rather than turning them into a dash.
    if drop_apostrophe:
        t = t.replace("'", "")
    t = re.sub(r"[^a-z0-9]+", "-", t).strip("-")
    return t


def variants(title):
    """Conservative alternate slugs. No substring matching -- that produced
    false positives (SOLAS 128 -> '2', Dungeon Drafters -> 'raft')."""
    out = []
    for drop_apostrophe in (True, False):
        base = slugify(title, drop_apostrophe)
        cands = [base]
        if base.startswith("the-"):
            cands.append(base[4:])
        else:
            cands.append("the-" + base)
        # edition suffixes Epic appends but catalogs sometimes drop
        for suffix in ("-definitive-edition", "-standard-edition", "-deluxe-edition"):
            if base.endswith(suffix):
                cands.append(base[: -len(suffix)])
        for c in cands:
            if c and c not in out:
                out.append(c)
    return out


def match(title, slug_set):
    for v in variants(title):
        if v in slug_set:
            return v
    return None


def product_url(item):
    slug = (item.get("epic_slug") or "").strip()
    # Epic writes productSlug "[]" for an unrevealed giveaway, and a bare
    # hash for some titles. Neither is a page path, so fall back to search.
    if (re.fullmatch(r"[a-z0-9][a-z0-9-]*", slug)
            and not re.fullmatch(r"[0-9a-f]{32}", slug)):
        return f"https://store.epicgames.com/en-US/p/{slug}"
    return "https://store.epicgames.com/en-US/browse?" + urlencode({
        "q": item["title"]
    })


def print_links(current, upcoming):
    """Skip the middleman: the claim URLs, straight from Epic's own feed."""
    print(f"Epic free games -- {datetime.date.today().isoformat()}")
    print("Hub: https://store.epicgames.com/en-US/free-games\n")

    if current:
        print("FREE NOW")
        for item in current:
            print(f"  {item['title']}  (until {item['until']})")
            print(f"    {product_url(item)}")
    else:
        print("Nothing free right now.")

    if upcoming:
        print("\nUPCOMING")
        for item in upcoming:
            print(f"  {item['title']}  {item['from']} -> {item['to']}")
            print(f"    {product_url(item)}")

    print("\nPC SKUs only: Epic's mobile (Android/iOS) items are separate claims and are not in this feed.")


def next_rotation(now=None):
    return core.next_rotation(now)


def clean_html(text):
    return core.html_text(text)


STORE_PATTERN = re.compile(
    r"\b(Steam|Epic|Ubisoft Connect|Xbox|EA App|GOG|Battle\.net|NVIDIA Bundle)\b"
)

# Epic hides unannounced giveaways behind placeholder titles such as
# "Mystery Game 1 - Holiday Sale 2026". There is no title to look up, so
# calling one "not in the catalog" would assert something unknowable.
UNNAMED_RE = re.compile(r"^\s*mystery game\b", re.IGNORECASE)


def parse_game_detail(body):
    """Conservative parsing of structural text, not arbitrary word hits."""
    lines = [
        re.sub(r"\s+", " ", line).strip()
        for line in body.splitlines() if line.strip()
    ]
    statuses = {"Available", "Unavailable", "Coming Soon", "Delisted"}
    membership = next(
        (i for i, line in enumerate(lines)
         if line == "Membership" or line.startswith("Membership ")),
        len(lines),
    )
    # The current page puts the status in a sentence ("Available on GeForce
    # NOW"); the older page had the bare word on its own line.
    state_re = re.compile(
        r"^(Available|Unavailable|Coming Soon|Delisted)"
        r"(?: on GeForce NOW)?$"
    )
    found = {
        match.group(1)
        for line in lines[:membership]
        for match in (state_re.match(line),) if match
    }
    status = found.pop() if len(found) == 1 else "?"

    text = "\n".join(lines)
    tier_match = re.search(
        r"(?:^|\n)Membership(?:[ \t]+|\n)(Free tier|Premium required)(?:$|\n)",
        text,
    )
    verified_match = re.search(
        r"(?:^|\n)Last verified(?:[ \t]+|\n)"
        r"([0-9]{1,2} [A-Z][a-z]{2} [0-9]{4})(?:$|\n)",
        text,
    )
    names = {
        "Steam": "Steam", "Epic": "Epic", "Epic Games": "Epic",
        "Ubisoft": "Ubisoft", "Ubisoft Connect": "Ubisoft Connect",
        "Xbox": "Xbox", "EA App": "EA App", "GOG": "GOG",
        "Battle.net": "Battle.net", "NVIDIA Bundle": "NVIDIA Bundle",
    }
    stores = set()
    # Require the "Open store" action. The current page writes one or more
    # rows on a single line, each ending "Open store ↗"; the older page had
    # one row per line ending "Open store". Split on the action so both work.
    for i, line in enumerate(lines):
        if "Open store" not in line:
            continue
        for row in line.split("Open store"):
            label = row.replace("↗", "").strip().split("·")[0].strip()
            if label in names:
                stores.add(names[label])
        if line == "Open store":
            for candidate in lines[max(membership + 1, i - 5):i]:
                if candidate in names:
                    stores.add(names[candidate])
    return {
        "status": status,
        "tier": tier_match.group(1) if tier_match else "?",
        "verified": verified_match.group(1) if verified_match else "?",
        "stores": sorted(stores),
    }


def game_detail(slug, force=False):
    if not re.fullmatch(r"[a-z0-9-]+", slug):
        raise ValueError("invalid GFN slug")
    path = os.path.join(CACHE_DIR, "gfn-detail-" + slug + ".json")
    cached = None if force else core.read_cache(
        path, CACHE_TTL, validate=core.detail_is_valid,
    )
    if cached:
        return cached["data"]
    detail = parse_game_detail(
        clean_html(fetch(GAME_URL.format(slug=slug), timeout=25))
    )
    if not core.detail_is_valid(detail):
        raise ValueError("GFN page layout is unrecognized")
    core.write_cache(path, detail)
    return detail


# ---------------------------------------------------------------- owned library

def find_owned_file(explicit=None):
    if explicit:
        if not os.path.isfile(explicit):
            raise FileNotFoundError(f"owned-library file not found: {explicit}")
        return explicit
    for name in OWNED_CANDIDATES:
        candidate = os.path.join(HERE, name)
        if os.path.isfile(candidate):
            return candidate
    return None


def load_owned(path):
    """Return the set of slugs covered by the user's own games.

    None means no list was loaded, which is not the same as an empty set:
    "new to you" is only a fact once a library has actually been read.
    """
    if not path:
        return None, 0
    titles = read_titles(path)
    owned = set()
    for t in titles:
        owned.update(variants(t))
    return owned, len(titles)


# ---------------------------------------------------------------- verdicts

def evaluate(item, slug_set, owned_slugs, details=None, force=False):
    return core.evaluate_store(
        item, slug_set, owned_slugs, "Epic", details, force
    )


# ---------------------------------------------------------------- output

def print_rows(label, rows):
    if not rows:
        print(f"\n{label}: none")
        return
    print(f"\n{label}")
    print("-" * 100)
    for r in rows:
        window = r.get("until") or f"{r.get('from','?')} -> {r.get('to','?')}"
        stores = ", ".join(r["stores"]) if r["stores"] else "-"
        print(f"{r['title'][:38]:38s} {window:23s} {r['verdict']:11s} {r['why']}")
        print(f"    store: {stores} | tier: {r['tier']} | verified: {r['verified']}")


def main():
    ap = argparse.ArgumentParser(description="Epic freebies vs GeForce NOW")
    ap.add_argument("--json", action="store_true", help="emit JSON instead of a table")
    ap.add_argument("--all", action="store_true", help="include SKIP rows in detail")
    ap.add_argument("--owned", metavar="PATH",
                    help="your Epic library export (.txt or .csv) to flag titles you own")
    ap.add_argument("--links", action="store_true",
                    help="print direct claim URLs instead of the GFN table (no GFN lookup)")
    ap.add_argument("--wait", action="store_true",
                    help="sleep until the next Thursday 11:00 US Eastern rotation, then run")
    args = ap.parse_args()

    if args.wait:
        core.wait_for_rotation()

    try:
        payload = fetch_json(EPIC_URL, timeout=35)
    except (urllib.error.URLError, json.JSONDecodeError) as exc:
        print(f"Epic API unreachable: {exc}", file=sys.stderr)
        return 2

    current, upcoming = parse_epic(payload)

    if args.links:
        print_links(current, upcoming)
        return 0

    try:
        slugs = load_catalog()
    except urllib.error.URLError as exc:
        print(f"GFN catalog unreachable: {exc}", file=sys.stderr)
        return 2

    owned_path = find_owned_file(args.owned)
    if args.owned and not owned_path:
        print(f"owned-library file not found: {args.owned}", file=sys.stderr)
    owned_slugs, owned_count = load_owned(owned_path)

    slug_set = set(slugs)
    rows_current = [evaluate(i, slug_set, owned_slugs) for i in current]
    rows_upcoming = [evaluate(i, slug_set, owned_slugs) for i in upcoming]
    rows_all = rows_current + rows_upcoming

    if args.json:
        print(json.dumps({
            "generated": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "catalog_size": len(slug_set),
            "owned_file": owned_path,
            "owned_titles": owned_count,
            "current": rows_current,
            "upcoming": rows_upcoming,
        }, indent=2))
        return int(any(r.get("error") for r in rows_all))

    print(f"Epic freebie watchlist -- {datetime.date.today().isoformat()}")
    print(f"GFN catalog: {len(slug_set):,} titles")
    if owned_path:
        print(f"Owned library: {owned_count:,} titles from {os.path.basename(owned_path)}")
    else:
        print("Owned library: not loaded (pass --owned PATH, or drop epic-games.csv here)")

    claims = [r for r in rows_all if r["verdict"] == "CLAIM"]
    if claims:
        names = ', '.join(r['title'] for r in claims)
        if owned_slugs is not None:
            print(f"\n*** NEW TO YOU + PLAYABLE: {names}")
        else:
            print(f"\n*** PLAYABLE ON GFN: {names}"
                  " (pass --owned to confirm which are new)")

    visible = lambda rs: rs if args.all else [r for r in rs if r["verdict"] != "SKIP"]
    print_rows("FREE RIGHT NOW", visible(rows_current))
    print_rows("COMING UP", visible(rows_upcoming))

    owned_rows = [r for r in rows_all if r["verdict"] == "OWNED"]
    if owned_rows:
        print(f"\nAlready yours, so nothing to claim: "
              f"{', '.join(r['title'] for r in owned_rows)}")

    if not args.all:
        skipped = sum(1 for r in rows_all if r["verdict"] == "SKIP")
        if skipped:
            print(f"\n({skipped} skipped -- pass --all to see why)")

    print("\nReminder: an Epic claim only helps where GFN lists Epic. "
          "Freebies rotate Thursdays, late morning US Eastern.")
    return int(any(r.get("error") for r in rows_all))


if __name__ == "__main__":
    sys.exit(main())
