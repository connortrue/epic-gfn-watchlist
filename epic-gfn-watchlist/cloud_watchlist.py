#!/usr/bin/env python3
"""Epic + GOG freebies against every cloud service you can play on.

The old watchlist answered one question: does this freebie stream on GeForce
NOW? This one answers the real question: where can I actually play it? Each
week's Epic freebies, the off-rotation 100%-off Epic deals, and the GOG
giveaways are checked against GeForce NOW (per-store and per-tier), Amazon
Luna, Xbox Cloud Gaming, Boosteroid, Blacknut, and the cloud-PC rule. A
service with no usable catalog is marked UNKNOWN, never guessed.

Buckets, in order:

  CLAIM NOW          the claim unlocks play on a service you already have
                     (GeForce NOW free tier, or Boosteroid if you have it)
  WORTH CLAIMING     the claim unlocks play on a service you don't have yet
                     (GFN Premium tier, Boosteroid)
  ON A SUBSCRIPTION  already playable on Luna / Xbox Cloud / Blacknut;
                     the claim is optional, play it in the app
  ALREADY YOURS      in your owned list
  NOWHERE            not playable on any tracked service (a cloud PC still
                     runs any PC game you own, anti-cheat aside)

Local play, stated plainly: a Chromebook cannot run PC games locally, and a
PS4 is a different platform, so these freebies only help if they stream
somewhere or you have a PC.

No auto-claiming: Epic has no bulk claim endpoint and its ToS prohibits bot
automation of the store. This prints claim links; you claim them yourself.

Stdlib only, no API keys. Usage:

    python3 cloud_watchlist.py
    python3 cloud_watchlist.py --all       # include the NOWHERE rows
    python3 cloud_watchlist.py --json
    python3 cloud_watchlist.py --links     # claim URLs for the actionable rows
    python3 cloud_watchlist.py --have gfn-free,luna
    python3 cloud_watchlist.py --services gfn,luna,xbox
    python3 cloud_watchlist.py --owned owned.txt
    python3 cloud_watchlist.py --refresh
"""

import toolkit_core as core

import argparse
import datetime
import json
import sys

import clouds
import epic_deals
import gog_watchlist as gog
import watchlist as epic

DEFAULT_HAVE = ("gfn-free",)
ALL_SERVICES = ("gfn", "luna", "xbox", "boosteroid", "blacknut", "cloudpc")

BUCKET_TITLES = {
    "CLAIM NOW": "CLAIM NOW -- streams on a service you have",
    "WORTH CLAIMING": "WORTH CLAIMING -- streams on a service you don't have yet",
    "ON A SUBSCRIPTION": "ON A SUBSCRIPTION -- no claim needed, play it in the app",
    "ALREADY YOURS": "ALREADY YOURS",
    "NOWHERE": "NOWHERE -- not playable on any tracked service",
}


BUCKET_TITLES.update({
    "CHECK SUPPORT": "CHECK SUPPORT -- evidence is incomplete",
    "UPCOMING": "UPCOMING -- not claimable yet",
    "NOWHERE": "NO CONFIRMED OPTION -- selected catalogs only",
})

def dedupe_deals(deals, rotation_titles):
    """Drop deals that are already in the rotation feed (same game, two lists).

    Bread and Fred is both a weekly freebie and a 100%-off store discount;
    the rotation entry is the canonical one, so the deal copy is dropped.
    Pure function, tested offline.
    """
    seen = {epic.slugify(t) for t in rotation_titles}
    return [d for d in deals if epic.slugify(d["title"]) not in seen]


def collect(have=DEFAULT_HAVE, services=ALL_SERVICES, force=False,
            owned_path=None, include_demos=False, owned_gog_path=None):
    """Return rows, failures, service metadata, and owned-title count."""
    selected = set(services)
    unknown = selected - set(ALL_SERVICES)
    if unknown:
        raise ValueError(f"unknown services: {', '.join(sorted(unknown))}")
    have = set(have)
    owned_by_store, owned_count = core.load_ownership(
        owned_path, owned_gog_path
    )
    failures, service_meta = [], {}
    gfn_slugs, gfn_error = set(), None
    if "gfn" in selected:
        try:
            gfn_slugs = set(epic.load_catalog(force=force))
        except Exception as exc:
            gfn_error = f"{type(exc).__name__}: {exc}"
            failures.append("GFN catalog: " + gfn_error)
        service_meta["gfn"] = {
            "source": "gfndb.info", "count": len(gfn_slugs),
            "error": gfn_error, "complete": gfn_error is None,
        }

    service_data = clouds.load_all(
        services=[s for s in selected if s in clouds.LOADERS],
        force=force,
    )
    service_meta.update({
        name: meta for name, (_, meta) in service_data.items()
    })
    items = []
    try:
        current, upcoming = epic.parse_epic(
            epic.fetch_json(epic.EPIC_URL, timeout=30)
        )
        for item in current:
            items.append((
                item, "Epic", "now", "until " + item["until"],
                epic.product_url(item),
            ))
        for item in upcoming:
            items.append((
                item, "Epic", "later",
                f"{item['from']} -> {item['to']}", epic.product_url(item),
            ))
    except Exception as exc:
        failures.append(f"Epic feed: {type(exc).__name__}: {exc}")

    try:
        # A current deal must not be removed merely because an
        # upcoming rotation entry has the same title.
        current_titles = [
            item["title"] for item, store, phase, _, _ in items
            if store == "Epic" and phase == "now"
        ]
        deals = dedupe_deals(
            epic_deals.load_deals(force=force), current_titles
        )
        live_titles = {epic.slugify(deal["title"]) for deal in deals}
        items = [
            entry for entry in items
            if not (
                entry[1] == "Epic" and entry[2] == "later"
                and epic.slugify(entry[0]["title"]) in live_titles
            )
        ]
        for deal in deals:
            item = {
                "title": deal["title"], "until": deal["until"],
                "epic_slug": "", "deal": True,
            }
            items.append((
                item, "Epic", "now", "deal until " + deal["until"], deal["link"]
            ))
    except Exception as exc:
        failures.append(f"Epic deals: {type(exc).__name__}: {exc}")

    try:
        free = gog.load_free(force=force)
        if not include_demos:
            free = [i for i in free if not gog.NOISE_RE.search(i["title"])]
        for item in free:
            items.append((
                item, "GOG", "now" if item["giveaway"] else "evergreen",
                "limited-time giveaway" if item["giveaway"] else "free to keep",
                item["url"],
            ))
    except Exception as exc:
        failures.append(f"GOG feed: {type(exc).__name__}: {exc}")

    details, rows = {}, []
    for item, store, phase, window, link in items:
        if "gfn" not in selected:
            evaluated = {
                "verdict": "NOT CHECKED", "why": "GFN was not selected",
                "owned": bool(
                    set(epic.variants(item["title"]))
                    & (owned_by_store[store] or set())
                ),
                "stores": [], "tier": "-", "verified": "-",
            }
        elif gfn_error:
            evaluated = {
                "verdict": "UNKNOWN", "why": "GFN catalog unavailable",
                "owned": bool(
                    set(epic.variants(item["title"]))
                    & (owned_by_store[store] or set())
                ),
                "stores": [], "tier": "?", "verified": "?",
            }
        else:
            evaluated = core.evaluate_store(
                item, gfn_slugs, owned_by_store[store], store, details, force
            )
            if evaluated.get("error"):
                failures.append(
                    f"GFN detail ({item['title']}): {evaluated['error']}"
                )
        results = {}
        for name, (slugs, meta) in service_data.items():
            results[name] = clouds.check_membership(
                name, item["title"], slugs, meta, store
            )
        if "cloudpc" in selected:
            results["cloudpc"] = clouds.cloudpc_result(store)
        # owned_by_store values are None when no library was loaded, which
        # is not the same as owning nothing (see watchlist.load_owned).
        owned_elsewhere = any(
            bool(titles)
            and bool(set(epic.variants(item["title"])) & titles)
            for other, titles in owned_by_store.items() if other != store
        )
        bucket = clouds.bucket_for(
            evaluated["verdict"], evaluated.get("tier", "-"), results,
            evaluated.get("owned", False), have,
        )
        if phase == "later" and not evaluated.get("owned"):
            bucket = "UPCOMING"
        rows.append({
            "title": item["title"],
            "store": store + (" deal" if item.get("deal") else ""),
            "claiming_store": store,
            "phase": phase, "window": window, "link": link,
            "owned": evaluated.get("owned", False),
            "owned_elsewhere": owned_elsewhere,
            "gfn_verdict": evaluated["verdict"],
            "gfn_why": evaluated["why"],
            "stores": evaluated.get("stores") or [],
            "tier": evaluated.get("tier", "-"),
            "verified": evaluated.get("verified", "-"),
            "services": results, "bucket": bucket,
            "why": _bucket_why(bucket, evaluated, results),
        })
    return rows, failures, service_meta, owned_count


def _bucket_why(bucket, evaluated, services):
    if bucket == "UPCOMING":
        return "not claimable yet; support and availability may change"
    if bucket == "ALREADY YOURS":
        return evaluated["why"]
    if bucket in {"CLAIM NOW", "WORTH CLAIMING"}:
        if evaluated["verdict"] == "CLAIM":
            return evaluated["why"]
        return services.get("boosteroid", {}).get("note", "")
    if bucket == "ON A SUBSCRIPTION":
        names = [
            clouds.SERVICE_INFO[name]["name"]
            for name in ("luna", "xbox", "blacknut")
            if services.get(name, {}).get("status") == "listed"
        ]
        return (
            "listed on " + ", ".join(names)
            + "; a store claim is separate; check plan and region"
        )
    if bucket == "CHECK SUPPORT":
        notes = [
            result["note"] for result in services.values()
            if result.get("status") in {"unknown", "unverified", "conditional"}
            and result.get("note")
        ]
        if evaluated["verdict"] == "UNKNOWN":
            notes.insert(0, evaluated["why"])
        return "; ".join(notes) or "streaming support needs verification"
    return "no confirmed option among the selected catalog services"


def _matrix(row):
    parts = []
    if row["gfn_verdict"] != "NOT CHECKED":
        parts.append("GFN:" + row["gfn_verdict"])
    labels = {
        "luna": "Luna", "xbox": "Xbox", "boosteroid": "Boost",
        "blacknut": "Blacknut", "cloudpc": "CloudPC",
    }
    display = {
        "listed": "LISTED", "verified-playable": "YES",
        "not-listed": "-", "unknown": "?", "unverified": "CHECK",
        "n/a": "n/a", "conditional": "CONDITIONAL",
    }
    for name, result in row["services"].items():
        parts.append(
            labels.get(name, name) + ":"
            + display.get(result["status"], result["status"])
        )
    return " | ".join(parts) or "No services selected"


def print_digest(rows, have, service_meta, failures, owned_count, show_all=False):
    print("Free games vs selected cloud services -- "
          + core.utcnow().date().isoformat())
    print("You have: " + (", ".join(have) or "none specified"))
    for name, meta in service_meta.items():
        label = clouds.SERVICE_INFO[name]["name"]
        if meta.get("error"):
            print(f"  WARNING: {label}: UNKNOWN ({meta['error']})")
        else:
            fetched = meta.get("fetched") or "this run"
            print(f"  {label}: {meta['count']} entries; fetched {fetched}")
    if failures:
        print("PARTIAL RUN:")
        for failure in failures:
            print("  ! " + failure)
    print(f"Owned titles loaded: {owned_count}")
    for bucket in clouds.BUCKET_ORDER:
        if bucket == "NOWHERE" and not show_all:
            continue
        block = [row for row in rows if row["bucket"] == bucket]
        print("\n" + BUCKET_TITLES[bucket])
        print("-" * 100)
        if not block:
            print("  nothing today")
        for row in block:
            print(f"  [{row['store']:9s}] {row['title']} -- {row['window']}")
            print("         " + _matrix(row))
            print("         " + row["why"])
            if row.get("owned_elsewhere"):
                print("         owned on another store, not this claiming store")
            if bucket in {"CLAIM NOW", "WORTH CLAIMING", "CHECK SUPPORT"}:
                print("         " + row["link"])
    print(
        "\nLocal and cloud-PC compatibility depends on the device, OS, "
        "game, launcher and anti-cheat. Store ownership does not transfer "
        "between platforms. Claim manually using the store links."
    )


def make_parser():
    ap = argparse.ArgumentParser(
        description="Free games vs selected cloud services"
    )
    output = ap.add_mutually_exclusive_group()
    output.add_argument("--json", action="store_true", help="emit JSON")
    output.add_argument("--links", action="store_true", help="actionable claim URLs")
    ap.add_argument("--all", action="store_true", help="include unconfirmed absences")
    ap.add_argument("--have", default=",".join(DEFAULT_HAVE))
    ap.add_argument("--services", default=",".join(ALL_SERVICES))
    ap.add_argument("--owned", metavar="PATH", help="Epic owned-library export")
    ap.add_argument("--owned-gog", metavar="PATH", help="GOG owned-library export")
    ap.add_argument("--refresh", action="store_true", help="refresh selected catalogs")
    ap.add_argument("--include-demos", action="store_true")
    return ap


def run(args):
    have = core.split_selection(
        args.have,
        {"gfn-free", "gfn-premium", "luna", "xbox",
         "boosteroid", "blacknut", "cloudpc"},
        "memberships",
    )
    services = core.split_selection(args.services, ALL_SERVICES, "services")
    rows, failures, meta, owned_count = collect(
        have=have, services=services, force=args.refresh,
        owned_path=args.owned, owned_gog_path=args.owned_gog,
        include_demos=args.include_demos,
    )
    status = int(
        bool(failures) or any(value.get("error") for value in meta.values())
    )
    if args.json:
        print(json.dumps({
            "generated": core.utcnow().isoformat(),
            "have": have, "owned_titles": owned_count,
            "failures": failures, "service_meta": meta, "rows": rows,
        }, indent=2))
    elif args.links:
        for row in rows:
            if row["bucket"] in {"CLAIM NOW", "WORTH CLAIMING"}:
                print(f"[{row['store']}] {row['title']}\n  {row['link']}")
        for failure in failures:
            print(failure, file=sys.stderr)
        for name, value in meta.items():
            if value.get("error"):
                print(f"{name}: {value['error']}", file=sys.stderr)
    else:
        print_digest(
            rows, have, meta, failures, owned_count, show_all=args.all
        )
    return status


def main(argv=None):
    args = make_parser().parse_args(argv)
    try:
        return run(args)
    except (OSError, ValueError) as exc:
        print(f"cloud-watchlist: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
# Additional evidence/temporal buckets are declared above main execution.
