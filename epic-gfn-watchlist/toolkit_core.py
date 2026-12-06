"""Shared scheduling, cache, input, and evaluation infrastructure."""

import csv
import datetime as dt
import html
import io
import json
import math
import os
import re
import sys
import tempfile
import time
from html.parser import HTMLParser
from zoneinfo import ZoneInfo

UTC = dt.timezone.utc
GRACE = dt.timedelta(minutes=15)
CACHE_VERSION = 3


def utcnow():
    return dt.datetime.now(UTC)


def aware(value=None):
    value = utcnow() if value is None else value
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("an aware datetime is required")
    return value.astimezone(UTC)


def parse_datetime(value):
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        return aware(dt.datetime.fromisoformat(value.replace("Z", "+00:00")))
    except (ValueError, TypeError, OverflowError):
        return None


def rotation_at_or_before(now=None):
    local = aware(now).astimezone(ZoneInfo("America/New_York"))
    candidate = local.replace(hour=11, minute=0, second=0, microsecond=0)
    candidate -= dt.timedelta(days=(candidate.weekday() - 3) % 7)
    if candidate > local:
        candidate -= dt.timedelta(days=7)
    return candidate.astimezone(UTC)


def next_rotation(now=None):
    now = aware(now)
    previous = rotation_at_or_before(now)
    local = previous.astimezone(ZoneInfo("America/New_York"))
    return (local + dt.timedelta(days=7)).astimezone(UTC)


def settled_rotation(now=None):
    return rotation_at_or_before(aware(now) - GRACE)


def in_rotation_grace(now=None):
    now = aware(now)
    return now < rotation_at_or_before(now) + GRACE


def wait_for_rotation(now_fn=None, sleep_fn=None):
    now_fn = now_fn or utcnow
    sleep_fn = sleep_fn or time.sleep
    now = aware(now_fn())
    recent = rotation_at_or_before(now)
    rotation = recent if now < recent + GRACE else next_rotation(now)
    target = rotation + GRACE

    print(
        f"Waiting until {target:%Y-%m-%d %H:%M} UTC "
        f"for the rotation grace period...",
        file=sys.stderr,
    )
    # Recheck wall-clock time after sleeping, including early wakeups.
    while True:
        delay = (target - aware(now_fn())).total_seconds()
        if delay <= 0:
            return rotation
        sleep_fn(min(delay, 3600))


def atomic_json(path, payload):
    path = os.path.abspath(os.fspath(path))
    directory = os.path.dirname(path)
    os.makedirs(directory, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=".tmp-", dir=directory)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, allow_nan=False)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        try:
            os.unlink(temporary)
        except FileNotFoundError:
            pass


def read_cache(path, ttl, *, version=CACHE_VERSION, validate=None):
    try:
        with open(path, encoding="utf-8") as handle:
            payload = json.load(handle)
        if not isinstance(payload, dict):
            return None
        if payload.get("version") != version or payload.get("complete") is not True:
            return None
        fetched = float(payload["fetched_at"])
        age = time.time() - fetched
        if not math.isfinite(fetched) or age < 0 or age >= ttl:
            return None
        data = payload["data"]
        if validate is not None and not validate(data):
            return None
        return payload
    except (OSError, ValueError, TypeError, KeyError):
        return None


def write_cache(path, data, *, version=CACHE_VERSION):
    atomic_json(path, {
        "version": version,
        "fetched_at": time.time(),
        "complete": True,
        "data": data,
    })


def string_list(value):
    return (
        isinstance(value, list)
        and all(isinstance(item, str) and item for item in value)
    )


def detail_is_valid(value):
    return (
        isinstance(value, dict)
        and value.get("status") in {
            "Available", "Unavailable", "Coming Soon", "Delisted"
        }
        and isinstance(value.get("stores"), list)
        and all(isinstance(s, str) for s in value["stores"])
        and isinstance(value.get("tier"), str)
        and isinstance(value.get("verified"), str)
    )


def last_run(stamp):
    try:
        with open(stamp, encoding="utf-8") as handle:
            payload = json.load(handle)
        # Read legacy integer stamps, but all new stamps identify a rotation.
        timestamp = payload["rotation"] if isinstance(payload, dict) else payload
        if isinstance(timestamp, bool):
            return None
        return dt.datetime.fromtimestamp(int(timestamp), UTC)
    except (OSError, ValueError, TypeError, KeyError, OverflowError):
        return None


def mark_ran(stamp, now=None, rotation=None):
    rotation = (
        settled_rotation(now) if rotation is None else aware(rotation)
    )
    atomic_json(stamp, {
        "version": 2,
        "rotation": int(rotation.timestamp()),
        "completed_at": utcnow().isoformat(),
    })


def skip_reason(stamp, now=None):
    now = aware(now)
    if in_rotation_grace(now):
        until = rotation_at_or_before(now) + GRACE
        return f"rotation is still settling; retry after {until:%Y-%m-%d %H:%M} UTC"
    settled = settled_rotation(now)
    last = last_run(stamp)
    if last is not None and last >= settled:
        following = next_rotation(settled)
        return (
            f"already handled the {settled:%Y-%m-%d %H:%M} UTC rotation; "
            f"next rotation {following:%Y-%m-%d %H:%M} UTC"
        )
    return None


def prepare_weekly(args, stamp):
    # --wait happens before --if-due, so the combination is useful.
    if args.wait:
        wait_for_rotation()
    now = utcnow()
    if in_rotation_grace(now):
        print(f"not due -- {skip_reason(stamp, now)}", file=sys.stderr)
        return None
    if args.if_due:
        reason = skip_reason(stamp, now)
        if reason:
            print(f"not due -- {reason}", file=sys.stderr)
            return None
    # Capture before any network collection. Never acknowledge a later rotation.
    return settled_rotation(now)


def read_titles(path=None, inline=None):
    if inline:
        # A quoted comma-containing title can be passed as CSV.
        return [
            title.strip()
            for title in next(csv.reader([inline]), [])
            if title.strip()
        ]
    if not path:
        return []

    with open(path, encoding="utf-8-sig", newline="", errors="replace") as handle:
        text = handle.read()

    lines = text.splitlines(keepends=True)
    while lines and (
        not lines[0].strip() or lines[0].lstrip().startswith("#")
    ):
        lines.pop(0)
    if not lines:
        return []

    rows = list(csv.reader(io.StringIO("".join(lines))))
    if not rows:
        return []
    names = {"app title", "title", "name", "game", "game title"}
    header = [field.strip().casefold() for field in rows[0]]
    index = next((i for i, field in enumerate(header) if field in names), None)
    if index is not None:
        return [
            row[index].strip()
            for row in rows[1:]
            if len(row) > index and row[index].strip()
            and not (len(row) == 1 and row[0].lstrip().startswith("#"))
        ]
    return [
        line.strip()
        for line in text.splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]


class TextExtractor(HTMLParser):
    BLOCKS = {
        "address", "article", "aside", "blockquote", "br", "dd", "div", "dl",
        "dt", "footer", "h1", "h2", "h3", "h4", "header", "hr", "li", "main",
        "ol", "p", "section", "table", "td", "th", "tr", "ul",
    }

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style"}:
            self.hidden += 1
        elif not self.hidden and tag in self.BLOCKS:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in {"script", "style"}:
            self.hidden = max(0, self.hidden - 1)
        elif not self.hidden and tag in self.BLOCKS:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def html_text(raw):
    parser = TextExtractor()
    parser.feed(raw)
    parser.close()
    return html.unescape("".join(parser.parts))


def load_ownership(epic_path=None, gog_path=None):
    import watchlist as epic

    epic_file = epic.find_owned_file(epic_path)
    if gog_path and not os.path.isfile(gog_path):
        raise FileNotFoundError(f"GOG owned-library file not found: {gog_path}")
    epic_owned, epic_count = epic.load_owned(epic_file)
    gog_owned, gog_count = epic.load_owned(gog_path)
    return (
        {"Epic": epic_owned, "GOG": gog_owned},
        epic_count + gog_count,
    )


def evaluate_store(item, slug_set, owned_slugs, store, details=None, force=False):
    import watchlist as epic

    row = dict(item)
    # owned_slugs is None when no library was loaded (see watchlist.load_owned).
    # "new to you" is only a fact once a library has actually been read.
    row["owned"] = owned_slugs is not None and any(
        v in owned_slugs for v in epic.variants(item["title"]))
    row["playable"] = False
    slug = epic.match(item["title"], slug_set)
    row.update(
        slug=slug, status="not in catalog", stores=[], tier="-", verified="-"
    )

    if slug:
        try:
            detail = None if force else (details or {}).get(slug)
            if not detail_is_valid(detail):
                detail = epic.game_detail(slug, force=force)
            if not detail_is_valid(detail):
                raise ValueError("catalog page could not be parsed confidently")
            if details is not None:
                details[slug] = detail
            row.update(detail)
            row["playable"] = (
                detail["status"] == "Available" and store in detail["stores"]
            )
        except Exception as exc:
            row.update(
                status="?", stores=[], tier="?", verified="?",
                error=f"{type(exc).__name__}: {exc}",
            )

    # Epic hides unannounced giveaways behind placeholder titles such as
    # "Mystery Game 1 - Holiday Sale 2026". There is no title to look up, so
    # calling one "not in the catalog" would assert something unknowable.
    if not slug and epic.UNNAMED_RE.match(item["title"]):
        row.update(
            status="not announced", verdict="SKIP",
            why="title not revealed yet -- no title to compare",
        )
        return row

    if row["owned"]:
        row["verdict"] = "OWNED"
        row["why"] = (
            f"already owned on {store}; "
            + ("playable on GFN" if row["playable"]
               else f"GFN status: {row['status']}")
        )
    elif row.get("error"):
        row["verdict"] = "UNKNOWN"
        row["why"] = f"GFN support could not be checked: {row['error']}"
    elif not slug:
        row["verdict"] = "SKIP"
        row["why"] = "no matching GFN catalog entry"
    elif row["status"] != "Available":
        row["verdict"] = "SKIP"
        row["why"] = f"GFN status is {row['status']}"
    elif row["playable"]:
        row["verdict"] = "CLAIM"
        offer = ""
        if store == "GOG":
            offer = "giveaway; " if item.get("giveaway") else "free to keep; "
        # Without a library there is no way to know whether it is new, and the
        # README's own Ghostrunner 2 case is a claim already owned.
        row["why"] = (
            f"{offer}new to you on {store}; streams on GFN via {store}"
            if owned_slugs is not None else
            f"{offer}streams on GFN via {store}; pass --owned to confirm it is new"
        )
    else:
        row["verdict"] = "NOT FOR GFN"
        listed = ", ".join(row["stores"]) or "no confirmed store"
        row["why"] = f"GFN lists {listed} only -- a {store} claim does not unlock it"
    return row


def split_selection(value, allowed, label):
    selected = tuple(dict.fromkeys(
        part.strip() for part in value.split(",") if part.strip()
    ))
    invalid = set(selected) - set(allowed)
    if invalid:
        raise ValueError(f"unknown {label}: {', '.join(sorted(invalid))}")
    return selected
