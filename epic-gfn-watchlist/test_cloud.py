#!/usr/bin/env python3
"""Offline tests for the multi-service free-games tool.

Every fixture is a literal and no test touches the network, so this runs in a
second and works with no credentials. Run with:

    python3 -m unittest -v test_cloud

Covered here, and not by test_toolkit.py:

  * the CloudBase list parser, which must pull game titles out of a WordPress
    page without also pulling section headings;
  * the Cloud Dosage gamelist parser, which reads slug-form game links;
  * the displaycatalog title lookup, which turns Game Pass product ids into
    titles without auth;
  * the Epic 100%-off deals filter, which must only fire on live base-game
    discounts and never on editions, add-ons or expired windows;
  * the bucketing, which decides whether a freebie is worth claiming, is
    already on a subscription, or is nowhere;
  * the cloud-PC rule, which is a rule rather than a lookup.
"""

import datetime
import os
import unittest
from unittest import mock

import cloud_watchlist
import clouds
import epic_deals


# A CloudBase list page, reduced: two game cards and one section heading that
# uses the same heading class but is not a game card.
CLOUDBASE_HTML = """
<div class="wp-block-kadence-advancedheading">All Luna Games</div>
<a href="https://cloudbase.gg/games/fallout-4/"><div
 class="kt-adv-heading20256_a5cbab-4b wp-block-kadence-advancedheading"
 data-kb-block="kb-adv-heading20256_a5cbab-4b">Fallout 4</div></a>
 <div class="wp-block-kadence-column kadence-column20256_a20024-63 game-loop-badge">
 <div class="kt-inside-inner-col"><style></style></div></div>
<a href="https://cloudbase.gg/games/control/"><div
 class="kt-adv-heading20256_a5cbab-4b wp-block-kadence-advancedheading"
 data-kb-block="kb-adv-heading20256_a5cbab-4b">Assassin&#8217;s Creed Valhalla</div></a>
 <div class="wp-block-kadence-column kadence-column20256_a20024-63 game-loop-badge">
 <div class="kt-inside-inner-col"><style></style></div></div>
"""

# A Cloud Dosage gamelist page, reduced: three game links and one nav link.
CLOUDBASE_DOSAGE_HTML = """
<a href="https://clouddosage.com/games/a-plague-tale-innocence/">
 <img alt="A Plague Tale: Innocence game banner" />
</a>
<a href="https://clouddosage.com/games/fallout-4/">
 <img alt="Fallout 4 game banner" />
</a>
<a href="https://clouddosage.com/gamelists/blacknut-games/">Blacknut games</a>
"""

DISPLAYCATALOG_JSON = {
    "Products": [
        {"ProductId": "9P8LR42PTRGJ",
         "LocalizedProperties": [{"ProductTitle": "33 Immortals"}]},
        {"ProductId": "9NNM7PKZN3JF",
         "LocalizedProperties": [{"ProductTitle": "9 Kings"}]},
        {"ProductId": "9NGLST31DG26",
         "LocalizedProperties": [{"ProductTitle": "A Game About Digging A Hole\u2122"}]},
        {"ProductId": "9XXXX", "LocalizedProperties": [{}]},
    ]
}


def deal_element(title="Contractor: The Clean Up Part II", offer="BASE_GAME",
                 discount=0, original=399,
                 start="2026-11-17T10:00:00.000Z", end="2026-12-02T10:00:00.000Z"):
    """A GraphQL searchStore element shaped the way the endpoint returns them."""
    return {
        "title": title,
        "offerType": offer,
        "price": {"totalPrice": {"discountPrice": discount,
                                 "originalPrice": original}},
        "promotions": {"promotionalOffers": [{"promotionalOffers": [
            {"startDate": start, "endDate": end}]}]},
    }


NOW = datetime.datetime(2026, 11, 27, 18, 0, tzinfo=datetime.timezone.utc)


class TestCloudbaseParser(unittest.TestCase):
    def test_game_cards_only(self):
        titles = clouds.extract_cloudbase_titles(CLOUDBASE_HTML)
        self.assertEqual(titles, ["Fallout 4", "Assassin\u2019s Creed Valhalla"])

    def test_section_heading_excluded(self):
        self.assertNotIn("All Luna Games", clouds.extract_cloudbase_titles(CLOUDBASE_HTML))

    def test_empty_page(self):
        self.assertEqual(clouds.extract_cloudbase_titles("<html></html>"), [])


class TestClouddosageParser(unittest.TestCase):
    def test_slugs_only(self):
        slugs = clouds.extract_clouddosage_slugs(CLOUDBASE_DOSAGE_HTML)
        self.assertEqual(slugs, ["a-plague-tale-innocence", "fallout-4"])

    def test_dedupes(self):
        html = CLOUDBASE_DOSAGE_HTML + CLOUDBASE_DOSAGE_HTML
        self.assertEqual(len(clouds.extract_clouddosage_slugs(html)), 2)


class TestDisplaycatalog(unittest.TestCase):
    def test_titles_by_id(self):
        parsed = clouds.parse_displaycatalog(DISPLAYCATALOG_JSON)
        self.assertEqual(parsed["9P8LR42PTRGJ"], "33 Immortals")
        self.assertEqual(parsed["9NNM7PKZN3JF"], "9 Kings")

    def test_trademark_stripped_by_slugify(self):
        parsed = clouds.parse_displaycatalog(DISPLAYCATALOG_JSON)
        slugs = {clouds.slugify(t) for t in parsed.values()}
        self.assertIn("a-game-about-digging-a-hole", slugs)

    def test_empty_properties_skipped(self):
        self.assertNotIn("9XXXX", clouds.parse_displaycatalog(DISPLAYCATALOG_JSON))


class TestDealsFilter(unittest.TestCase):
    def test_live_free_base_game(self):
        deals = epic_deals.find_deals([deal_element()], now=NOW)
        self.assertEqual(len(deals), 1)
        self.assertEqual(deals[0]["title"], "Contractor: The Clean Up Part II")
        self.assertEqual(deals[0]["original_cents"], 399)
        self.assertTrue(deals[0]["until"].startswith("2026-12-02"))

    def test_paid_discount_ignored(self):
        # Contractor Part 1 is 40% off, not free.
        el = deal_element(title="Contractor: The Clean Up", discount=239)
        self.assertEqual(epic_deals.find_deals([el], now=NOW), [])

    def test_edition_and_addon_ignored(self):
        edition = deal_element(title="Contractor: The Clean Up Part II Ultimate Edition",
                               offer="EDITION")
        addon = deal_element(title="Contractors Pack (Weapon Skins)", offer="ADD_ON",
                             original=799)
        self.assertEqual(epic_deals.find_deals([edition, addon], now=NOW), [])

    def test_expired_window_ignored(self):
        el = deal_element(end="2026-11-20T10:00:00.000Z")
        self.assertEqual(epic_deals.find_deals([el], now=NOW), [])

    def test_upcoming_window_ignored(self):
        el = deal_element(start="2026-12-05T10:00:00.000Z",
                          end="2026-12-12T10:00:00.000Z")
        self.assertEqual(epic_deals.find_deals([el], now=NOW), [])

    def test_permanently_free_ignored(self):
        # Base price zero is a free-to-keep title, not a 100%-off discount.
        el = deal_element(original=0)
        self.assertEqual(epic_deals.find_deals([el], now=NOW), [])

    def test_scan_advances_by_batch_returned(self):
        # The endpoint caps a page at 40 no matter what count is asked for.
        # Advancing by the requested count would silently skip titles.
        pages = {
            0: ([deal_element(title="Game %d" % i) for i in range(40)], 100),
            40: ([deal_element(title="Game %d" % i) for i in range(40, 80)], 100),
            80: ([deal_element(title="Game %d" % i) for i in range(80, 100)], 100),
        }
        seen_starts = []

        def fake_fetch(start):
            seen_starts.append(start)
            return pages[start]

        real_fetch = epic_deals.fetch_deals_page
        epic_deals.fetch_deals_page = fake_fetch
        try:
            deals = epic_deals.scan_deals(now=NOW)
        finally:
            epic_deals.fetch_deals_page = real_fetch
        self.assertEqual(seen_starts, [0, 40, 80])
        self.assertEqual(len(deals), 100)


class TestMembership(unittest.TestCase):
    def test_listed_title_matches(self):
        slugs = {"fallout-4", "control"}
        meta = {"error": None}
        result = clouds.check_membership("luna", "Fallout 4", slugs, meta, "Epic")
        self.assertEqual(result["status"], "listed")

    def test_missing_title_not_listed(self):
        result = clouds.check_membership("luna", "Bread and Fred", {"fallout-4"},
                                         {"error": None}, "Epic")
        self.assertEqual(result["status"], "not-listed")

    def test_failed_catalog_is_unknown(self):
        result = clouds.check_membership("luna", "Fallout 4", set(),
                                         {"error": "HTTPError: 403"}, "Epic")
        self.assertEqual(result["status"], "unknown")

    def test_gog_never_counts_for_boosteroid(self):
        # Boosteroid does not carry GOG games, so a GOG claim can't unlock it.
        result = clouds.check_membership("boosteroid", "Fallout 4", {"fallout-4"},
                                         {"error": None}, "GOG")
        self.assertEqual(result["status"], "n/a")

    def test_epic_boosteroid_is_unverified_without_store_evidence(self):
        # Listed on Boosteroid is not proof the Epic version works.
        result = clouds.check_membership("boosteroid", "Fallout 4", {"fallout-4"},
                                         {"error": None}, "Epic")
        self.assertEqual(result["status"], "unverified")

    def test_boosteroid_verified_when_store_confirmed(self):
        meta = {"error": None, "store_versions": {"fallout-4": ["Epic"]}}
        result = clouds.check_membership("boosteroid", "Fallout 4", {"fallout-4"},
                                         meta, "Epic")
        self.assertEqual(result["status"], "verified-playable")


class TestDealDedupe(unittest.TestCase):
    def test_rotation_copy_wins(self):
        deals = [
            {"title": "Bread and Fred"},
            {"title": "Contractor: The Clean Up Part II"},
        ]
        kept = cloud_watchlist.dedupe_deals(deals, ["Bread and Fred"])
        self.assertEqual([d["title"] for d in kept],
                         ["Contractor: The Clean Up Part II"])

    def test_nothing_dropped_when_no_overlap(self):
        deals = [{"title": "Contractor: The Clean Up Part II"}]
        self.assertEqual(len(cloud_watchlist.dedupe_deals(
            deals, ["Firestone – Idle Clicker Online RPG"])), 1)


class TestCloudPC(unittest.TestCase):
    def test_cloud_pc_is_conditional_not_confirmed(self):
        self.assertEqual(clouds.cloudpc_result("Epic")["status"], "conditional")
        self.assertEqual(clouds.cloudpc_result("GOG")["status"], "conditional")

    def test_note_names_the_catch(self):
        self.assertIn("anti-cheat", clouds.cloudpc_result("Epic")["note"])


def services(**overrides):
    base = {"luna": {"status": "not-listed"},
            "xbox": {"status": "not-listed"},
            "boosteroid": {"status": "not-listed"},
            "blacknut": {"status": "not-listed"}}
    base.update(overrides)
    return base


class TestBuckets(unittest.TestCase):
    def test_owned_beats_everything(self):
        self.assertEqual(
            clouds.bucket_for("CLAIM", "Free tier",
                              services(luna={"status": "listed"}),
                              owned=True, have={"gfn-free"}),
            "ALREADY YOURS")

    def test_gfn_free_tier_claim_now(self):
        self.assertEqual(
            clouds.bucket_for("CLAIM", "Free tier", services(),
                              owned=False, have={"gfn-free"}),
            "CLAIM NOW")

    def test_gfn_premium_tier_worth_claiming(self):
        self.assertEqual(
            clouds.bucket_for("CLAIM", "Premium required", services(),
                              owned=False, have={"gfn-free"}),
            "WORTH CLAIMING")

    def test_gfn_premium_claim_now_when_you_have_it(self):
        self.assertEqual(
            clouds.bucket_for("CLAIM", "Premium required", services(),
                              owned=False, have={"gfn-premium"}),
            "CLAIM NOW")

    def test_boosteroid_listed_alone_is_nowhere(self):
        # "Listed" without store evidence is not a confirmed option.
        self.assertEqual(
            clouds.bucket_for("SKIP", "-", services(boosteroid={"status": "listed"}),
                              owned=False, have={"gfn-free"}),
            "NOWHERE")

    def test_boosteroid_verified_worth_claiming(self):
        self.assertEqual(
            clouds.bucket_for("SKIP", "-",
                              services(boosteroid={"status": "verified-playable"}),
                              owned=False, have={"gfn-free"}),
            "WORTH CLAIMING")

    def test_boosteroid_claim_now_when_you_have_it(self):
        self.assertEqual(
            clouds.bucket_for("SKIP", "-",
                              services(boosteroid={"status": "verified-playable"}),
                              owned=False, have={"boosteroid"}),
            "CLAIM NOW")

    def test_on_luna_is_a_subscription_not_a_claim(self):
        self.assertEqual(
            clouds.bucket_for("SKIP", "-", services(luna={"status": "listed"}),
                              owned=False, have={"gfn-free"}),
            "ON A SUBSCRIPTION")

    def test_nowhere_when_nothing_lists_it(self):
        self.assertEqual(
            clouds.bucket_for("SKIP", "-", services(),
                              owned=False, have={"gfn-free"}),
            "NOWHERE")

    def test_unknown_services_need_support_check(self):
        # A failed catalog must never produce a claim or a clean absence.
        self.assertEqual(
            clouds.bucket_for("SKIP", "-",
                              services(luna={"status": "unknown"},
                                       boosteroid={"status": "unknown"}),
                              owned=False, have={"gfn-free"}),
            "CHECK SUPPORT")

    def test_premium_grants_free_tier_claim_now(self):
        self.assertEqual(
            clouds.bucket_for("CLAIM", "Free tier", services(),
                              owned=False, have={"gfn-premium"}),
            "CLAIM NOW")

    def test_xbox_unverified_needs_support_check(self):
        # PC Game Pass listing does not establish cloud streaming.
        self.assertEqual(
            clouds.bucket_for("SKIP", "-",
                              services(xbox={"status": "unverified"}),
                              owned=False, have={"gfn-free"}),
            "CHECK SUPPORT")



class TestBlacknutPagination(unittest.TestCase):
    """An out-of-range offset now answers 400, not 404, and ends the list."""

    @staticmethod
    def fake_pages(end_offset, per_page=60):
        import urllib.error

        def fetch(url, timeout=30):
            offset = int(url.rsplit("offset=", 1)[1])
            if offset >= end_offset:
                raise urllib.error.HTTPError(url, 400, "Bad Request", None, None)
            return "".join(
                f'<a href="https://clouddosage.com/games/g-{offset + i}/">x</a>'
                for i in range(per_page)
            )
        return fetch

    def test_out_of_range_400_ends_the_list(self):
        with mock.patch.object(clouds, "fetch", self.fake_pages(540)), \
             mock.patch.object(clouds.time, "sleep"), \
             mock.patch.object(clouds, "_save_cached"):
            slugs, meta = clouds.load_blacknut(force=True)
        self.assertEqual(len(slugs), 540)
        self.assertIsNone(meta["error"])

    def test_first_page_400_is_still_an_error(self):
        import urllib.error
        with mock.patch.object(clouds, "fetch", self.fake_pages(0)), \
             mock.patch.object(clouds.time, "sleep"), \
             mock.patch.object(clouds, "_save_cached"):
            with self.assertRaises(urllib.error.HTTPError):
                clouds.load_blacknut(force=True)


class TestCloudbasePagination(unittest.TestCase):
    """cloudbase.gg can list one game more than once across pages."""

    @staticmethod
    def fake_pages(pages):
        import urllib.error

        def fetch(url, timeout=30):
            if url.endswith("/boosteroid-games/"):
                page = 1
            else:
                page = int(url.rsplit("/page/", 1)[1].strip("/"))
            if page not in pages:
                raise urllib.error.HTTPError(url, 404, "Not Found", None, None)
            return "".join(
                '<a href="https://cloudbase.gg/g/x/">'
                f'<div class="kt-adv-heading x">{title}</div></a>'
                '<div class="game-loop-badge"></div>'
                for title in pages[page]
            )
        return fetch

    def test_repeated_tail_page_is_not_an_error(self):
        # Seen live: the last page lists titles already seen on an earlier
        # page. That is a duplicate tail, not stuck pagination.
        first = ["Game %d" % i for i in range(60)]
        pages = {1: first, 2: ["Game 0", "Game 1"]}
        with mock.patch.object(clouds, "fetch", self.fake_pages(pages)), \
             mock.patch.object(clouds.time, "sleep"):
            slugs = clouds.load_cloudbase_list(
                "https://cloudbase.gg/boosteroid-games/", 50
            )
        self.assertEqual(len(slugs), 60)

    def test_identical_page_is_still_stuck(self):
        # A page that repeats the previous page exactly means the site is
        # ignoring the page number and the scan must not trust the list.
        first = ["Game %d" % i for i in range(60)]
        pages = {1: first, 2: first}
        with mock.patch.object(clouds, "fetch", self.fake_pages(pages)), \
             mock.patch.object(clouds.time, "sleep"):
            with self.assertRaises(ValueError):
                clouds.load_cloudbase_list(
                    "https://cloudbase.gg/boosteroid-games/", 50
                )


class TestEmptySelection(unittest.TestCase):
    def test_no_services_selected_loads_nothing(self):
        self.assertEqual(clouds.load_all(services=[]), {})


class TestNoOwnedLibrary(unittest.TestCase):
    """No library loaded means None, and that must not break the run."""

    ITEM = {"title": "Skull and Bones Deluxe Edition", "until": "2026-12-17",
            "epic_slug": "skull-and-bones--deluxe-edition"}

    def collect(self, services=cloud_watchlist.ALL_SERVICES):
        with mock.patch.object(cloud_watchlist.epic, "fetch_json",
                               return_value={}), \
             mock.patch.object(cloud_watchlist.epic, "parse_epic",
                               return_value=([self.ITEM], [])), \
             mock.patch.object(cloud_watchlist.epic, "load_catalog",
                               return_value=set()), \
             mock.patch.object(cloud_watchlist.core, "load_ownership",
                               return_value=({"Epic": None, "GOG": None}, 0)), \
             mock.patch.object(cloud_watchlist.epic_deals, "load_deals",
                               return_value=[]), \
             mock.patch.object(cloud_watchlist.gog, "load_free",
                               return_value=[]), \
             mock.patch.object(cloud_watchlist.clouds, "load_all",
                               return_value={}):
            return cloud_watchlist.collect(services=services)

    def test_default_run_without_owned_library(self):
        rows, failures, meta, count = self.collect()
        self.assertEqual(len(rows), 1)
        self.assertFalse(rows[0]["owned"])
        self.assertFalse(rows[0]["owned_elsewhere"])
        self.assertEqual(count, 0)

    def test_run_without_gfn_selected(self):
        # This branch builds the owned flag itself, so it needs the guard too.
        rows, failures, meta, count = self.collect(services=("luna",))
        self.assertEqual(len(rows), 1)
        self.assertFalse(rows[0]["owned"])
        self.assertFalse(rows[0]["owned_elsewhere"])


class TestUpcoming(unittest.TestCase):
    def test_upcoming_never_lands_in_claim_now(self):
        upcoming = {"title": "Eternal Threads", "from": "2026-12-10",
                    "to": "2027-01-07",
                    "epic_slug": "0123456789abcdef0123456789abcdef"}
        claim = {"verdict": "CLAIM",
                 "why": "new to you on Epic; streams on GFN via Epic",
                 "tier": "Free tier", "stores": ["Epic"], "owned": False}
        with mock.patch.object(cloud_watchlist.epic, "fetch_json",
                               return_value={}), \
             mock.patch.object(cloud_watchlist.epic, "parse_epic",
                               return_value=([], [upcoming])), \
             mock.patch.object(cloud_watchlist.epic, "load_catalog",
                               return_value=set()), \
             mock.patch.object(cloud_watchlist.core, "evaluate_store",
                               return_value=dict(claim)), \
             mock.patch.object(cloud_watchlist.core, "load_ownership",
                               return_value=({"Epic": set(), "GOG": set()}, 0)), \
             mock.patch.object(cloud_watchlist.epic_deals, "load_deals",
                               return_value=[]), \
             mock.patch.object(cloud_watchlist.gog, "load_free",
                               return_value=[]), \
             mock.patch.object(cloud_watchlist.clouds, "load_all",
                               return_value={}):
            rows, failures, meta, count = cloud_watchlist.collect()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["phase"], "later")
        self.assertEqual(rows[0]["bucket"], "UPCOMING")


class TestWeeklyCloudSchedule(unittest.TestCase):
    """The repo schedule has a Monday 08:15 Central cloud run."""

    HERE = os.path.dirname(os.path.abspath(__file__))

    def read(self, name):
        with open(os.path.join(self.HERE, name)) as fh:
            return fh.read()

    def test_monday_0815_slot_declared(self):
        text = self.read("install_cron.sh")
        self.assertIn('CLOUD_HOURMIN="15 8"', text)
        self.assertIn("* * 1", text)
        self.assertIn("CLOUD_RUN=\"$DIR/run_weekly_cloud.sh\"", text)
        self.assertRegex(text, r"%s \* \* 1 cd %s && %s")

    def test_cloud_runner_uses_if_due(self):
        text = self.read("run_weekly_cloud.sh")
        self.assertIn('DUE="--if-due"', text)
        self.assertIn('"$PY" weekly_cloud.py $DUE $EXTRA', text)


if __name__ == "__main__":
    unittest.main()
