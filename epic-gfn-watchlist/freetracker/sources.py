"""One fetcher per service, each from that service's own public source.

Every fetcher returns the same shape, so the page can report on the source
itself and not only on the rows:

    {"rows": [...], "meta": {...}}

`meta` says what was read, when, how many rows came back, whether the read
worked, and one sentence on how reliable the dates in it are.

Where the dates come from, in one line each:

  Epic        Epic's own feed states the end of each giveaway.
  PlayStation PlayStation's own blog states the first and last day of the
              monthly window.
  Luna        Amazon states which games join Prime each month, and states no
              end date for them. Leaving dates are recorded by hand in
              data/luna-leaving.csv and labelled third-party.
  Xbox        Microsoft's free-to-play page has the titles, and no end date,
              because free-to-play games have none.
  Steam       Steam states "Free to keep when you get it before <date>" on the
              store page, so the date is published, not inferred.

No source here needs a key. A source that does need one can name
`token_env`: the fetcher is then skipped when the variable is missing, the
last good rows are kept, and the page marks them stale with the date of that
read.
"""

import csv
import html
import json
import os
import re

import watchlist as epic_feed
from freetracker import promises as P

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(HERE, "data")
LUNA_LEAVING_PATH = os.path.join(DATA_DIR, "luna-leaving.csv")

UA = {"User-Agent": ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                     "(KHTML, like Gecko) Chrome/122.0 Safari/537.36"),
      "Accept-Language": "en-US,en;q=0.9"}

PS_FEED_URL = "https://blog.playstation.com/category/ps-plus/feed"
LUNA_ARTICLE = ("https://www.amazongamestudios.com/en-us/news/articles/"
                "luna-{month}-{year}")
# Third party: the Luna Standard catalogue, which carries a "Leaves: <day>"
# line on the games that are about to go. Amazon publishes nothing like it.
LUNA_TRACKER_URL = "https://gamescriptions.com/subscription/service/luna_standard"
LUNA_BROWSE_URL = "https://luna.amazon.com/browse?quick_search=included_with_prime"
XBOX_F2P_URL = "https://www.xbox.com/en-US/play/free-to-play"
# A successful read of the free-to-play page returns about 130 ids. A parse
# below this floor means the page layout moved, so the service is reported
# stale instead of publishing a one-row list.
MIN_XBOX_IDS = 20
STEAM_SEARCH_URL = ("https://store.steampowered.com/search/results/?query"
                    "&start=0&count=100&specials=1&maxprice=free&infinite=1&cc=us")
STEAM_APPDETAILS_URL = ("https://store.steampowered.com/api/appdetails"
                        "?appids={appid}&cc=us&l=english")
STEAM_APP_URL = "https://store.steampowered.com/app/{appid}/?cc=us&l=english"
DISPLAYCATALOG_URL = ("https://displaycatalog.mp.microsoft.com/v7.0/products"
                      "?bigIds={ids}&market=US&languages=en-us")

SERVICES = [
    {
        "key": "luna",
        "name": "Amazon Luna",
        "tier": "Prime",
        "cost": "included with Prime",
        "ends": "leaves",
        "url": "https://luna.amazon.com/browse?quick_search=included_with_prime",
        "source": "Amazon Game Studios monthly Luna post",
        "reliability": (
            "Published additions, but no end date: Amazon states which games "
            "join Prime and never says when one leaves."
        ),
        "section": True,
        "third_party": False,
        "token_env": None,
    },
    {
        "key": "luna_tracker",
        "name": "GameScriptions (Luna tracker)",
        "tier": "Third party",
        "url": LUNA_TRACKER_URL,
        "source": "gamescriptions.com Luna Standard catalogue",
        "reliability": (
            "Third-party tracker, not Amazon. It dates only the games it lists "
            "as leaving, and gives no date at all for a game that just arrived."
        ),
        "section": False,
        "third_party": True,
        "token_env": None,
    },
    {
        "key": "xbox",
        "name": "Xbox Cloud",
        "tier": "Free to play",
        "cost": "free to play",
        "url": XBOX_F2P_URL,
        "source": "xbox.com/play/free-to-play + Microsoft displaycatalog",
        "reliability": (
            "No end date exists: these games are free to play, so there is "
            "nothing to run out."
        ),
        "token_env": None,
    },
    {
        "key": "psplus",
        "name": "PlayStation Plus",
        "tier": "Monthly",
        "cost": "included with Plus",
        "ends": "claim",
        "retain": "stays while you subscribe",
        "url": "https://blog.playstation.com/category/ps-plus/",
        "source": "PlayStation.Blog PS Plus feed",
        "reliability": (
            "Published by Sony in the monthly post, first day to last day. "
            "Once claimed a game stays in the library while the plan is active."
        ),
        "token_env": None,
    },
    {
        "key": "epic",
        "name": "Epic",
        "tier": "Free to keep",
        "cost": "free to keep",
        "ends": "claim",
        "retain": "yours once claimed",
        "url": "https://store.epicgames.com/en-US/free-games",
        "source": "Epic freeGamesPromotions feed",
        "reliability": "Published by Epic: each giveaway carries its own end.",
        "token_env": None,
    },
    {
        "key": "steam",
        "name": "Steam",
        "tier": "Free to keep",
        "cost": "free to keep",
        "url": "https://store.steampowered.com/search/?maxprice=free&specials=1",
        "source": "Steam store search + store page",
        "reliability": (
            "Published by Steam on the store page, in the sentence 'Free to "
            "keep when you get it before ...'."
        ),
        "token_env": None,
    },
]

SERVICE_BY_KEY = {service["key"]: service for service in SERVICES}


# ------------------------------------------------------------------ helpers

def _get(url, timeout=40):
    request = epic_feed.urllib.request.Request(url, headers=UA)
    with epic_feed.urllib.request.urlopen(request, timeout=timeout) as resp:
        return resp.read().decode("utf-8", "replace")


def _get_json(url, timeout=40):
    return json.loads(_get(url, timeout=timeout))


def _row(service_key, title, url, promise, joined=None, note=""):
    info = SERVICE_BY_KEY[service_key]
    return {
        "service_key": service_key,
        "service": info["name"],
        "tier": info["tier"],
        "cost": info.get("cost", ""),
        "ends": info.get("ends", "leaves"),
        "retain": info.get("retain", ""),
        "title": title.strip(),
        "url": url,
        "joined": joined,
        "promise": promise,
        "note": note,
    }


def _meta(service_key, rows, fetched, ok=True, error="", note=""):
    info = SERVICE_BY_KEY[service_key]
    return {
        "key": service_key,
        "name": info["name"],
        "tier": info["tier"],
        "source": info["source"],
        "url": info["url"],
        "reliability": info["reliability"],
        "section": info.get("section", True),
        "third_party": info.get("third_party", False),
        "count": len(rows),
        "fetched": fetched,
        "last_good": fetched if ok else None,
        "ok": ok,
        "stale": not ok,
        "error": error,
        "note": note,
    }


def _result(service_key, rows, fetched, on_date, error="", note=""):
    if hasattr(fetched, "isoformat"):
        fetched = fetched.isoformat()
    meta = _meta(service_key, rows, fetched, ok=not error, error=error, note=note)
    counts = {"day": 0, "month": 0, "unknown": 0}
    for row in rows:
        counts[row["promise"]["kind"]] = counts.get(row["promise"]["kind"], 0) + 1
    meta["promise_counts"] = counts
    meta["urgent"] = sum(
        1 for row in rows if P.is_urgent(row["promise"], on_date)
    )
    return {"rows": rows, "meta": meta}


def _month_name(month):
    return P.MONTH_LABELS[month].lower()


# ------------------------------------------------------------------ Luna

_LUNA_LINK_RE = re.compile(
    r"\[\[A:(https://luna\.amazon\.com/game/[^\]]+)\]\](.*?)\[\[/A\]\]", re.S)
_LUNA_HEADING_RE = re.compile(
    r"^(Now Available:|Coming\s+([A-Z][a-z]+)\s+(\d{1,2}):)")



def _anchorify(page):
    """Keep each link as `[[A:url]]text[[/A]]` so a title stays with its link."""
    return re.sub(
        r'<a\s[^>]*href="([^"]+)"[^>]*>(.*?)</a>',
        lambda m: "[[A:%s]]%s[[/A]]" % (m.group(1), re.sub(r"<[^>]+>", "", m.group(2))),
        page,
        flags=re.S,
    )


def _text_lines(page):
    text = re.sub(r"<script.*?</script>", "", page, flags=re.S)
    text = re.sub(r"<style.*?</style>", "", text, flags=re.S)
    text = _anchorify(text)
    text = re.sub(r"<[^>]+>", "\n", text)
    text = html.unescape(text)
    return [line.strip() for line in text.split("\n") if line.strip()]


def parse_luna_article(page, reference, published=None):
    """Luna Standard games from one monthly Luna post. Pure, testable offline.

    Returns rows for the games the post lists as available or coming, each
    with the date it joined and an unknown promise. Amazon publishes no end
    date for these, so none is invented here.
    """
    rows, seen = [], set()
    heading = None
    for line in _text_lines(page):
        rest = line
        match = _LUNA_HEADING_RE.match(line)
        if match:
            heading = match
            rest = line[match.end():]
        link = _LUNA_LINK_RE.search(rest)
        if not link or not heading:
            continue
        used, heading = heading, None  # a heading introduces one game only
        url, title = link.group(1), html.unescape(link.group(2)).strip()
        if not title or len(title) < 2 or title.lower() in seen:
            continue
        seen.add(title.lower())
        if used.group(2):
            joined = P.parse_day(f"{used.group(2)} {used.group(3)}", reference)
            when = f"Arrives {joined}" if joined else "Arrival date not stated"
        else:
            joined = published
            when = "Available now"
        rows.append(_row(
            "luna", title, url,
            P.unknown_promise(
                "Amazon lists no end date for Luna Standard games, so the "
                "last day is not published.",
                source="Amazon Game Studios Luna post",
            ),
            joined=joined,
            note=when + ", included with Prime.",
        ))
    return rows


def read_luna_leaving(path=LUNA_LEAVING_PATH):
    """Hand-recorded leaving dates: [{"title", "until", "source"}].

    Kept in a file, not scraped, because Amazon publishes no leaving dates at
    all. Every row from here is labelled third-party on the page.
    """
    if not os.path.exists(path):
        return []
    out = []
    with open(path, encoding="utf-8", newline="") as handle:
        for raw in csv.DictReader(
            line for line in handle if not line.lstrip().startswith("#")
        ):
            title = (raw.get("title") or "").strip()
            until = (raw.get("leaving") or "").strip()
            if not title or not until:
                continue
            out.append({
                "title": title,
                "until": until,
                "source": (raw.get("source") or "").strip(),
            })
    return out


def leaving_promise(entry):
    """Promise from one recorded leaving entry, or None if the value is unusable.

    A value of YYYY-MM-DD is a day promise. A value of YYYY-MM is a month
    promise, because only a month was recorded and the day must stay unknown.
    Both are third-party: the owner recorded them from a tracker, so the label
    says so on the row.
    """
    raw = (entry.get("until") or "").strip()
    source_note = entry.get("source") or "data/luna-leaving.csv"
    if re.fullmatch(r"\d{4}-\d{2}", raw):
        return P.month_promise(
            raw, origin="third-party", label=P.HAND_LABEL,
            note="Only the month is recorded, not published by Amazon.",
            source=source_note,
        )
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", raw):
        return P.day_promise(
            raw, origin="third-party", label=P.HAND_LABEL,
            note="Recorded by hand, not published by Amazon.",
            source=source_note,
        )
    return None


# ------------------------------------------------- Luna leaving dates, third party

_EDITION_TAIL = re.compile(
    r"\b(fully loaded|definitive|deluxe|ultimate|gold|complete|digital|"
    r"enhanced|special|standard|premium|legacy|remastered|next stop|"
    r"turbocharged|master crafted)( edition| pack)?\b.*$",
    re.I,
)


def join_key(title):
    """Loose key for joining a store title to a tracker title.

    The tracker writes "WRC Generations: Fully Loaded Edition" where the store
    writes "WRC Generations". An edition tail is dropped so the two join, and
    nothing else is: two different games keep two keys.
    """
    key = P.title_key(title)
    match = _EDITION_TAIL.search(key)
    return key[:match.start()].strip() if match else key


def parse_luna_tracker(page, reference):
    """Luna Standard entries from the tracker page: [{title, until, url}].

    Each card carries an optional "Leaves: Dec 15" line. A card without one
    means the tracker has no leaving date for that game, which is different
    from not looking at all, and `until` stays None so nothing is invented.
    """
    entries = []
    for chunk in page.split("<h5 ")[1:]:
        head = chunk[:400]
        match = re.search(r'title="([^"]+)"', head)
        if not match:
            continue
        title = html.unescape(match.group(1))
        title = re.sub(r"\s*\(\d{4}\)\s*$", "", title).strip()
        if not title:
            continue
        card = chunk[:4000]
        leaves = re.search(r"Leaves:\s*([A-Za-z]{3,9}\.?\s+\d{1,2})", card)
        game = re.search(r'href="(/game/\d+)"', head)
        entries.append({
            "title": title,
            "until": P.parse_day(leaves.group(1), reference) if leaves else None,
            "url": ("https://gamescriptions.com" + game.group(1)) if game else "",
        })
    return entries


def merge_luna_rows(rows, csv_entries, tracker_entries):
    """Fold the hand CSV and the tracker into the Luna rows.

    Returns (rows, tracker_dates). Never picks one source silently: every date
    becomes a candidate for its row, `P.reconcile` keeps the earliest as the
    shown date and stores the other under `others`, and each promise carries
    its `label` so the page can say which third party said what. A row the
    tracker lists with no date keeps `unknown` and gains a note saying so.
    """
    index = {}
    for row in rows:
        index.setdefault(join_key(row["title"]), row)
    candidates, tracker_undated, tracker_dates = {}, set(), 0

    for entry in csv_entries:
        promise = leaving_promise(entry)
        if promise is None:
            continue
        key = join_key(entry["title"])
        row = index.get(key)
        if row is None:
            row = _row("luna", entry["title"], LUNA_BROWSE_URL, promise,
                       joined=None, note="")
            rows.append(row)
            index[key] = row
        candidates.setdefault(key, []).append(promise)

    for entry in tracker_entries:
        key = join_key(entry["title"])
        if not entry.get("until"):
            tracker_undated.add(key)
            continue
        promise = P.day_promise(
            entry["until"], origin="third-party", label=P.TRACKER_LABEL,
            note="Third-party date, not published by Amazon.",
            source="GameScriptions Luna Standard catalogue",
        )
        row = index.get(key)
        if row is None:
            row = _row("luna", entry["title"],
                       entry.get("url") or LUNA_BROWSE_URL, promise,
                       joined=None, note="")
            rows.append(row)
            index[key] = row
        candidates.setdefault(key, []).append(promise)
        tracker_dates += 1

    for key, items in candidates.items():
        index[key]["promise"] = P.reconcile(items)

    for row in rows:
        if row["promise"]["kind"] != "unknown":
            continue
        if join_key(row["title"]) in tracker_undated:
            note = "The GameScriptions tracker lists this game with no leaving date either."
            row["note"] = (row["note"] + " " if row["note"] else "") + note
    return rows, tracker_dates


def read_luna_tracker(reference):
    """(entries, meta bits) from the tracker page. Raises if it cannot be read."""
    page = _get(LUNA_TRACKER_URL)
    entries = parse_luna_tracker(page, reference)
    if not entries:
        raise ValueError("no game cards parsed from the tracker page")
    return entries


def fetch_luna(on_date, force=False, leaving_path=LUNA_LEAVING_PATH):
    """Luna Prime rotation: this month's additions plus recorded leaving dates."""
    errors, rows, article_note = [], [], ""
    article_rows = []
    for back in (0, 1):
        month = on_date.month - back
        year = on_date.year
        if month < 1:
            month += 12
            year -= 1
        url = LUNA_ARTICLE.format(month=_month_name(month), year=year)
        try:
            page = _get(url)
        except Exception as exc:  # noqa: BLE001 - try the previous month too
            errors.append(f"{month}/{year}: {type(exc).__name__}: {exc}")
            continue
        match = re.search(r"Published\s+([A-Z][a-z]+ \d{1,2}, \d{4})", page)
        published = P.parse_day(match.group(1), on_date) if match else None
        article_rows = parse_luna_article(page, on_date, published)
        article_note = f"Read the Luna post for {P.MONTH_LABELS[month]} {year}."
        break

    rows.extend(article_rows)

    tracker_entries, tracker_error = [], ""
    try:
        tracker_entries = read_luna_tracker(on_date)
    except Exception as exc:  # noqa: BLE001 - the CSV still works without it
        tracker_error = f"{type(exc).__name__}: {exc}"

    rows, tracker_dates = merge_luna_rows(
        rows, read_luna_leaving(leaving_path), tracker_entries
    )

    dated = sum(1 for row in rows if row["promise"]["kind"] == "day")
    third = sum(1 for row in rows if P.is_third_party(row["promise"]))
    error = "" if rows else "; ".join(errors) or "no Luna rows found"
    note = article_note or "No monthly Luna post could be read."
    note += f" {dated} rows carry a day, {third} of them from a third party."

    tracker_meta = _meta(
        "luna_tracker", [], P.today().isoformat(),
        ok=not tracker_error, error=tracker_error,
        note=(
            f"{len(tracker_entries)} games listed, {tracker_dates} with a leaving date."
            if not tracker_error else
            "Tracker unreadable this run; your CSV still supplies its dates."
        ),
    )
    tracker_meta["count"] = tracker_dates if not tracker_error else 0

    result = _result("luna", rows, P.today(), on_date, error=error, note=note)
    return {"luna": result, "luna_tracker": {"rows": [], "meta": tracker_meta}}


# ------------------------------------------------------------------ Xbox

_EDITION_RE = re.compile(r"\s+[-\u2013]\s+(.+)$")
_EDITION_WORDS = re.compile(
    r"edition|pack|bundle|starter|upgrade|battle pass", re.I)


def collapse_editions(entries):
    """One row per game from [(title, id)], folding ' - ... Edition' variants.

    The free-to-play page lists each edition of a game separately, so Century:
    Age of Ashes arrives six times. A suffix that names an edition, pack or
    bundle folds into the shortest title for that game; a real sequel keeps its
    own row because it has no separating dash.
    """
    best = {}
    for title, product_id in entries:
        suffix = _EDITION_RE.search(title)
        base = title[:suffix.start()] if suffix and _EDITION_WORDS.search(
            suffix.group(1)) else title
        key = base.strip().lower()
        if key not in best or len(title) < len(best[key][0]):
            best[key] = (title, product_id)
    return [best[key] for key in sorted(best)]


_XBOX_NOT_A_GAME = re.compile(
    r"\b(demo|free trial|trial|friend[\u2019']s pass|starter pack|"
    r"starter edition|bundle|expansion|free access|pilot[\u2019']s heart|"
    r"shipment|jump-start)\b",
    re.I,
)
_XBOX_PLATFORM = re.compile(r"\s+for\s+xbox\s+(?:one|series\s+x\|s|360)\s*$", re.I)
# A game that Microsoft lists more than once under different names. The first
# part is what the key must contain or start with; the second is the name the
# page prints, so one game is one line.
_XBOX_FAMILIES = (
    ("fortnite", "Fortnite"),
    ("dc universe online", "DC Universe Online"),
    ("enlisted", "Enlisted"),
)


def xbox_family(title):
    """(key, name to print) for a title that may be part of a game family."""
    key = _XBOX_PLATFORM.sub("", title or "").strip().lower()
    key = re.sub(r"[\u00ae\u2122]", "", key).strip()
    for needle, name in _XBOX_FAMILIES:
        if needle == "fortnite":
            if needle in key:
                return needle, name
        elif key.startswith(needle):
            return needle, name
    return key, ""


def clean_xbox_titles(entries):
    """Games only, each game once: (kept, dropped, folded).

    Microsoft's free-to-play page also lists demos, trials, friend's passes and
    starter packs, and it lists a game again for each console. A demo is not a
    game to play and two editions are not two games, so both go before a row is
    built and before the page prints a count.
    """
    kept, dropped = [], []
    for title, product_id in entries:
        if _XBOX_NOT_A_GAME.search(title or ""):
            dropped.append(title)
            continue
        kept.append((title, product_id))
    out, index, folded = [], {}, 0
    for title, product_id in kept:
        key, family = xbox_family(title)
        if key in index:
            folded += 1
            if family:
                out[index[key]] = (family, out[index[key]][1])
            continue
        index[key] = len(out)
        out.append((family or title, product_id))
    return out, dropped, folded


def parse_xbox_ids(page):
    """Store ids from every embedded product list on the free-to-play page.

    The page describes itself in several arrays and the first one is not
    always the catalogue, so every `"products":[...]` array is read and the
    results are unioned. A single array would silently return one title.
    """
    seen, ids = set(), []
    for match in re.finditer(r'"products":\s*\[(.*?)\]', page, re.S):
        for value in re.findall(r'"([A-Z0-9]{12})"', match.group(1)):
            if value not in seen:
                seen.add(value)
                ids.append(value)
    return ids


def fetch_xbox(on_date, force=False):
    try:
        page = _get(XBOX_F2P_URL)
        ids = parse_xbox_ids(page)
        if len(ids) < MIN_XBOX_IDS:
            raise ValueError(
                f"only {len(ids)} product ids in the free-to-play page; "
                f"expected at least {MIN_XBOX_IDS}")

        titles, failed = [], 0
        for start in range(0, len(ids), 20):
            chunk = ids[start:start + 20]
            try:
                data = _get_json(DISPLAYCATALOG_URL.format(ids=",".join(chunk)))
            except Exception:  # noqa: BLE001 - one batch must not kill the list
                failed += 1
                continue
            for product in data.get("Products") or []:
                props = (product.get("LocalizedProperties") or [{}])[0]
                title = (props.get("ProductTitle") or "").strip()
                if title:
                    titles.append((title, product.get("ProductId")))
        if not titles:
            raise ValueError("free-to-play titles did not resolve")
        rows, seen = [], set()
        cleaned, dropped, folded = clean_xbox_titles(collapse_editions(titles))
        for title, product_id in cleaned:
            if title.lower() in seen:
                continue
            seen.add(title.lower())
            rows.append(_row(
                "xbox", title,
                f"https://www.xbox.com/en-US/play/games/{product_id}",
                P.unknown_promise(
                    "Free to play, so Microsoft promises no end date. Cloud "
                    "play needs a controller and the free tier of the app.",
                    source="xbox.com/play/free-to-play",
                ),
                note="",
            ))
        note = "Listed on Microsoft's free-to-play page."
        if dropped:
            note += (f" {len(dropped)} were demos, trials, passes or packs, "
                     "not games, and were left out.")
        if folded:
            note += (f" {folded} were the same game twice and are shown once.")
        if failed:
            note += f" {failed} title batches did not resolve."
        return _result("xbox", rows, P.today(), on_date, note=note)
    except Exception as exc:  # noqa: BLE001
        return _result("xbox", [], P.today(), on_date,
                       error=f"{type(exc).__name__}: {exc}")


# ------------------------------------------------------------------ PlayStation

_PS_STRONG_RE = re.compile(r"<strong>(.{2,90}?)</strong>\s*\|?\s*PS")
_PS_WINDOW_RE = re.compile(
    r"from\s+(?:[A-Za-z]+,\s*)?([A-Za-z]+\s+\d{1,2}(?:,\s*\d{4})?)\s+to\s+"
    r"(?:[A-Za-z]+,?\s*)?([A-Za-z]+\s+\d{1,2}(?:,\s*\d{4})?)",
    re.I,
)


def parse_ps_monthly(item_html, title, reference):
    """Monthly games and their published window from one PS Plus blog item."""
    text = html.unescape(re.sub(r"<[^>]+>", " ", item_html))
    window = _PS_WINDOW_RE.search(text)
    until = P.parse_day(window.group(2), reference) if window else None
    start = P.parse_day(window.group(1), reference) if window else None
    titles = [
        html.unescape(re.sub(r"\s+", " ", value)).strip()
        for value in _PS_STRONG_RE.findall(item_html)
    ]
    titles = [value for value in titles if value]
    if not titles and ":" in title:
        head = title.split(":", 1)[1]
        titles = [part.strip() for part in head.split(",") if part.strip()]
    promise = (
        P.day_promise(until, origin="published",
                      note="Sony's own monthly window. Claim it before it closes; "
                           "once claimed it stays in the library while you subscribe.",
                      source="PlayStation.Blog")
        if until else
        P.unknown_promise("Sony's post did not state a closing date.",
                          source="PlayStation.Blog")
    )
    return [
        {"title": value, "promise": promise, "joined": start}
        for value in titles
    ]


def fetch_psplus(on_date, force=False):
    try:
        feed = _get(PS_FEED_URL)
        items = re.findall(r"<item>(.*?)</item>", feed, re.S)
        chosen = None
        for item in items:
            title_match = re.search(r"<title>(.*?)</title>", item, re.S)
            title = html.unescape(
                re.sub(r"<!\[CDATA\[|\]\]>", "", title_match.group(1))
            ).strip() if title_match else ""
            if re.match(r"PlayStation Plus Monthly Games for", title, re.I):
                chosen = (item, title)
                break
        if not chosen:
            raise ValueError("no monthly games post in the PS Plus feed")
        item, title = chosen
        content = re.search(r"<content:encoded>(.*?)</content:encoded>", item, re.S)
        body = re.sub(r"<!\[CDATA\[|\]\]>", "", content.group(1) if content else "")
        published = re.search(r"<pubDate>(.*?)</pubDate>", item, re.S)
        reference = on_date
        if published:
            try:
                parsed = epic_feed.parse_dt(published.group(1))
                if parsed:
                    reference = parsed.date()
            except Exception:  # noqa: BLE001 - fall back to the build date
                pass
        parsed_rows = parse_ps_monthly(body, title, reference)
        rows = []
        for entry in parsed_rows:
            rows.append(_row(
                "psplus", entry["title"],
                "https://www.playstation.com/en-us/ps-plus/",
                entry["promise"], joined=entry["joined"],
                note="All Plus tiers can claim it.",
            ))
        if not rows:
            raise ValueError("no games parsed from the monthly post")
        return _result("psplus", rows, P.today(), on_date,
                       note=f"Post: {title}")
    except Exception as exc:  # noqa: BLE001
        return _result("psplus", [], P.today(), on_date,
                       error=f"{type(exc).__name__}: {exc}")


# ------------------------------------------------------------------ Epic

EPIC_PLACEHOLDER_RE = re.compile(r"^mystery game\b", re.I)


def is_epic_placeholder(title):
    """True for Epic's unnamed holiday slot, which is not a game title."""
    return bool(EPIC_PLACEHOLDER_RE.search((title or "").strip()))


def is_free_game(kind):
    """True for a game. A DLC pack or a costume is not a free game to play."""
    return (kind or "game").strip().lower() == "game"


def fetch_epic(on_date, force=False):
    try:
        current, upcoming = epic_feed.parse_epic(
            epic_feed.fetch_json(epic_feed.EPIC_URL, timeout=30)
        )
        current = [i for i in current if not is_epic_placeholder(i["title"])]
        upcoming = [i for i in upcoming if not is_epic_placeholder(i["title"])]
        rows = []
        for item in current:
            rows.append(_row(
                "epic", item["title"],
                epic_feed.product_url(item)
                if hasattr(epic_feed, "product_url")
                else "https://store.epicgames.com/en-US/free-games",
                P.day_promise(item["until"], origin="published",
                              note="Epic's own end for this giveaway.",
                              source="Epic freeGamesPromotions"),
                joined=None, note="Free right now, claim it and keep it.",
            ))
        for item in upcoming:
            rows.append(_row(
                "epic", item["title"],
                "https://store.epicgames.com/en-US/free-games",
                P.day_promise(item["to"], origin="published",
                              note="Next week's giveaway, with Epic's own end date.",
                              source="Epic freeGamesPromotions"),
                joined=None if item.get("from") in (None, "?") else item["from"],
                note=f"Not free yet: starts {item.get('from', 'unknown')}.",
            ))
        if not rows:
            raise ValueError("Epic feed returned no giveaways")
        return _result("epic", rows, P.today(), on_date)
    except Exception as exc:  # noqa: BLE001
        return _result("epic", [], P.today(), on_date,
                       error=f"{type(exc).__name__}: {exc}")


# ------------------------------------------------------------------ Steam

_STEAM_ITEM_RE = re.compile(
    r'data-ds-appid="(\d+)".*?<span class="title">(.*?)</span>', re.S)
_STEAM_KEEP_RE = re.compile(
    r"Free to keep when you get it before\s+([A-Za-z]{3,9}\s+\d{1,2}[^.<]{0,20})",
    re.I)


def parse_steam_search(results_html):
    """[(appid, title)] from a Steam search results fragment."""
    out = []
    for appid, title in _STEAM_ITEM_RE.findall(results_html or ""):
        title = html.unescape(re.sub(r"<[^>]+>", "", title)).strip()
        if title:
            out.append((appid, title))
    return out


def fetch_steam(on_date, force=False):
    """Steam free-to-keep promotions.

    Steam's own store page is the gate and the date: a page that says "Free to
    keep when you get it before Thursday 18 December" is a free-to-keep promo,
    and one that does not is an ordinary discount. The search feed cannot tell
    the two apart, and its price block reports a 100% discount with a non-zero
    final price, so the sentence is used instead of the numbers.
    """
    try:
        payload = _get_json(STEAM_SEARCH_URL)
        items = parse_steam_search(payload.get("results_html", ""))
        rows, unknown_dates, no_sentence, not_a_game = [], 0, 0, 0
        for appid, title in items:
            try:
                page = _get(STEAM_APP_URL.format(appid=appid))
            except Exception:  # noqa: BLE001 - skip this title only
                continue
            match = _STEAM_KEEP_RE.search(page)
            if not match:
                no_sentence += 1
                continue
            until = P.parse_day(match.group(1), on_date)
            real_title = title.strip()
            detail = {}
            try:
                detail = (_get_json(STEAM_APPDETAILS_URL.format(appid=appid))
                          .get(str(appid)) or {}).get("data") or {}
            except Exception:  # noqa: BLE001 - the name and kind are optional
                pass
            real_title = (detail.get("name") or real_title).strip()
            if until:
                promise = P.day_promise(
                    until, origin="published",
                    note="Steam's own sentence on the store page.",
                    source="Steam store page",
                )
            else:
                unknown_dates += 1
                promise = P.unknown_promise(
                    "Steam shows the end of this promotion on the store page, "
                    "but it could not be read this run.",
                    source="Steam store page",
                )
            if not is_free_game(detail.get("type")):
                # A pack, a costume or a soundtrack is not a game to play.
                not_a_game += 1
                continue
            rows.append(_row(
                "steam", real_title,
                f"https://store.steampowered.com/app/{appid}/",
                promise, joined=None,
                note="Free to keep for a limited time.",
            ))
        note = ("Only a free-to-keep promotion is listed; permanently free "
                "games are not.")
        if no_sentence:
            note += (f" {no_sentence} discounted title(s) were just a discount, "
                     "not free to keep.")
        if not_a_game:
            note += f" {not_a_game} free pack(s) were not a game and were left out."
        if unknown_dates:
            note += f" {unknown_dates} end date(s) unknown this run."
        return _result("steam", rows, P.today(), on_date, note=note)
    except Exception as exc:  # noqa: BLE001
        return _result("steam", [], P.today(), on_date,
                       error=f"{type(exc).__name__}: {exc}")


# ------------------------------------------------------------------ all

FETCHERS = {
    "luna": fetch_luna,
    "xbox": fetch_xbox,
    "psplus": fetch_psplus,
    "epic": fetch_epic,
    "steam": fetch_steam,
}


def fetch_all(on_date, services=None, force=False, leaving_path=LUNA_LEAVING_PATH):
    """{source key: result} for every selected service; a failure is reported."""
    results = {}
    for key, fetcher in FETCHERS.items():
        if services is not None and key not in services:
            continue
        if key == "luna":
            # Luna reads two sources and reports both, so the digest can say
            # which one supplied a date.
            results.update(
                fetcher(on_date, force=force, leaving_path=leaving_path)
            )
        else:
            results[key] = fetcher(on_date, force=force)
    return results
