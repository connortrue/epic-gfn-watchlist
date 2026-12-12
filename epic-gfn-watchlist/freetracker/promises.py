"""When a game is promised until, and which one to play next.

A promise has one of three shapes, and the page never shows a fourth:

  day      the service publishes an end date.  {"kind": "day", "until": "2026-12-15"}
  month    only a month is known.              {"kind": "month", "month": "2027-01"}
  unknown  no end date is published.           {"kind": "unknown"}

Every promise also carries an `origin`, so the page can say how much to trust
the date:

  published    the service itself states the date
  third-party  a tracker or news site states it, not the service
  unknown      nothing was found; the reason is in `note`

A date is never invented to fill a column. If a parser cannot find one, the row
gets `unknown` and says why.

Pure functions only. No network, no clock reads except through `today`.
"""

import datetime as dt
import re

MONTHS = {
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6,
    "july": 7, "august": 8, "september": 9, "october": 10, "november": 11,
    "december": 12,
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "jun": 6, "jul": 7, "aug": 8,
    "sep": 9, "sept": 9, "oct": 10, "nov": 11, "dec": 12,
}

MONTH_LABELS = {
    1: "January", 2: "February", 3: "March", 4: "April", 5: "May", 6: "June",
    7: "July", 8: "August", 9: "September", 10: "October", 11: "November",
    12: "December",
}

SHORT_MONTHS = {
    1: "Jan", 2: "Feb", 3: "Mar", 4: "Apr", 5: "May", 6: "Jun",
    7: "Jul", 8: "Aug", 9: "Sep", 10: "Oct", 11: "Nov", 12: "Dec",
}

WEEK_DAYS = 7

_DAY_RE = re.compile(
    r"(?:\b(?:mon|tue|tues|wed|thu|thur|thurs|fri|sat|sun)[a-z]*,?\s+)?"
    r"\b(" + "|".join(sorted(MONTHS, key=len, reverse=True)) + r")\.?\s+"
    r"(\d{1,2})(?:st|nd|rd|th)?"
    r"(?:,?\s+(\d{4}))?\b",
    re.I,
)


def today(now=None):
    """The day the page is built for, in UTC."""
    return (now or dt.datetime.now(dt.timezone.utc)).date()


# ------------------------------------------------------------------ parsing

def parse_day(text, reference):
    """First month-and-day in `text`, as an ISO date string, or None.

    `reference` decides the year when the text leaves it out: a month that is
    earlier than the reference month means next year, because a promise that
    already passed is not a promise. Returns None rather than guessing if the
    text holds no date.
    """
    if not isinstance(text, str):
        return None
    match = _DAY_RE.search(text)
    if not match:
        return None
    month = MONTHS[match.group(1).lower().rstrip(".")]
    day = int(match.group(2))
    if match.group(3):
        year = int(match.group(3))
    else:
        year = reference.year
        if month < reference.month:
            year += 1
    try:
        return dt.date(year, month, day).isoformat()
    except ValueError:
        return None


def parse_month(text, reference):
    """Month promise: "January 2027", "January", "2027-01". ISO month or None."""
    if not isinstance(text, str) or not text.strip():
        return None
    iso = re.search(r"\b(\d{4})-(\d{2})\b", text)
    if iso:
        year, month = int(iso.group(1)), int(iso.group(2))
        if 1 <= month <= 12:
            return f"{year:04d}-{month:02d}"
    match = re.search(
        r"\b(" + "|".join(sorted(MONTHS, key=len, reverse=True)) + r")\.?\b"
        r"(?:\s+(\d{4}))?",
        text,
        re.I,
    )
    if not match:
        return None
    month = MONTHS[match.group(1).lower().rstrip(".")]
    if match.group(2):
        year = int(match.group(2))
    else:
        year = reference.year
        if month < reference.month:
            year += 1
    return f"{year:04d}-{month:02d}"


# ------------------------------------------------------------------ promises

HAND_LABEL = "your CSV record"
TRACKER_LABEL = "GameScriptions tracker"


def day_promise(until, origin="published", note="", source="", label=""):
    return {"kind": "day", "until": until, "origin": origin,
            "note": note, "source": source, "label": label}


def month_promise(month, origin="published", note="", source="", label=""):
    return {"kind": "month", "month": month, "origin": origin,
            "note": note, "source": source, "label": label}


def unknown_promise(note, source="", label=""):
    return {"kind": "unknown", "origin": "unknown", "note": note,
            "source": source, "label": label}


def is_third_party(promise):
    return bool(promise) and promise.get("origin") == "third-party"


def reconcile(candidates):
    """One promise from several sources, with any disagreement kept in view.

    Two third parties can state different dates for the same game. Neither is
    thrown away: the earliest date becomes the one the row shows and the order
    uses, and every other date is kept in `others` so the page can show both
    and name which source said which. The earliest is chosen because a game
    that leaves sooner is the one that can be missed.
    """
    usable = [c for c in candidates
              if c and c.get("kind") in ("day", "month") and (
                  c.get("until") if c["kind"] == "day" else c.get("month"))]
    if not usable:
        for candidate in candidates:
            if candidate and candidate.get("kind") == "unknown":
                return candidate
        return unknown_promise("No leaving date is published or recorded.")

    def rank(promise):
        if promise["kind"] == "day":
            return (0, promise["until"])
        return (1, promise["month"] + "-01")

    ordered = sorted(usable, key=rank)
    primary = dict(ordered[0])
    # Two sources that state the same date agree; one of them is enough, so
    # only a genuinely different date is kept as a second answer.
    seen = {(primary["kind"], rank(primary)[1])}
    others, agreeing = [], []
    for item in ordered[1:]:
        key = (item["kind"], rank(item)[1])
        if key in seen:
            label = item.get("label")
            if label and label != primary.get("label"):
                agreeing.append(label)
            continue
        seen.add(key)
        others.append(dict(item))
    if agreeing:
        primary["agreeing"] = agreeing
    if others:
        primary["others"] = others
        if not primary.get("note"):
            primary["note"] = ""
        primary["note"] = (primary["note"] + " " if primary["note"] else "") + (
            "Two third-party sources give different dates. Both are shown."
        )
    return primary


def source_name(promise):
    """Short name of who states a date, for the row tag and the disagreement."""
    if not promise:
        return ""
    if promise.get("label"):
        return promise["label"]
    if promise.get("origin") == "published":
        return "the service"
    if promise.get("origin") == "third-party":
        return "a third party"
    return ""


# ------------------------------------------------------------------ counting

def days_left(promise, on_date):
    """Days from `on_date` until a day promise runs out. None if not a day."""
    if not promise or promise.get("kind") != "day" or not promise.get("until"):
        return None
    try:
        until = dt.date.fromisoformat(promise["until"])
    except (ValueError, TypeError):
        return None
    return (until - on_date).days


def month_days_left(promise, on_date):
    """Days until the first day of a month promise, used for ordering only."""
    if not promise or promise.get("kind") != "month" or not promise.get("month"):
        return None
    try:
        first = dt.date.fromisoformat(promise["month"] + "-01")
    except (ValueError, TypeError):
        return None
    return (first - on_date).days


_PROVENANCE_DATE = re.compile(
    r"\b(\d{1,2}\s+[A-Z][a-z]{2,8}\s+\d{4}|[A-Z][a-z]+\s+\d{1,2},\s*\d{4})\b")


def provenance(promise):
    """Who stated a third-party date, and when: "GameScriptions, 1 Dec 2026".

    The recorded source names the article and the day it was written, so the
    page can show both and a reader can see how old a third-party date is.
    """
    raw = ((promise or {}).get("source") or "").strip()
    if not raw:
        return source_name(promise)
    found = _PROVENANCE_DATE.search(raw)
    name = raw.split(",")[0].strip() if "," in raw else raw.split()[0]
    return f"{name}, {found.group(1)}" if found else name


def leaves_label(promise):
    """Short text for when a game runs out: "15 Dec", "January 2027", "unknown"."""
    if not promise:
        return "unknown"
    if promise.get("kind") == "day" and promise.get("until"):
        try:
            date = dt.date.fromisoformat(promise["until"])
        except (ValueError, TypeError):
            return "unknown"
        return f"{date.day} {SHORT_MONTHS[date.month]}"
    if promise.get("kind") == "month" and promise.get("month"):
        try:
            year, month = promise["month"].split("-")
            return f"{MONTH_LABELS[int(month)]} {year}"
        except (ValueError, KeyError, IndexError):
            return "unknown"
    return "unknown"


def days_label(promise, on_date):
    """Short text for how long that is: "3 days", "2 days ago", "month promise"."""
    days = days_left(promise, on_date)
    if days is not None:
        if days < 0:
            return f"{abs(days)} day{'s' if abs(days) != 1 else ''} ago"
        if days == 0:
            return "today"
        return f"{days} day{'s' if days != 1 else ''}"
    if promise and promise.get("kind") == "month":
        return "month promise"
    return "unknown"


def is_urgent(promise, on_date):
    """True when a day promise ends in less than a week, today included.

    Seven days is a week exactly, not under one, so the flag stops at six.
    """
    days = days_left(promise, on_date)
    return days is not None and 0 <= days < WEEK_DAYS


def days_phrase(days):
    """How long is left, in words: "3 days left", "last day", "9 days ago"."""
    if days is None:
        return ""
    if days < 0:
        return f"{abs(days)} day{'s' if abs(days) != 1 else ''} ago"
    if days == 0:
        return "last day"
    return f"{days} day{'s' if days != 1 else ''} left"


def spoken_days(promise, on_date):
    """What to say out loud about the clock on a row: "3 days left"."""
    days = days_left(promise, on_date)
    if days is None:
        if promise and promise.get("kind") == "month":
            return "a month promise, so no exact day"
        return "no end date"
    if days < 0:
        return "already gone"
    if days == 0:
        return "last day"
    return f"{days} day{'s' if days != 1 else ''} left"


# ------------------------------------------------------------------ ordering

def order_key(row, on_date):
    """Sort key: what runs out first, then what only has a month, then unknown.

    A game already gone sorts above everything, so a stale row is visible
    instead of quietly sinking to the bottom.
    """
    promise = row.get("promise") or {}
    days = days_left(promise, on_date)
    if days is not None:
        bucket = 1
        if days < 0:
            bucket = 0
        return (bucket, days, row.get("title", "").lower())
    month_days = month_days_left(promise, on_date)
    if month_days is not None:
        return (2, month_days, row.get("title", "").lower())
    return (3, 0, row.get("title", "").lower())


def play_order(rows, titles, on_date):
    """Rows from the owner's list, sorted so the top row is the one to play next.

    `titles` is the hand-written list of games the owner cares about. Matching
    ignores case, punctuation and a leading "the", which is enough to join
    "Tony Hawk's Pro Skater 3+4" to a store spelling of the same game.
    """
    wanted = {title_key(title) for title in titles if title.strip()}
    picked = [row for row in rows if title_key(row.get("title", "")) in wanted]
    return sorted(picked, key=lambda row: order_key(row, on_date))


ROMAN = {"i": "1", "ii": "2", "iii": "3", "iv": "4", "v": "5",
         "vi": "6", "vii": "7", "viii": "8", "ix": "9", "x": "10"}


def title_key(title):
    """Loose key for joining a hand-written title to a service's spelling.

    Case, punctuation, a leading "The" and a roman numeral are all normalised,
    so "Warhammer 40,000: Space Marine II" joins "... Space Marine 2" and a
    store's trademark signs in a title do not block a match.
    """
    text = (title or "").lower()
    text = text.replace("&", " and ")
    text = re.sub(r"[^a-z0-9]+", " ", text)
    words = [word for word in text.split() if word]
    if len(words) > 1 and words[0] == "the":
        words = words[1:]
    return " ".join(ROMAN.get(word, word) for word in words)


def week_line(ordered, on_date, limit=3):
    """One sentence for the top of the page, built from the play order.

    Only games that end within a week or have already ended get named, because
    those are the ones a reader can still act on today.
    """
    urgent = [
        row for row in ordered
        if is_urgent(row.get("promise"), on_date)
        or (days_left(row.get("promise"), on_date) or 0) < 0
    ]
    if not ordered:
        return (
            "Your list is empty, or none of it is on a tracked service this "
            "week. Add titles to data/my-list.txt."
        )
    if not urgent:
        top = ordered[0]
        return (
            f"Nothing on your list ends this week. Next up: "
            f"{top['title']} ({top['service']}), {spoken_days(top['promise'], on_date)}."
        )
    parts = []
    for row in urgent[:limit]:
        parts.append(
            f"{row['title']} ({row['service']}, "
            f"{spoken_days(row['promise'], on_date)})"
        )
    sentence = "Play this week: " + "; ".join(parts)
    if len(urgent) > limit:
        sentence += f"; and {len(urgent) - limit} more under a week"
    return sentence + "."
