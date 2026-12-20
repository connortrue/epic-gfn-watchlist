#!/usr/bin/env python3
"""Offline tests for the GFN freebie toolkit.

Every fixture is a literal and no test touches the network, so this runs in a
second and works with no credentials. Run with:

    python3 -m unittest -v test_toolkit

Three things are covered that manual runs cannot reach:

  * the GOG giveaway branch, which only fires while a 100%-off promotion is
    live -- so in practice it had never executed;
  * slug matching, which once produced false positives by substring matching
    ("SOLAS 128" -> "2", "Dungeon Drafters" -> "raft");
  * store parsing, including NVIDIA Bundle titles that used to look store-less;
  * the cron path, so a missed Thursday still produces exactly one digest.
"""

import datetime
import os
import shutil
import tempfile
import unittest
from unittest import mock

import gog_watchlist as gog
import watchlist as epic
import parse_receipts
import toolkit_core as core
import weekly


def gog_product(title="Some Game", slug="some_game", base="0.00", final="0.00",
                link="https://www.gog.com/en/game/some_game"):
    """A product shaped the way catalog.gog.com/v1/catalog returns them."""
    return {
        "title": title,
        "slug": slug,
        "storeLink": link,
        "price": {
            "baseMoney": {"amount": base, "currency": "USD"},
            "finalMoney": {"amount": final, "currency": "USD"},
        },
    }


# Tag-stripped GFN pages, trimmed to the block parse_game_detail reads.
GFN_NVIDIA_BUNDLE = """\
Blind Fate: Edo no Yami - Dojo
Available
Membership Free tier
Last verified 3 Nov 2026
NVIDIA Bundle \u00b7 101XP.Com Open store
"""

GFN_STEAM_ONLY = """\
Crusader Kings II
Available
Membership Free tier
Last verified 2 Nov 2026
Steam \u00b7 Paradox Interactive AB Open store
"""

GFN_MULTI_STORE = """\
The Witcher 3: Wild Hunt
Available
Membership Free tier
Last verified 3 Nov 2026
Battle.net \u00b7 CD PROJEKT RED Open store
Epic Games \u00b7 CD PROJEKT RED Open store
GOG \u00b7 CD PROJEKT RED Open store
Steam \u00b7 CD PROJEKT RED Open store
Xbox \u00b7 CD PROJEKT RED Open store
"""

GFN_UNAVAILABLE = """\
Some Old Game
Unavailable
Membership Premium required
"""


class SlugMatching(unittest.TestCase):
    """Guards against the substring matching that caused false positives."""

    def test_substring_is_not_a_match(self):
        self.assertIsNone(epic.match("SOLAS 128", {"2"}))
        self.assertIsNone(epic.match("Dungeon Drafters", {"raft"}))
        self.assertIsNone(epic.match("2", {"solas-128"}))

    def test_exact_match(self):
        self.assertEqual(
            epic.match("The Witcher 3: Wild Hunt", {"the-witcher-3-wild-hunt"}),
            "the-witcher-3-wild-hunt",
        )

    def test_apostrophe_forms_are_both_tried(self):
        catalog = {"sorry-were-closed"}
        self.assertEqual(epic.match("Sorry We're Closed", catalog), "sorry-were-closed")
        # curly apostrophe, as Epic writes it
        self.assertEqual(epic.match("Sorry We\u2019re Closed", catalog), "sorry-were-closed")

    def test_leading_article_variant(self):
        self.assertEqual(epic.match("Hades", {"the-hades"}), "the-hades")

    def test_edition_suffix_is_stripped(self):
        self.assertEqual(epic.match("Hades: Definitive Edition", {"hades"}), "hades")


class StoreParsing(unittest.TestCase):
    """The store column decides playability, so it must not misreport."""

    def test_nvidia_bundle_is_named(self):
        detail = epic.parse_game_detail(GFN_NVIDIA_BUNDLE)
        self.assertEqual(detail["stores"], ["NVIDIA Bundle"])
        self.assertEqual(detail["status"], "Available")

    def test_steam_only(self):
        detail = epic.parse_game_detail(GFN_STEAM_ONLY)
        self.assertEqual(detail["stores"], ["Steam"])

    def test_multiple_stores_are_sorted_and_complete(self):
        detail = epic.parse_game_detail(GFN_MULTI_STORE)
        self.assertEqual(
            detail["stores"],
            ["Battle.net", "Epic", "GOG", "Steam", "Xbox"],
        )
        self.assertIn("GOG", detail["stores"])

    def test_metadata_is_parsed(self):
        detail = epic.parse_game_detail(GFN_MULTI_STORE)
        self.assertEqual(detail["tier"], "Free tier")
        self.assertEqual(detail["verified"], "3 Nov 2026")

    def test_unavailable_page_without_stores(self):
        detail = epic.parse_game_detail(GFN_UNAVAILABLE)
        self.assertEqual(detail["status"], "Unavailable")
        self.assertEqual(detail["stores"], [])


# The live gfndb.info page as of 14 Dec 2026: the status is a sentence and
# every store row ends with "Open store ↗" on one line, often several stores.
GFN_LIVE_PAGE = """\
SKULL AND BONES™ on GeForce NOW | GFNDB
GFNDB Overview Games Library
/
GeForce NOW ↗
Games/SKULL AND BONES™
SKULL AND BONES™
Ubisoft · Ubisoft Dusseldorf
Available Ready to Play Free tier ActionAdventure
Enter the perilous world of Skull and Bones.
Available on GeForce NOW
Play type
Ready to Play — no install needed
Membership
Free tier
Last verified
12 Dec 2026
Available on
Steam · Ubisoft Open store ↗ Ubisoft · Ubisoft Open store ↗
Details
"""

GFN_LIVE_UNAVAILABLE = """\
Old Game on GeForce NOW | GFNDB
Games/Old Game
Old Game
Unavailable on GeForce NOW
Membership
Premium required
"""


class GfnPageLayout(unittest.TestCase):
    """The live gfndb.info layout must parse, not fall back to UNKNOWN."""

    def test_live_page_status_and_stores(self):
        detail = epic.parse_game_detail(GFN_LIVE_PAGE)
        self.assertEqual(detail["status"], "Available")
        # Two store rows on one line, both ending with "Open store ↗".
        self.assertEqual(detail["stores"], ["Steam", "Ubisoft"])
        self.assertEqual(detail["tier"], "Free tier")
        self.assertEqual(detail["verified"], "12 Dec 2026")

    def test_live_unavailable_page(self):
        detail = epic.parse_game_detail(GFN_LIVE_UNAVAILABLE)
        self.assertEqual(detail["status"], "Unavailable")
        self.assertEqual(detail["tier"], "Premium required")

    def test_old_layout_still_parses(self):
        detail = epic.parse_game_detail(GFN_STEAM_ONLY)
        self.assertEqual(detail["status"], "Available")
        self.assertEqual(detail["stores"], ["Steam"])


class ProductLinks(unittest.TestCase):
    """A claim link must be usable, never guessed from an empty slug."""

    def test_plain_slug_gives_product_page(self):
        url = epic.product_url({"title": "Skull and Bones Deluxe Edition",
                                "epic_slug": "skull-and-bones--deluxe-edition"})
        self.assertEqual(
            url,
            "https://store.epicgames.com/en-US/p/skull-and-bones--deluxe-edition",
        )

    def test_placeholder_bracket_slug_falls_back_to_search(self):
        # Epic returns productSlug "[]" for unrevealed holiday giveaways.
        url = epic.product_url({"title": "Mystery Game 2 - Holiday Sale 2026",
                                "epic_slug": "[]"})
        self.assertIn("/browse?", url)
        self.assertNotIn("/p/", url)
        self.assertIn("Mystery+Game+2", url)

    def test_bare_hash_slug_falls_back_to_search(self):
        url = epic.product_url({"title": "Sorry We're Closed",
                                "epic_slug": "0123456789abcdef0123456789abcdef"})
        self.assertIn("/browse?", url)


class VerdictWording(unittest.TestCase):
    """The digest must not assert what it has not loaded or cannot know."""

    DETAIL = {"status": "Available", "tier": "Free tier",
              "verified": "3 Dec 2026", "stores": ["Epic", "Steam"]}

    def claim_row(self, owned_slugs):
        item = {"title": "Some Game", "until": "2026-12-10",
                "epic_slug": "some-game"}
        with mock.patch.object(epic, "game_detail", return_value=dict(self.DETAIL)):
            return epic.evaluate(item, {"some-game"}, owned_slugs)

    def test_no_owned_list_never_claims_new_to_you(self):
        unloaded = epic.load_owned(None)[0]
        self.assertIsNone(unloaded)
        row = self.claim_row(unloaded)
        self.assertEqual(row["verdict"], "CLAIM")
        self.assertNotIn("new to you", row["why"])
        self.assertIn("--owned", row["why"])

    def test_a_loaded_list_makes_new_to_you_a_fact(self):
        row = self.claim_row(set())
        self.assertIn("new to you", row["why"])

    def test_unrevealed_mystery_title_is_not_called_absent(self):
        item = {"title": "Mystery Game 1 - Holiday Sale 2026",
                "from": "2026-12-10", "to": "2027-01-07", "epic_slug": ""}
        row = epic.evaluate(item, {"some-game"}, set())
        self.assertEqual(row["verdict"], "SKIP")
        self.assertEqual(row["status"], "not announced")
        self.assertIn("not revealed", row["why"])
        self.assertNotIn("no GFN entry", row["why"])


class GogClassification(unittest.TestCase):
    """Free-to-keep and giveaway are different things; only one expires."""

    def test_free_to_keep_is_not_a_giveaway(self):
        items = gog.classify_products([gog_product(base="0.00", final="0.00")])
        self.assertEqual(len(items), 1)
        self.assertFalse(items[0]["giveaway"])
        self.assertEqual(items[0]["base_price"], 0.0)

    def test_discounted_to_zero_is_a_giveaway(self):
        items = gog.classify_products([gog_product(base="29.99", final="0.00")])
        self.assertEqual(len(items), 1)
        self.assertTrue(items[0]["giveaway"])
        self.assertAlmostEqual(items[0]["base_price"], 29.99)

    def test_paid_title_is_excluded(self):
        self.assertEqual(gog.classify_products([gog_product(base="29.99", final="19.99")]), [])

    def test_title_less_and_priceless_products_survive(self):
        self.assertEqual(gog.classify_products([{"title": "   "}]), [])
        # a missing price block is rejected instead of treated as free
        items = gog.classify_products([{"title": "No Price", "slug": "no_price"}])
        self.assertEqual(items, [])

    def test_link_and_slug_are_carried_through(self):
        items = gog.classify_products([gog_product(slug="x", link="https://example.test/x")])
        self.assertEqual(items[0]["slug"], "x")
        self.assertEqual(items[0]["url"], "https://example.test/x")

    def test_demo_noise_is_recognised(self):
        for title in ("Foo Demo", "Bar Prologue", "Baz Soundtrack", "Quux Tech Demo"):
            self.assertIsNotNone(gog.NOISE_RE.search(title), title)
        for title in ("Deltarune", "Painkiller RTX", "Demon's Tilt"):
            self.assertIsNone(gog.NOISE_RE.search(title), title)


class GogVerdicts(unittest.TestCase):
    """The verdict path, driven by an injected detail so no HTTP happens."""

    @staticmethod
    def detail(stores, status="Available"):
        return {"status": status, "tier": "Free tier", "verified": "3 Nov 2026",
                "stores": stores}

    def evaluate(self, stores, giveaway=True, status="Available", owned=set()):
        item = {"title": "Some Game", "slug": "some-game", "url": "",
                "giveaway": giveaway, "base_price": 29.99 if giveaway else 0.0}
        return gog.evaluate(item, {"some-game"}, owned, {"some-game": self.detail(stores, status)})

    def test_giveaway_streamable_is_claimed(self):
        row = self.evaluate(["GOG"], giveaway=True)
        self.assertEqual(row["verdict"], "CLAIM")
        self.assertIn("giveaway", row["why"])

    def test_free_to_keep_streamable_is_claimed(self):
        row = self.evaluate(["GOG"], giveaway=False)
        self.assertEqual(row["verdict"], "CLAIM")
        self.assertIn("free to keep", row["why"])

    def test_steam_only_is_not_claimable_via_gog(self):
        row = self.evaluate(["Steam"])
        self.assertEqual(row["verdict"], "NOT FOR GFN")
        self.assertIn("Steam only", row["why"])

    def test_nvidia_bundle_is_not_claimable_via_gog(self):
        row = self.evaluate(["NVIDIA Bundle"], giveaway=False)
        self.assertEqual(row["verdict"], "NOT FOR GFN")
        self.assertIn("NVIDIA Bundle only", row["why"])

    def test_unavailable_title_is_skipped(self):
        row = self.evaluate(["GOG"], status="Unavailable")
        self.assertEqual(row["verdict"], "SKIP")
        self.assertIn("Unavailable", row["why"])

    def test_owned_overrides_claim(self):
        row = self.evaluate(["GOG"], owned={"some-game"})
        self.assertEqual(row["verdict"], "OWNED")

    def test_absent_from_catalog_is_skip(self):
        item = {"title": "Nowhere Game", "slug": "", "url": "",
                "giveaway": False, "base_price": 0.0}
        row = gog.evaluate(item, set(), set(), {})
        self.assertEqual(row["verdict"], "SKIP")
        self.assertEqual(row["stores"], [])


class Schedule(unittest.TestCase):
    """The cron path: once per rotation, never early, never twice."""

    # Thursday 5 Nov 2026: the rotation was 16:00 UTC, 11:00 Eastern (EST).
    ROTATION = datetime.datetime(2026, 11, 5, 16, 0, tzinfo=datetime.timezone.utc)
    AFTER = ROTATION + datetime.timedelta(minutes=20)
    BEFORE = ROTATION - datetime.timedelta(minutes=20)

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.stamp = os.path.join(self.dir, ".last_weekly_run")

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def record_run(self, when):
        with open(self.stamp, "w") as fh:
            fh.write(str(int(when.timestamp())))

    def test_settled_rotation_is_this_weeks(self):
        self.assertEqual(weekly.settled_rotation(self.AFTER), self.ROTATION)

    def test_grace_period_holds_an_early_run_back(self):
        # 11:10 ET is inside the 15-minute grace, so last week still counts.
        early = self.ROTATION + datetime.timedelta(minutes=10)
        # Oct 29 was still daylight time (UTC-4), so the preceding
        # rotation is 15:00 UTC, not 16:00 UTC: weekly arithmetic
        # is in US Eastern.
        self.assertEqual(weekly.settled_rotation(early),
                         datetime.datetime(2026, 10, 29, 15, 0,
                                           tzinfo=datetime.timezone.utc))

    def test_never_ran_is_due(self):
        self.assertIsNone(weekly.skip_reason(self.AFTER, stamp=self.stamp))

    def test_ran_last_week_is_due(self):
        self.record_run(self.ROTATION - datetime.timedelta(days=7)
                        + datetime.timedelta(minutes=5))
        self.assertIsNone(weekly.skip_reason(self.AFTER, stamp=self.stamp))

    def test_ran_this_week_is_skipped(self):
        self.record_run(self.AFTER)
        reason = weekly.skip_reason(self.AFTER + datetime.timedelta(days=1),
                                    stamp=self.stamp)
        self.assertIn("already handled", reason)

    def test_before_the_rotation_is_skipped(self):
        self.record_run(self.ROTATION - datetime.timedelta(days=7)
                        + datetime.timedelta(minutes=5))
        self.assertIsNotNone(weekly.skip_reason(self.BEFORE, stamp=self.stamp))

    def test_unreadable_stamp_runs_anyway(self):
        with open(self.stamp, "w") as fh:
            fh.write("not a timestamp")
        self.assertIsNone(weekly.skip_reason(self.AFTER, stamp=self.stamp))



class RotationDST(unittest.TestCase):
    """Weekly arithmetic is in US Eastern, so rotations shift across DST."""

    def test_spring_forward_preceding_rotation(self):
        # Mar 12 2026 is daylight time: rotation 11:00 EDT = 15:00 UTC.
        rotation = datetime.datetime(2026, 3, 12, 15, 0, tzinfo=datetime.timezone.utc)
        after = rotation + datetime.timedelta(minutes=20)
        self.assertEqual(weekly.settled_rotation(after), rotation)
        early = rotation + datetime.timedelta(minutes=10)
        # Mar 5 was still standard time: 11:00 EST = 16:00 UTC.
        self.assertEqual(weekly.settled_rotation(early),
                         datetime.datetime(2026, 3, 5, 16, 0,
                                           tzinfo=datetime.timezone.utc))

    def test_fall_back_preceding_rotation(self):
        # Nov 5 2026 is standard time: rotation 11:00 EST = 16:00 UTC.
        rotation = datetime.datetime(2026, 11, 5, 16, 0, tzinfo=datetime.timezone.utc)
        early = rotation + datetime.timedelta(minutes=10)
        # Oct 29 was still daylight time: 11:00 EDT = 15:00 UTC.
        self.assertEqual(weekly.settled_rotation(early),
                         datetime.datetime(2026, 10, 29, 15, 0,
                                           tzinfo=datetime.timezone.utc))


class WeeklyStamps(unittest.TestCase):
    """A failed run must not stamp its rotation; a good run must."""

    ROTATION = datetime.datetime(2026, 11, 5, 16, 0, tzinfo=datetime.timezone.utc)

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.stamp = os.path.join(self.dir, ".last_weekly_run")

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_failed_run_does_not_stamp(self):
        with mock.patch.object(weekly.core, "prepare_weekly",
                               return_value=self.ROTATION), \
             mock.patch.object(weekly, "run", return_value=1), \
             mock.patch.object(weekly, "STAMP", self.stamp):
            self.assertEqual(weekly.main(["--if-due"]), 1)
        self.assertIsNone(weekly.last_run(self.stamp))

    def test_successful_run_stamps_that_rotation(self):
        with mock.patch.object(weekly.core, "prepare_weekly",
                               return_value=self.ROTATION), \
             mock.patch.object(weekly, "run", return_value=0), \
             mock.patch.object(weekly, "STAMP", self.stamp):
            self.assertEqual(weekly.main(["--if-due"]), 0)
        self.assertEqual(weekly.last_run(self.stamp), self.ROTATION)


class WeeklyUnknownRows(unittest.TestCase):
    """An unreadable page is not the same as a game that cannot be played."""

    def test_unreadable_row_is_reported_not_called_unplayable(self):
        import contextlib
        import io

        unknown = {
            "store": "Epic", "title": "Skull and Bones Deluxe Edition",
            "verdict": "UNKNOWN", "why": "GFN support could not be checked",
            "window": "ends 2026-12-17", "stores": [], "tier": "?",
            "verified": "?", "link": "https://example.test/",
        }
        args = weekly.argparse.Namespace(
            json=False, links=False, all=False, owned=None, owned_gog=None,
            refresh=False, include_demos=False, wait=False, if_due=False,
        )
        out = io.StringIO()
        with mock.patch.object(weekly.epic, "load_catalog", return_value={"x"}), \
             mock.patch.object(weekly.core, "load_ownership",
                               return_value=({"Epic": set(), "GOG": set()}, 0)), \
             mock.patch.object(weekly, "epic_rows", return_value=[unknown]), \
             mock.patch.object(weekly, "gog_rows", return_value=[]), \
             contextlib.redirect_stdout(out):
            status = weekly.run(args)
        text = out.getvalue()
        self.assertEqual(status, 1)
        self.assertIn("COULD NOT CHECK", text)
        self.assertNotIn("not playable via the store", text)


class StoreOwnership(unittest.TestCase):
    """Ownership is per store: an Epic copy must not suppress a GOG claim."""

    @staticmethod
    def detail(stores, status="Available"):
        return {"status": status, "tier": "Free tier", "verified": "3 Nov 2026",
                "stores": stores}

    def test_epic_ownership_does_not_suppress_gog_claim(self):
        item = {"title": "Some Game", "slug": "some-game", "url": "",
                "giveaway": True, "base_price": 29.99}
        row = core.evaluate_store(item, {"some-game"}, set(), "GOG",
                                  {"some-game": self.detail(["GOG"])})
        self.assertEqual(row["verdict"], "CLAIM")

    def test_gog_ownership_suppresses_gog_claim(self):
        item = {"title": "Some Game", "slug": "some-game", "url": "",
                "giveaway": True, "base_price": 29.99}
        row = core.evaluate_store(item, {"some-game"}, {"some-game"}, "GOG",
                                  {"some-game": self.detail(["GOG"])})
        self.assertEqual(row["verdict"], "OWNED")

    def test_load_ownership_splits_stores(self):
        with tempfile.TemporaryDirectory() as d:
            epic_path = os.path.join(d, "epic.txt")
            gog_path = os.path.join(d, "gog.txt")
            with open(epic_path, "w") as fh:
                fh.write("Eternal Threads\n")
            with open(gog_path, "w") as fh:
                fh.write("Bread and Fred\n")
            owned, count = core.load_ownership(epic_path, gog_path)
        self.assertIn("eternal-threads", owned["Epic"])
        self.assertIn("bread-and-fred", owned["GOG"])
        self.assertNotIn("bread-and-fred", owned["Epic"])
        self.assertEqual(count, 2)


class ReceiptEmail(unittest.TestCase):
    """A .eml receipt must be MIME-decoded, not read as raw text."""

    def test_base64_plain_body_is_decoded(self):
        import base64
        body = (
            "HERE'S WHAT YOU ORDERED\n"
            "Description:\nPublisher:\nPrice:\n"
            "Some Game\nSome Publisher\n$0.00\n"
            "TOTAL:\n$0.00\n"
        )
        eml = (
            "From: Epic Games <receipts@epicgames.com>\n"
            "Content-Type: text/plain; charset=\"utf-8\"\n"
            "Content-Transfer-Encoding: base64\n\n"
            + base64.b64encode(body.encode()).decode() + "\n"
        ).encode()
        with tempfile.NamedTemporaryFile(suffix=".eml", delete=False) as fh:
            fh.write(eml)
            path = fh.name
        try:
            text = parse_receipts.read_receipt_file(path)
            self.assertIn("HERE'S WHAT YOU ORDERED", text)
            titles, _ = parse_receipts.parse_receipt(text)
            self.assertEqual(titles, ["Some Game"])
        finally:
            os.unlink(path)


if __name__ == "__main__":
    unittest.main()
