#!/usr/bin/env python3
"""Cloud gaming services: where a free PC game can actually be played.

A free claim is only worth the click if you can play the game. This module
checks a title against every cloud service the tool can load real data for,
and marks the rest UNKNOWN rather than guessing.

Two kinds of service:

  store services      you bring a game you own on a store (Epic, Steam, GOG):
                      GeForce NOW, Boosteroid. The per-game question is which
                      store version works, and for GFN which tier it needs.
  subscription catalogs  the game is included in the subscription; no store
                      claim is involved: Amazon Luna, Xbox Cloud Gaming,
                      Blacknut.
  cloud PCs           Shadow, airgpu, CloudDeck: a full Windows/Linux PC in
                      the cloud. Any game you own works (a few anti-cheat
                      titles block VMs), so there is no catalog to load.

Data sources, all public, no auth, stdlib only:

  gfn        gfndb.info sitemap + per-game pages (stores, tier, verified).
             Loaded by watchlist.load_catalog / game_detail.
  luna       cloudbase.gg/luna-games/ list pages (titles, paginated).
  xbox       catalog.gamepass.com sigls v2 (PC Game Pass ids) + the public
             displaycatalog lookup for titles. Game Pass list only: it is
             NOT the full "stream your own games" xCloud list, and cloud
             play needs Game Pass Ultimate.
  boosteroid cloudbase.gg/boosteroid-games/ list pages (titles, paginated).
  blacknut   clouddosage.com gamelist pages (titles, offset-paginated).

Every loader caches to .cache/ for 12h and fails soft: a service that cannot
be loaded is reported UNKNOWN for the run, and the digest says so.
"""

import toolkit_core as core

import html
import json
import os
import re
import time
import urllib.error
import urllib.request

from watchlist import CACHE_DIR, CACHE_TTL, UA, fetch, match, slugify

# ---------------------------------------------------------------- service info

# kind: "store" (bring your own copy on a store), "subscription" (the game is
# in the catalog; no claim involved), "cloudpc" (a full PC, no catalog).
# stores: which claiming stores the service can use. Only Epic and GOG are
# relevant here; Boosteroid does not carry GOG, so a GOG claim never unlocks
# Boosteroid play.
SERVICE_INFO = {
    "gfn": {
        "name": "GeForce NOW",
        "kind": "store",
        "cost": "free tier (1080p60, 1h sessions) or Premium",
        "source": "gfndb.info",
        "stores": ("Epic", "GOG", "Steam"),
    },
    "luna": {
        "name": "Amazon Luna",
        "kind": "subscription",
        "cost": "Luna Standard is included with Prime; Premium is extra",
        "source": "cloudbase.gg/luna-games/",
        "stores": (),
    },
    "xbox": {
        "name": "Xbox Cloud Gaming",
        "kind": "subscription",
        "cost": "needs Game Pass Ultimate for cloud streaming",
        "source": "catalog.gamepass.com (Game Pass list only)",
        "stores": (),
    },
    "boosteroid": {
        "name": "Boosteroid",
        "kind": "store",
        "cost": "paid, per-hour / per-month plans",
        "source": "cloudbase.gg/boosteroid-games/",
        "stores": ("Epic", "Steam"),
    },
    "blacknut": {
        "name": "Blacknut",
        "kind": "subscription",
        "cost": "paid subscription",
        "source": "clouddosage.com gamelists",
        "stores": (),
    },
    "cloudpc": {
        "name": "Cloud PC (Shadow / airgpu / CloudDeck)",
        "kind": "cloudpc",
        "cost": "paid, per-hour / per-month",
        "source": "rule, no catalog",
        "stores": ("Epic", "GOG", "Steam"),
    },
}

# Services whose loader is a paginated HTML list; the sanity floor is the
# number of titles a successful load should return at minimum. A parse that
# comes back below it means the page layout changed, and the service is
# reported UNKNOWN rather than trusted with a partial list.
MIN_TITLES = {"luna": 50, "boosteroid": 1000, "blacknut": 500, "xbox": 200}

PAGE_DELAY = 0.25  # be polite to the aggregators between pages


# ---------------------------------------------------------------- pure parsers

# CloudBase game cards: the title sits in a Kadence heading div inside the
# card link, immediately followed by the badge column. Section headings on
# the same page use the same heading class but are not inside a card link
# followed by a badge, so the two anchors keep them out.
CLOUDBASE_TITLE_RE = re.compile(
    r'<div\s+class="kt-adv-heading[^"]*"[^>]*>([^<]{2,80})</div>\s*</a>\s*'
    r'<div[^>]*game-loop-badge', re.S)


def extract_cloudbase_titles(html_text):
    """Titles from a CloudBase service list page. Pure, testable offline."""
    return [html.unescape(t).strip()
            for t in CLOUDBASE_TITLE_RE.findall(html_text)]


# Cloud Dosage game links are already slug-form: /games/a-plague-tale-innocence/
CLOUDBASE_GAMES_RE = re.compile(
    r'href="https://clouddosage\.com/games/([^"/]+)/"')


def extract_clouddosage_slugs(html_text):
    """Game slugs from a Cloud Dosage gamelist page. Pure, testable offline."""
    return sorted(set(CLOUDBASE_GAMES_RE.findall(html_text)))


def parse_displaycatalog(data):
    """{product id: title} from a displaycatalog v7 products response."""
    out = {}
    for product in (data or {}).get("Products") or []:
        props = (product.get("LocalizedProperties") or [{}])[0]
        title = (props.get("ProductTitle") or "").strip()
        pid = product.get("ProductId")
        if title and pid:
            out[pid] = title
    return out


# ---------------------------------------------------------------- loaders

def _cache_path(name):
    os.makedirs(CACHE_DIR, exist_ok=True)
    return os.path.join(CACHE_DIR, name)


def _load_cached(name):
    payload = core.read_cache(
        _cache_path(name), CACHE_TTL, validate=core.string_list
    )
    return None if payload is None else payload["data"]


def _save_cached(name, slugs):
    core.write_cache(_cache_path(name), sorted(slugs))


def _meta(source, slugs, error=None):
    paths = {
        "cloudbase.gg/luna-games/": "luna-slugs.json",
        "cloudbase.gg/boosteroid-games/": "boosteroid-slugs.json",
        "clouddosage.com gamelists": "blacknut-slugs.json",
        "catalog.gamepass.com (Game Pass list)": "xbox-slugs.json",
    }
    record = None
    if not error and source in paths:
        record = core.read_cache(
            _cache_path(paths[source]), CACHE_TTL, validate=core.string_list
        )
    fetched = (
        core.dt.datetime.fromtimestamp(record["fetched_at"], core.UTC).isoformat()
        if record else None
    )
    return {
        "source": source, "count": len(slugs), "fetched": fetched,
        "error": error, "complete": error is None,
    }


def load_cloudbase_list(base_url, min_expected):
    slugs = set()
    previous = set()
    for page in range(1, 101):
        url = base_url if page == 1 else f"{base_url}page/{page}/"
        try:
            titles = extract_cloudbase_titles(fetch(url, timeout=30))
        except urllib.error.HTTPError as exc:
            if page > 1 and exc.code == 404:
                break
            raise
        if not titles:
            break
        batch = {slugify(title) for title in titles} - {""}
        # cloudbase.gg lists some games more than once across pages (seen
        # live: 1832 cards, 1800 unique titles, with the last page repeating
        # earlier titles). A page identical to the previous one still means
        # the site is ignoring the page number, so that stays an error.
        if batch and batch == previous:
            raise ValueError("CloudBase pagination repeated a page")
        slugs.update(batch)
        previous = batch
        time.sleep(PAGE_DELAY)
    else:
        raise ValueError("CloudBase pagination limit reached")
    if len(slugs) < min_expected:
        raise ValueError(
            f"only {len(slugs)} titles parsed; expected >= {min_expected}"
        )
    return slugs


def load_luna(force=False):
    """Amazon Luna catalog slugs, via cloudbase.gg."""
    if not force:
        cached = _load_cached("luna-slugs.json")
        if cached is not None:
            return set(cached), _meta("cloudbase.gg/luna-games/", cached)
    slugs = load_cloudbase_list("https://cloudbase.gg/luna-games/",
                                MIN_TITLES["luna"])
    _save_cached("luna-slugs.json", slugs)
    return slugs, _meta("cloudbase.gg/luna-games/", slugs)


def load_boosteroid(force=False):
    """Boosteroid catalog slugs, via cloudbase.gg."""
    if not force:
        cached = _load_cached("boosteroid-slugs.json")
        if cached is not None:
            return set(cached), _meta("cloudbase.gg/boosteroid-games/", cached)
    slugs = load_cloudbase_list("https://cloudbase.gg/boosteroid-games/",
                                MIN_TITLES["boosteroid"])
    _save_cached("boosteroid-slugs.json", slugs)
    return slugs, _meta("cloudbase.gg/boosteroid-games/", slugs)


def load_blacknut(force=False):
    if not force:
        cached = _load_cached("blacknut-slugs.json")
        if cached is not None:
            return set(cached), _meta("clouddosage.com gamelists", cached)
    slugs = set()
    for offset in range(0, 60 * 40, 60):
        url = (
            "https://clouddosage.com/gamelists/blacknut-games/"
            f"?sortby=title&sortorder=asc&offset={offset}"
        )
        try:
            batch = set(extract_clouddosage_slugs(fetch(url, timeout=30)))
        except urllib.error.HTTPError as exc:
            # Past the last page the site answers 400 (it used to answer 404).
            # A failure on the first page is still a real failure.
            if offset and exc.code in (400, 404):
                break
            raise
        if not batch:
            break
        if not batch - slugs:
            raise ValueError("Blacknut pagination repeated a page")
        slugs.update(batch)
        time.sleep(PAGE_DELAY)
    else:
        raise ValueError("Blacknut pagination limit reached")
    if len(slugs) < MIN_TITLES["blacknut"]:
        raise ValueError("Blacknut catalog is unexpectedly short")
    _save_cached("blacknut-slugs.json", slugs)
    return slugs, _meta("clouddosage.com gamelists", slugs)


SIGLS_PC_GAMES = "fdd9e2a7-0fee-49f6-ad69-4354098401ff"
SIGLS_URL = ("https://catalog.gamepass.com/sigls/v2"
             "?id=%s&language=en-us&market=US" % SIGLS_PC_GAMES)
DISPLAYCATALOG_URL = ("https://displaycatalog.mp.microsoft.com/v7.0/products"
                      "?bigIds=%s&market=US&languages=en-us")
DISPLAY_BATCH = 50


def load_xbox(force=False):
    """Xbox Cloud Gaming, Game Pass subset: PC Game Pass ids -> titles -> slugs.

    The sigls endpoint returns product ids only; displaycatalog resolves them
    to titles, no auth. This is the Game Pass list, not the full "stream your
    own games" xCloud list, and cloud play needs Game Pass Ultimate.
    """
    if not force:
        cached = _load_cached("xbox-slugs.json")
        if cached is not None:
            return set(cached), _meta("catalog.gamepass.com (Game Pass list)", cached)
    from watchlist import fetch_json  # local import, avoids a cycle at import
    entries = fetch_json(SIGLS_URL, timeout=30)
    ids = [e["id"] for e in entries if isinstance(e, dict) and e.get("id")]
    slugs, failed = set(), 0
    for i in range(0, len(ids), DISPLAY_BATCH):
        batch = ids[i:i + DISPLAY_BATCH]
        try:
            data = fetch_json(DISPLAYCATALOG_URL % ",".join(batch), timeout=30)
            slugs.update(slugify(t) for t in parse_displaycatalog(data).values())
        except Exception:  # noqa: BLE001 - one bad batch must not kill the list
            failed += 1
        time.sleep(PAGE_DELAY)
    if len(slugs) < MIN_TITLES["xbox"]:
        raise ValueError("only %d titles resolved (expected >= %d)" % (len(slugs), MIN_TITLES["xbox"]))
    if failed:
        # The list is usable but short; say so instead of silently trusting it.
        raise ValueError("%d of %d displaycatalog batches failed; "
                         "list is partial" % (failed, (len(ids) + DISPLAY_BATCH - 1) // DISPLAY_BATCH))
    _save_cached("xbox-slugs.json", slugs)
    return slugs, _meta("catalog.gamepass.com (Game Pass list)", slugs)


LOADERS = {
    "luna": load_luna,
    "boosteroid": load_boosteroid,
    "blacknut": load_blacknut,
    "xbox": load_xbox,
}


def load_all(services=None, force=False):
    """{service: (slugs, meta)} for every service except GFN and cloud PC.

    GFN comes from watchlist.load_catalog + game_detail, and a cloud PC needs
    no catalog. A loader that fails leaves its service with an empty set and
    an error in meta, so the digest can mark it UNKNOWN.
    """
    out = {}
    for service, loader in LOADERS.items():
        if services is not None and service not in services:
            continue
        try:
            out[service] = loader(force=force)
        except Exception as exc:  # noqa: BLE001
            out[service] = (set(), _meta(SERVICE_INFO[service]["source"], set(),
                                         error="%s: %s" % (type(exc).__name__, exc)))
    return out


# ---------------------------------------------------------------- per-game check

def check_membership(service, title, slugs, meta, claiming_store):
    info = SERVICE_INFO[service]
    result = {"service": service, "status": "unknown", "note": ""}
    if info["kind"] == "store" and claiming_store not in info["stores"]:
        result.update(
            status="n/a",
            note=f"{info['name']} cannot use a {claiming_store} entitlement",
        )
        return result
    if meta.get("error"):
        result["note"] = f"catalog unavailable: {meta['error']}"
        return result
    slug = match(title, slugs)
    if not slug:
        result["status"] = "not-listed"
        return result
    if service == "boosteroid":
        # A provider can later populate this with per-title evidence.
        versions = (meta.get("store_versions") or {}).get(slug, ())
        confirmed = claiming_store in versions
        result.update(
            status="verified-playable" if confirmed else "unverified",
            note=(
                f"confirmed on Boosteroid via {claiming_store}"
                if confirmed else
                f"title is listed on Boosteroid; the {claiming_store} "
                "version has not been verified"
            ),
        )
    elif service == "xbox":
        confirmed = slug in set(meta.get("cloud_verified_slugs") or ())
        result.update(
            status="listed" if confirmed else "unverified",
            note=(
                "cloud support verified; check your subscription entitlement"
                if confirmed else
                "listed in PC Game Pass; this does not establish Xbox "
                "Cloud Gaming availability"
            ),
        )
    else:
        result.update(
            status="listed",
            note=f"in the {info['name']} catalog; check your plan and region",
        )
    return result


def cloudpc_result(claiming_store):
    return {
        "service": "cloudpc", "status": "conditional",
        "note": (
            f"a compatible cloud PC may run your {claiming_store} copy; "
            "verify OS, hardware, launcher and anti-cheat/VM support"
        ),
    }


# ---------------------------------------------------------------- buckets

# The claim only matters for store services (GFN, Boosteroid) and cloud PCs:
# on a subscription service the game is already there, claim or no claim.
BUCKET_ORDER = ("CLAIM NOW", "WORTH CLAIMING", "ON A SUBSCRIPTION",
                "ALREADY YOURS", "CHECK SUPPORT", "UPCOMING", "NOWHERE")


def bucket_for(gfn_verdict, gfn_tier, services, owned, have):
    have = set(have)
    if owned:
        return "ALREADY YOURS"
    if gfn_verdict == "CLAIM":
        if gfn_tier == "Free tier":
            return (
                "CLAIM NOW"
                if have & {"gfn-free", "gfn-premium"}
                else "WORTH CLAIMING"
            )
        if gfn_tier == "Premium required":
            return (
                "CLAIM NOW" if "gfn-premium" in have
                else "WORTH CLAIMING"
            )
        return "CHECK SUPPORT"
    boosteroid = services.get("boosteroid", {})
    if boosteroid.get("status") == "verified-playable":
        return "CLAIM NOW" if "boosteroid" in have else "WORTH CLAIMING"
    if any(
        services.get(service, {}).get("status") == "listed"
        for service in ("luna", "xbox", "blacknut")
    ):
        return "ON A SUBSCRIPTION"
    uncertain = {"unknown", "unverified"}
    if (
        gfn_verdict == "UNKNOWN"
        or any(result.get("status") in uncertain for result in services.values())
        or (
            "cloudpc" in have
            and services.get("cloudpc", {}).get("status") == "conditional"
        )
    ):
        return "CHECK SUPPORT"
    return "NOWHERE"
for _info in SERVICE_INFO.values():
    _info["cost"] = "check the provider's current plans and regional availability"
