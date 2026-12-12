#!/usr/bin/env python3
"""Build site/index.html from data/free-games.json and data/my-list.txt.

No network here: the fetch script writes the data file, this turns it into one
plain HTML page. Safe to re-run on every build, and safe to run when a source
is stale, because the staleness travels in the data file.

    python3 fetch_free_games.py     # network, writes the data file
    python3 build_site.py           # no network, writes the page

The report printed here is the proof the page is asked for: rows per service,
the Luna rows with a real end date, how many are unknown and why, and the line
at the top of the page.
"""

import argparse
import json
import os
import sys

from freetracker import promises as P
from freetracker import render

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_DATA = os.path.join(HERE, "data", "free-games.json")
DEFAULT_OUT = os.path.join(HERE, "site", "index.html")
DEFAULT_LIST = os.path.join(HERE, "data", "my-list.txt")


def read_list(path):
    try:
        with open(path, encoding="utf-8") as handle:
            lines = handle.readlines()
    except OSError:
        return []
    return [
        line.strip() for line in lines
        if line.strip() and not line.lstrip().startswith("#")
    ]


def load_data(path):
    with open(path, encoding="utf-8") as handle:
        payload = json.load(handle)
    if not isinstance(payload.get("rows"), list):
        raise ValueError("data file has no rows; run fetch_free_games.py first")
    return payload


def report(data, order, week_sentence, on_date):
    rows = data["rows"]
    print(f"Free game tracker build -- page for {on_date.isoformat()}")
    print("\nRows per service:")
    for meta in data["sources"]:
        if not meta.get("section", True):
            continue
        service_rows = [r for r in rows if r["service_key"] == meta["key"]]
        dated = sum(1 for r in service_rows if r["promise"]["kind"] == "day")
        month = sum(1 for r in service_rows if r["promise"]["kind"] == "month")
        unknown = sum(1 for r in service_rows if r["promise"]["kind"] == "unknown")
        state = "stale" if meta.get("stale") else "fresh"
        print(f"  {meta['name']:18s} {len(service_rows):3d} rows  "
              f"dated {dated:2d}  month {month:2d}  unknown {unknown:2d}  {state}")
    print(f"  {'total':18s} {len(rows):3d} rows")

    luna = [r for r in rows if r["service_key"] == "luna"]
    print("\nLuna rows with a real end date:")
    dated_luna = [r for r in luna if r["promise"]["kind"] == "day"]
    if not dated_luna:
        print("  none")
    for row in sorted(dated_luna, key=lambda r: P.order_key(r, on_date)):
        promise = row["promise"]
        origin = ("third-party: " + P.source_name(promise)
                  if P.is_third_party(promise) else "published")
        print(f"  {row['title']:42s} {promise['until']}  "
              f"{P.days_label(promise, on_date):14s} ({origin})")

    from_csv = [r for r in dated_luna
                if r["promise"].get("label") == P.HAND_LABEL]
    from_tracker = [r for r in dated_luna
                    if r["promise"].get("label") == P.TRACKER_LABEL]
    disputes = [r for r in luna if r["promise"].get("others")]
    print(f"  third-party dates: {len(from_csv)} from your CSV, "
          f"{len(from_tracker)} from the tracker, "
          f"{len(disputes)} with two disagreeing dates")
    for row in disputes:
        promise = row["promise"]
        both = [f"{P.source_name(promise)} {P.leaves_label(promise)}"]
        both += [f"{P.source_name(o)} {P.leaves_label(o)}"
                 for o in promise["others"]]
        print(f"    disagree: {row['title']}: " + " / ".join(both))
    unknown_luna = [r for r in luna if r["promise"]["kind"] == "unknown"]
    print(f"\n  {len(dated_luna)} of {len(luna)} Luna rows have an end date, "
          f"{len(unknown_luna)} are unknown.")
    if unknown_luna:
        reasons = {}
        for row in unknown_luna:
            reasons.setdefault(row["promise"].get("note", ""), 0)
            reasons[row["promise"].get("note", "")] += 1
        for reason, count in reasons.items():
            print(f"    {count} unknown: {reason}")

    print("\nWhat to play this week:")
    print(f"  {week_sentence}")
    print("\nPlay order:")
    if not order:
        print("  empty: no game on data/my-list.txt is on a tracked service")
    for index, row in enumerate(order, 1):
        flag = "  <-- under a week" if P.is_urgent(row["promise"], on_date) or (
            (P.days_left(row["promise"], on_date) or 0) < 0) else ""
        print(f"  {index}. {row['title']} ({row['service']}) leaves "
              f"{P.leaves_label(row['promise'])} -- "
              f"{P.days_label(row['promise'], on_date)}{flag}")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Build the free game tracker page")
    parser.add_argument("--data", default=DEFAULT_DATA)
    parser.add_argument("--out", default=DEFAULT_OUT)
    parser.add_argument("--list", default=DEFAULT_LIST)
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args(argv)

    try:
        data = load_data(args.data)
        on_date = P.today() if not data.get("date") else P.dt.date.fromisoformat(
            data["date"]
        )
        titles = read_list(args.list)
        order = P.play_order(data["rows"], titles, on_date)
        week_sentence = P.week_line(order, on_date)
        page = render.render_page(
            data, order, on_date, week_sentence, list_count=len(titles)
        )
    except (OSError, ValueError) as exc:
        print(f"build_site: {exc}", file=sys.stderr)
        return 2

    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as handle:
        handle.write(page)
        handle.write("\n")
    if not args.quiet:
        report(data, order, week_sentence, on_date)
        print(f"\nWrote {os.path.relpath(args.out, HERE)} "
              f"({len(page):,} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
