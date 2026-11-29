#!/usr/bin/env python3
"""Off-rotation 100%-off Epic discounts, via the store's own GraphQL API.

The weekly freeGamesPromotions feed only lists the rotating giveaways. It
misses 100%-off store discounts that run on their own schedule. The case that
exposed this: Contractor: The Clean Up Part II, free until Dec 2 2026, which
never appears in the rotation feed.

Endpoint: https://store.epicgames.com/graphql, Catalog.searchStore. It is
undocumented but public and unauthenticated, and it answers plain urllib
requests today. It has returned 403s behind Cloudflare bot protection in the
past, so a failure here marks the deals section UNKNOWN instead of crashing
the run. The price field needs an explicit country argument, and productSlug
comes back null in search results, so deal links go to the store search page.

Query: category "games/edition/base", onSale true, count 100, paginated by
start. Filter locally: base game, discount price 0, original price above 0,
and an active promotional window covering now.
"""

import toolkit_core as core
from urllib.parse import urlencode

import datetime
import json
import os
import time
import urllib.error
import urllib.request

from watchlist import CACHE_DIR, CACHE_TTL, UA, parse_dt

GRAPHQL_URL = "https://store.epicgames.com/graphql"
# The endpoint caps a page at 40 elements no matter what count is asked for,
# so the scan advances by the batch actually returned, not by the request size.
PAGE_SIZE = 40

DEALS_QUERY = """query DealsSearch($count: Int, $country: String!, $locale: String, $sortBy: String, $sortDir: String, $start: Int) {
  Catalog {
    searchStore(count: $count, country: $country, locale: $locale, sortBy: $sortBy, sortDir: $sortDir, start: $start, category: "games/edition/base", onSale: true) {
      elements {
        title
        offerType
        price(country: $country) { totalPrice { discountPrice originalPrice } }
        promotions { promotionalOffers { promotionalOffers { startDate endDate } } }
      }
      paging { total count }
    }
  }
}"""


def _active_windows(element):
    """[(start, end), ...] for the element's current promotional offers."""
    out = []
    promos = (element or {}).get("promotions") or {}
    for group in promos.get("promotionalOffers") or []:
        for offer in (group or {}).get("promotionalOffers") or []:
            out.append((offer.get("startDate"), offer.get("endDate")))
    return out


def find_deals(elements, now=None):
    now = core.aware(now)
    deals, seen = [], set()
    for el in elements or []:
        if not isinstance(el, dict) or el.get("offerType") != "BASE_GAME":
            continue
        price = ((el.get("price") or {}).get("totalPrice") or {})
        discount, original = price.get("discountPrice"), price.get("originalPrice")
        if (
            isinstance(discount, bool) or discount != 0
            or isinstance(original, bool)
            or not isinstance(original, (int, float)) or original <= 0
        ):
            continue
        endings = []
        for start, end in _active_windows(el):
            s, e = parse_dt(start), parse_dt(end)
            if s and e and s <= now < e:
                endings.append(e)
        title = (el.get("title") or "").strip()
        if not endings or not title or title.casefold() in seen:
            continue
        seen.add(title.casefold())
        until = min(endings)
        deals.append({
            "title": title,
            "until": until.strftime("%Y-%m-%d %H:%M UTC"),
            "ends_at": until.isoformat(),
            "original_cents": original,
            "link": "https://store.epicgames.com/en-US/browse?" + urlencode({
                "q": title
            }),
        })
    return deals


def fetch_deals_page(start):
    """One page of on-sale base games from the GraphQL endpoint."""
    variables = {"count": PAGE_SIZE, "country": "US", "locale": "en-US",
                 "sortBy": "releaseDate", "sortDir": "DESC", "start": start}
    body = json.dumps({"query": DEALS_QUERY, "variables": variables}).encode("utf-8")
    req = urllib.request.Request(GRAPHQL_URL, data=body, headers={
        "Content-Type": "application/json", **UA})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as exc:
        raise RuntimeError("Epic GraphQL HTTP %s: %s"
                           % (exc.code, exc.read().decode("utf-8", "replace")[:200]))
    store = ((data or {}).get("data") or {}).get("Catalog", {}).get("searchStore")
    if store is None:
        raise RuntimeError("Epic GraphQL returned no searchStore: %s"
                           % json.dumps(data)[:300])
    return store.get("elements") or [], (store.get("paging") or {}).get("total") or 0


def scan_deals(now=None):
    now = core.aware(now)
    elements, start, total, seen = [], 0, None, set()
    for unused in range(1000):
        if total is not None and start >= total:
            break
        batch, total = fetch_deals_page(start)
        if not isinstance(total, int) or total < 0:
            raise ValueError("invalid Epic pagination total")
        if not batch:
            if start < total:
                raise ValueError("Epic pagination ended before its reported total")
            break
        fingerprint = json.dumps(batch, sort_keys=True)
        if fingerprint in seen:
            raise ValueError("Epic pagination repeated a page")
        seen.add(fingerprint)
        elements.extend(batch)
        start += len(batch)
        time.sleep(0.25)
    else:
        raise ValueError("Epic pagination limit reached")
    return find_deals(elements, now=now)


def load_deals(force=False, now=None):
    now = core.aware(now)
    cache = os.path.join(CACHE_DIR, "epic-deals.json")
    cached = None if force else core.read_cache(
        cache, CACHE_TTL,
        validate=lambda x: isinstance(x, list) and all(
            isinstance(i, dict) and isinstance(i.get("title"), str)
            and parse_dt(i.get("ends_at")) is not None for i in x
        ),
    )
    if cached:
        return [
            deal for deal in cached["data"]
            if parse_dt(deal["ends_at"]) > now
        ]
    deals = scan_deals(now=now)
    core.write_cache(cache, deals)
    return deals
