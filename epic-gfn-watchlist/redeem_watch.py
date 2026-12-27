#!/usr/bin/env python3
"""Redeem Watch: a small daily watcher that emails only new claimables.

Reads one watch list CSV (title, store, url, code), checks the live free-game
sources, and builds one plain-text email for the new games that can be claimed
or codes that can be redeemed. Nothing is sent unless --send is passed.

Watch list columns:
    title   game name to match
    store   Epic, GOG, Prime Gaming, or blank for any store
    url     store page or redeem page (also used to match Epic/GOG slugs)
    code    optional redemption code; sent once, then remove or blank it

Sources checked today:
    Epic weekly free promotions (current only)
    Epic off-rotation 100%-off base games
    Prime Gaming PC games and GOG PC games from the public LootScraper
    Atom feed (the watcher does not call GOG or Amazon directly)

The script does not log in to a store, check whether a code was already used,
or scrape arbitrary store pages. A store page is the link the email tells you
to open; the feeds tell the watcher when a watched game is free. See
CREDITS.md for source credit and docs/t216-tool-landscape.md for the terms
check.

Usage:
    python3 redeem_watch.py --list redeem-watch.csv
    python3 redeem_watch.py --list redeem-watch.csv --send

Preview is the default. --send uses Brevo SMTP settings when present:
    WATCHER_BREVO_LOGIN    Brevo SMTP login from the SMTP & API page
    WATCHER_BREVO_KEY      Brevo SMTP key (not the API key)
    WATCHER_EMAIL_FROM     verified sender (defaults to the Brevo login)
    WATCHER_EMAIL_TO       recipient (or pass --to)

The old SMTP route still works when Brevo settings are absent:
    WATCHER_SMTP_HOST      default smtp.gmail.com
    WATCHER_SMTP_PORT      default 587 (465 uses SMTP over SSL)
    WATCHER_SMTP_USER      SMTP login (also the default From address)
    WATCHER_SMTP_PASSWORD  SMTP password or app password
    WATCHER_EMAIL_FROM     optional From address
    WATCHER_EMAIL_TO       recipient (or pass --to)

Stdlib only. No paid account; free Brevo SMTP is optional.
"""

import argparse
import csv
import datetime
import hashlib
import json
import os
import re
import smtplib
import ssl
import sys
import urllib.parse
import xml.etree.ElementTree as ET
from email.message import EmailMessage
from email.utils import formatdate, make_msgid

import epic_deals
import toolkit_core as core
import watchlist as epic

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_STATE = os.path.join(HERE, ".redeem_watch_state.json")
LOOTSCRAPER_URL = "https://feed.eikowagenknecht.com/lootscraper.xml"
ATOM_NS = {"a": "http://www.w3.org/2005/Atom"}
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

STORE_ALIASES = {
    "epic": "Epic",
    "epic games": "Epic",
    "epic games store": "Epic",
    "gog": "GOG",
    "gog.com": "GOG",
    "prime": "Prime Gaming",
    "prime gaming": "Prime Gaming",
    "amazon": "Prime Gaming",
    "amazon prime": "Prime Gaming",
    "amazon luna": "Prime Gaming",
    "luna": "Prime Gaming",
}


# ---------------------------------------------------------------- watch list

def normalize_store(value):
    raw = " ".join((value or "").strip().split())
    if not raw:
        return ""
    return STORE_ALIASES.get(raw.casefold(), raw)


def load_watchlist(path):
    """Read title, store, url, code rows from a CSV file."""
    with open(path, encoding="utf-8-sig", newline="") as handle:
        lines = [
            line for line in handle
            if line.strip() and not line.lstrip().startswith("#")
        ]
    if not lines:
        raise ValueError("watch list is empty")
    reader = csv.DictReader(lines)
    fields = {
        (name or "").strip().casefold(): name
        for name in (reader.fieldnames or [])
    }
    if "title" not in fields:
        raise ValueError("watch list needs a title column")
    aliases = {
        "title": fields["title"],
        "store": fields.get("store"),
        "url": fields.get("url"),
        "code": fields.get("code"),
    }
    rows = []
    for raw in reader:
        title = (raw.get(aliases["title"]) or "").strip()
        if not title:
            continue
        store = normalize_store(
            raw.get(aliases["store"]) if aliases["store"] else ""
        )
        url = (raw.get(aliases["url"]) or "").strip() if aliases["url"] else ""
        if url and not url.startswith(("http://", "https://")):
            raise ValueError(f"watch list URL must be http(s): {url}")
        code = (raw.get(aliases["code"]) or "").strip() if aliases["code"] else ""
        rows.append({"title": title, "store": store, "url": url, "code": code})
    return rows


# ---------------------------------------------------------------- helpers

def title_slugs(title):
    return set(epic.variants(title))


def url_slugs(url):
    """Extract the game slug from known store-page URL shapes."""
    if not url:
        return set()
    path = urllib.parse.unquote(urllib.parse.urlparse(url).path)
    parts = [part for part in path.split("/") if part]
    out = set()
    for marker in ("p", "game", "claims"):
        if marker in parts:
            index = parts.index(marker)
            if index + 1 < len(parts):
                out.add(epic.slugify(parts[index + 1]))
    return {slug for slug in out if slug}


def _offer(title, store, url, until="", note="", key="", slugs=()):
    return {
        "title": title,
        "store": store,
        "url": url,
        "until": until,
        "note": note,
        "key": key,
        "slugs": title_slugs(title) | {epic.slugify(slug) for slug in slugs if slug},
    }


# ---------------------------------------------------------------- live sources

def epic_free_offers(now=None, force=False):
    payload = epic.fetch_json(epic.EPIC_URL, timeout=35)
    current, _upcoming = epic.parse_epic(payload, now=now)
    offers = []
    for item in current:
        slug = item.get("epic_slug") or ""
        name_slug = epic.slugify(item["title"])
        offers.append(_offer(
            title=item["title"],
            store="Epic",
            url=epic.product_url(item),
            until=item.get("until") or "",
            note="Free on Epic now",
            key=f"epic:{name_slug}:{item.get('until') or 'unknown'}",
            slugs=(slug,) if slug else (),
        ))
    return offers


def epic_deal_offers(now=None, force=False):
    offers = []
    for deal in epic_deals.load_deals(force=force, now=now):
        slug = epic.slugify(deal["title"])
        offers.append(_offer(
            title=deal["title"],
            store="Epic",
            url=deal["link"],
            until=deal["until"],
            note="100% off base game",
            key=f"epic-deal:{slug}:{deal['ends_at']}",
        ))
    return offers


# Read Prime and GOG only through LootScraper's public feed. Do not add a direct
# GOG catalogue call: GOG User Agreement 11.1(e) bans automated extraction tools.
FEED_STORES = (
    ("source:amazon", "Prime Gaming", "prime", "Prime membership required"),
    ("source:gog", "GOG", "gog", "Free on GOG"),
)


def parse_lootscraper_atom(raw):
    """Return Prime Gaming and GOG PC game offers from LootScraper."""
    if isinstance(raw, bytes):
        raw = raw.decode("utf-8", "replace")
    root = ET.fromstring(raw)
    offers = []
    for entry in root.findall("a:entry", ATOM_NS):
        categories = {
            (cat.attrib.get("term") or "").strip().casefold()
            for cat in entry.findall("a:category", ATOM_NS)
        }
        if not {"platform:pc", "type:game"} <= categories:
            continue
        feed_store = next(
            (item for item in FEED_STORES if item[0] in categories), None
        )
        if feed_store is None:
            continue
        _source, store_name, key_prefix, note = feed_store
        entry_title = (entry.findtext("a:title", default="", namespaces=ATOM_NS)
                       or "").strip()
        if " - " in entry_title:
            title = entry_title.split(" - ", 1)[1].strip()
        else:
            title = entry_title
        link = ""
        for node in entry.findall("a:link", ATOM_NS):
            if node.attrib.get("href"):
                link = node.attrib["href"].strip()
                break
        updated = (entry.findtext("a:updated", default="", namespaces=ATOM_NS)
                   or "").strip()
        if not title or not link:
            continue
        slug = epic.slugify(title)
        day = updated[:10] if updated else "unknown"
        offers.append(_offer(
            title=title,
            store=store_name,
            url=link,
            note=note,
            key=f"{key_prefix}:{slug}:{day}",
        ))
    return offers


def lootscraper_offers(now=None, force=False):
    return parse_lootscraper_atom(epic.fetch(LOOTSCRAPER_URL, timeout=35))


def collect_offers(now=None, force=False):
    """Run every source; one failed source does not stop the others."""
    offers, errors = [], []
    checks = (
        ("Epic free games", epic_free_offers),
        ("Epic 100%-off deals", epic_deal_offers),
        ("LootScraper (Prime/GOG)", lootscraper_offers),
    )
    for label, source in checks:
        try:
            offers.extend(source(now=now, force=force))
        except Exception as exc:  # noqa: BLE001 - one dead source must not kill the run
            errors.append(f"{label}: {type(exc).__name__}: {exc}")
    return offers, errors


# ---------------------------------------------------------------- matching

def build_alerts(rows, offers):
    """Turn watch-list rows and live offers into one-time alert records."""
    alerts = []
    used_offer_keys = set()
    for row in rows:
        if row.get("code"):
            raw = "\x1f".join((
                (row.get("store") or "").casefold(),
                row["title"].strip().casefold(),
                row["code"].strip(),
            ))
            digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]
            alerts.append({
                "kind": "code",
                "key": f"code:{digest}",
                "title": row["title"],
                "store": row.get("store") or "Code",
                "url": row.get("url") or "",
                "until": "",
                "note": "",
                "code": row["code"],
            })
            continue

        row_store = (row.get("store") or "").casefold()
        row_slugs = title_slugs(row["title"]) | url_slugs(row.get("url") or "")
        matched_stores = set()
        for offer in offers:
            offer_store = (offer.get("store") or "").casefold()
            if row_store and offer_store != row_store:
                continue
            if offer_store in matched_stores:
                continue
            if not (row_slugs & set(offer.get("slugs") or ())):
                continue
            key = "offer:" + offer["key"]
            if key in used_offer_keys:
                continue
            matched_stores.add(offer_store)
            used_offer_keys.add(key)
            alerts.append({
                "kind": "offer",
                "key": key,
                "title": offer["title"],
                "store": offer["store"],
                "url": row.get("url") or offer.get("url") or "",
                "until": offer.get("until") or "",
                "note": offer.get("note") or "",
                "code": "",
            })
    return alerts


# ---------------------------------------------------------------- state

def load_state(path):
    default = {"seen": {}, "last_sent_date": None}
    try:
        with open(path, encoding="utf-8") as handle:
            payload = json.load(handle)
    except FileNotFoundError:
        return default
    except (OSError, ValueError, TypeError):
        print(f"redeem-watch: ignoring unreadable state file {path}",
              file=sys.stderr)
        return default
    if not isinstance(payload, dict) or not isinstance(payload.get("seen"), dict):
        return default
    last = payload.get("last_sent_date")
    if last is not None and not isinstance(last, str):
        last = None
    return {"seen": dict(payload["seen"]), "last_sent_date": last}


def save_state(path, state):
    core.atomic_json(path, {
        "seen": state.get("seen") or {},
        "last_sent_date": state.get("last_sent_date"),
    })


# ---------------------------------------------------------------- email

def compose_email(alerts, errors, today):
    offers = sorted(
        (a for a in alerts if a["kind"] == "offer"),
        key=lambda a: (a["store"].casefold(), a["title"].casefold()),
    )
    codes = sorted(
        (a for a in alerts if a["kind"] == "code"),
        key=lambda a: a["title"].casefold(),
    )
    count = len(alerts)
    noun = "item" if count == 1 else "items"
    subject = f"Redeem Watch: {count} new {noun} to claim or redeem ({today})"
    lines = [
        f"Redeem Watch -- {today}",
        "",
        f"{count} new {noun} you can claim or redeem today.",
        "",
    ]
    if offers:
        lines.append("FREE TO CLAIM")
        for alert in offers:
            lines.append(f"- {alert['title']} [{alert['store']}]")
            if alert.get("note"):
                lines.append(f"  {alert['note']}")
            if alert.get("until"):
                lines.append(f"  Ends: {alert['until']}")
            if alert.get("url"):
                lines.append(f"  Claim: {alert['url']}")
            lines.append("")
    if codes:
        lines.append("CODES READY TO REDEEM")
        for alert in codes:
            lines.append(f"- {alert['title']} [{alert['store']}]")
            lines.append(f"  Code: {alert['code']}")
            if alert.get("url"):
                lines.append(f"  Redeem: {alert['url']}")
            lines.append("")
    if errors:
        lines.append("COULD NOT CHECK")
        for error in errors:
            lines.append(f"- {error}")
        lines.append("")
    lines.append("This is one email per day, sent only when something new appears.")
    lines.append("Remove a row, or blank its code, after you claim or redeem it.")
    return subject, "\n".join(lines).rstrip() + "\n"


def email_config(env=None, to=None):
    env = os.environ if env is None else env
    brevo_login = (env.get("WATCHER_BREVO_LOGIN") or "").strip()
    brevo_key = env.get("WATCHER_BREVO_KEY") or ""
    legacy_user = (env.get("WATCHER_SMTP_USER") or "").strip()
    legacy_password = env.get("WATCHER_SMTP_PASSWORD") or ""
    legacy_host = (env.get("WATCHER_SMTP_HOST") or "").strip()
    legacy_port = (env.get("WATCHER_SMTP_PORT") or "").strip()
    brevo_any = bool(brevo_login or brevo_key.strip())
    legacy_any = bool(legacy_user or legacy_password.strip()
                      or legacy_host or legacy_port)

    route = "brevo" if brevo_any or not legacy_any else "smtp"
    missing = []
    if route == "brevo":
        if not brevo_login:
            missing.append("WATCHER_BREVO_LOGIN")
        if not brevo_key.strip():
            missing.append("WATCHER_BREVO_KEY")
        user = brevo_login
        password = brevo_key
        host = "smtp-relay.brevo.com"
        default_port = 587
    else:
        if not legacy_user:
            missing.append("WATCHER_SMTP_USER")
        if not legacy_password.strip():
            missing.append("WATCHER_SMTP_PASSWORD")
        user = legacy_user
        password = legacy_password
        host = legacy_host or "smtp.gmail.com"
        default_port = 587
    recipient = (to or env.get("WATCHER_EMAIL_TO") or "").strip()
    if not recipient:
        missing.append("WATCHER_EMAIL_TO (or --to)")
    if missing:
        hint = ""
        if route == "brevo" and not brevo_any:
            hint = "; or set WATCHER_SMTP_USER and WATCHER_SMTP_PASSWORD for the old SMTP route"
        raise ValueError("missing email settings: " + ", ".join(missing) + hint)

    sender = (env.get("WATCHER_EMAIL_FROM") or user).strip()
    for label, value in (("From", sender), ("To", recipient)):
        if not EMAIL_RE.match(value):
            raise ValueError(f"invalid {label} email address: {value}")
    raw_port = legacy_port if route == "smtp" else ""
    raw_port = raw_port or str(default_port)
    try:
        port = int(raw_port)
    except ValueError as exc:
        raise ValueError(f"invalid WATCHER_SMTP_PORT: {raw_port}") from exc
    if not 1 <= port <= 65535:
        raise ValueError(f"invalid WATCHER_SMTP_PORT: {raw_port}")
    return {
        "route": route,
        "host": host,
        "port": port,
        "user": user,
        "password": password,
        "from": sender,
        "to": recipient,
    }


def send_email(config, subject, body):
    message = EmailMessage()
    message["From"] = config["from"]
    message["To"] = config["to"]
    message["Subject"] = subject
    message["Date"] = formatdate(localtime=False)
    domain = config["from"].rsplit("@", 1)[-1]
    message["Message-ID"] = make_msgid(domain=domain)
    message.set_content(body)

    context = ssl.create_default_context()
    if config["port"] == 465:
        with smtplib.SMTP_SSL(config["host"], config["port"], timeout=30,
                              context=context) as smtp:
            smtp.login(config["user"], config["password"])
            smtp.send_message(message)
    else:
        with smtplib.SMTP(config["host"], config["port"], timeout=30) as smtp:
            smtp.starttls(context=context)
            smtp.login(config["user"], config["password"])
            smtp.send_message(message)


# ---------------------------------------------------------------- run

def run_once(watchlist_path, state_path, send=False, to=None, refresh=False,
             now=None, env=None):
    now = core.aware(now)
    today = now.date().isoformat()
    try:
        rows = load_watchlist(watchlist_path)
    except (OSError, ValueError, csv.Error) as exc:
        print(f"redeem-watch: {exc}", file=sys.stderr)
        return 2

    offers, errors = collect_offers(now=now, force=refresh)
    for error in errors:
        print(f"redeem-watch: could not check {error}", file=sys.stderr)

    alerts = build_alerts(rows, offers)
    state = load_state(state_path)
    new_alerts = [a for a in alerts if a["key"] not in state["seen"]]

    if not new_alerts:
        print("No new claimables. No email sent.")
        return 1 if errors else 0

    if not send:
        subject, body = compose_email(new_alerts, errors, today)
        print(subject)
        print()
        print(body, end="")
        return 1 if errors else 0

    if state.get("last_sent_date") == today:
        print(f"Already sent an email today ({today} UTC); no email sent.")
        return 1 if errors else 0

    try:
        config = email_config(env=env, to=to)
    except ValueError as exc:
        print(f"redeem-watch: {exc}", file=sys.stderr)
        return 2

    subject, body = compose_email(new_alerts, errors, today)
    try:
        send_email(config, subject, body)
    except (OSError, smtplib.SMTPException) as exc:
        print(f"redeem-watch: email send failed: {type(exc).__name__}: {exc}",
              file=sys.stderr)
        return 2

    for alert in new_alerts:
        state["seen"][alert["key"]] = now.isoformat()
    state["last_sent_date"] = today
    save_state(state_path, state)
    print(f"Sent {len(new_alerts)} new item(s) to {config['to']}.")
    return 1 if errors else 0


def build_parser():
    ap = argparse.ArgumentParser(
        description="Redeem Watch: daily claimable-game watcher and email"
    )
    ap.add_argument("--list", dest="watchlist", required=True, metavar="CSV",
                    help="watch list CSV with title,store,url,code")
    ap.add_argument("--state", default=DEFAULT_STATE, metavar="PATH",
                    help="state file (default .redeem_watch_state.json)")
    ap.add_argument("--to", metavar="EMAIL",
                    help="recipient email (default WATCHER_EMAIL_TO)")
    ap.add_argument("--send", action="store_true",
                    help="send the email when there is something new (default: preview)")
    ap.add_argument("--refresh", action="store_true",
                    help="ignore cached store catalogs")
    return ap


def main(argv=None, now=None):
    args = build_parser().parse_args(argv)
    return run_once(
        args.watchlist, args.state, send=args.send, to=args.to,
        refresh=args.refresh, now=now,
    )


if __name__ == "__main__":
    sys.exit(main())
