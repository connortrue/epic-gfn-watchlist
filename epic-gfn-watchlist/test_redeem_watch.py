#!/usr/bin/env python3
"""Offline tests for Redeem Watch: watch list, matching, state, and email send.

Run with:

    python3 -m unittest -v test_redeem_watch

No test touches the network or sends real email.
"""

import contextlib
import datetime
import io
import json
import os
import shutil
import tempfile
import unittest
from unittest import mock

import redeem_watch as rw


NOW = datetime.datetime(2026, 12, 27, 14, 0, tzinfo=datetime.timezone.utc)
TOMORROW = NOW + datetime.timedelta(days=1)

SAMPLE_ATOM = """<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom" xml:lang="en">
  <id>https://feed.eikowagenknecht.com/lootscraper/</id>
  <title>Free Games and Loot</title>
  <updated>2026-12-27T16:05:06.253Z</updated>
  <entry>
    <title>Amazon Prime (Game, PC) - WarBreeds</title>
    <link rel="alternate" href="https://luna.amazon.com/claims/warbreeds-gog/dp/amzn1.pg.item.1"/>
    <updated>2026-12-27T16:05:06.253Z</updated>
    <category term="source:AMAZON" scheme="https://feed.eikowagenknecht.com/lootscraper/source"/>
    <category term="platform:PC" scheme="https://feed.eikowagenknecht.com/lootscraper/platform"/>
    <category term="type:GAME" scheme="https://feed.eikowagenknecht.com/lootscraper/type"/>
  </entry>
  <entry>
    <title>Apple App Store (Game, iOS) - No Man's Sky</title>
    <link href="https://appraven.net/app/123"/>
    <updated>2026-12-26T12:00:00Z</updated>
    <category term="source:APPLE"/>
    <category term="platform:IOS"/>
    <category term="type:GAME"/>
  </entry>
  <entry>
    <title>Steam (Loot, PC) - Holiday Pack</title>
    <link href="https://store.steampowered.com/"/>
    <updated>2026-12-26T12:00:00Z</updated>
    <category term="source:STEAM"/>
    <category term="platform:PC"/>
    <category term="type:LOOT"/>
  </entry>
  <entry>
    <title>Epic Games (Game, PC) - Monument Valley 3</title>
    <link href="https://store.epicgames.com/p/monument-valley-3"/>
    <updated>2026-12-26T12:00:00Z</updated>
    <category term="source:EPIC"/>
    <category term="platform:PC"/>
    <category term="type:GAME"/>
  </entry>
  <entry>
    <title>GOG (Game, PC) - Some GOG Game</title>
    <link href="https://www.gog.com/en/game/some_gog_game"/>
    <updated>2026-12-26T12:00:00Z</updated>
    <category term="source:GOG"/>
    <category term="platform:PC"/>
    <category term="type:GAME"/>
  </entry>
</feed>
"""


class TempDirCase(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.list_path = os.path.join(self.dir, "redeem-watch.csv")
        self.state_path = os.path.join(self.dir, ".redeem_watch_state.json")

    def write_list(self, text):
        with open(self.list_path, "w", encoding="utf-8") as handle:
            handle.write(text)
        return self.list_path


class WatchListParsing(TempDirCase):
    def test_loads_rows_and_skips_comments_and_blank_lines(self):
        self.write_list(
            "# keep the header\n"
            "\n"
            "title,store,url,code\n"
            "Monument Valley 3,epic,https://store.epicgames.com/en-US/p/monument-valley-3-e8f642,\n"
            "WarBreeds,Amazon,https://luna.amazon.com/claims/home,\n"
            "Example Game,Other Store,https://example.test/redeem,CODE-123\n"
        )
        rows = rw.load_watchlist(self.list_path)
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[0]["store"], "Epic")
        self.assertEqual(rows[0]["code"], "")
        self.assertEqual(rows[1]["store"], "Prime Gaming")
        self.assertEqual(rows[2]["store"], "Other Store")
        self.assertEqual(rows[2]["code"], "CODE-123")

    def test_requires_a_title_column(self):
        self.write_list("store,url,code\nEpic,https://example.test,\n")
        with self.assertRaises(ValueError):
            rw.load_watchlist(self.list_path)

    def test_rejects_a_non_http_url(self):
        self.write_list("title,store,url,code\nGame,Epic,ftp://example.test/x,\n")
        with self.assertRaises(ValueError):
            rw.load_watchlist(self.list_path)


class OfferMatching(TempDirCase):
    @staticmethod
    def offer(title="Hades", store="Epic", key="epic:hades:2027-01-07",
              url="https://store.epicgames.com/en-US/p/hades",
              until="2027-01-07", slugs=("hades",), note=""):
        return {
            "title": title, "store": store, "url": url, "until": until,
            "note": note, "key": key, "slugs": set(slugs),
        }

    def test_matches_title_ignoring_case_and_edition_suffix(self):
        rows = [{"title": "hades: definitive edition", "store": "Epic",
                 "url": "", "code": ""}]
        alerts = rw.build_alerts(rows, [self.offer()])
        self.assertEqual(len(alerts), 1)
        self.assertEqual(alerts[0]["kind"], "offer")
        self.assertEqual(alerts[0]["key"], "offer:epic:hades:2027-01-07")
        self.assertEqual(alerts[0]["url"], "https://store.epicgames.com/en-US/p/hades")

    def test_store_filter_blocks_a_different_store(self):
        rows = [{"title": "Hades", "store": "GOG", "url": "", "code": ""}]
        self.assertEqual(rw.build_alerts(rows, [self.offer()]), [])

    def test_blank_store_matches_any_store(self):
        rows = [{"title": "Hades", "store": "", "url": "", "code": ""}]
        self.assertEqual(len(rw.build_alerts(rows, [self.offer()])), 1)

    def test_same_offer_is_not_duplicated_by_two_rows(self):
        rows = [
            {"title": "Hades", "store": "Epic", "url": "", "code": ""},
            {"title": "Hades: Definitive Edition", "store": "Epic", "url": "", "code": ""},
        ]
        self.assertEqual(len(rw.build_alerts(rows, [self.offer()])), 1)

    def test_store_page_slug_can_identify_a_watched_game(self):
        rows = [{
            "title": "Different display label", "store": "Epic",
            "url": "https://store.epicgames.com/en-US/p/monument-valley-3-e8f642",
            "code": "",
        }]
        offer = self.offer(
            title="Monument Valley 3", key="epic:monument-valley-3:2027-01-07",
            url="https://store.epicgames.com/en-US/p/monument-valley-3-e8f642",
            slugs=("monument-valley-3", "monument-valley-3-e8f642"),
        )
        self.assertEqual(len(rw.build_alerts(rows, [offer])), 1)

    def test_same_title_on_two_stores_makes_two_alerts(self):
        rows = [{"title": "Hades", "store": "", "url": "", "code": ""}]
        offers = [
            self.offer(),
            self.offer(store="GOG", key="gog:hades:giveaway",
                       url="https://www.gog.com/en/game/hades"),
        ]
        self.assertEqual(len(rw.build_alerts(rows, offers)), 2)

    def test_watch_row_url_is_preferred_when_it_is_set(self):
        rows = [{"title": "Hades", "store": "Epic",
                 "url": "https://store.epicgames.com/en-US/p/hades",
                 "code": ""}]
        alerts = rw.build_alerts(rows, [self.offer()])
        self.assertEqual(alerts[0]["url"], "https://store.epicgames.com/en-US/p/hades")

    def test_duplicate_epic_offer_from_two_sources_is_shown_once(self):
        rows = [{"title": "Hades", "store": "Epic", "url": "", "code": ""}]
        weekly = self.offer(key="epic:hades:2027-01-07")
        deal = self.offer(key="epic-deal:hades:2027-01-07T16:00:00+00:00",
                          until="2027-01-07 16:00 UTC", note="100% off base game")
        alerts = rw.build_alerts(rows, [weekly, deal])
        self.assertEqual(len(alerts), 1)
        self.assertEqual(alerts[0]["key"], "offer:epic:hades:2027-01-07")


class CodeAlerts(unittest.TestCase):
    def test_a_code_creates_one_alert_without_leaking_the_code_in_its_key(self):
        rows = [{"title": "Some Game", "store": "Prime Gaming",
                 "url": "https://example.test/redeem", "code": "ABCD-1234-EFGH"}]
        alerts = rw.build_alerts(rows, [])
        self.assertEqual(len(alerts), 1)
        self.assertEqual(alerts[0]["kind"], "code")
        self.assertTrue(alerts[0]["key"].startswith("code:"))
        self.assertNotIn("ABCD", alerts[0]["key"])
        self.assertEqual(alerts[0]["code"], "ABCD-1234-EFGH")
        self.assertEqual(alerts[0]["url"], "https://example.test/redeem")

    def test_a_code_row_does_not_also_make_a_feed_alert(self):
        rows = [{"title": "Hades", "store": "Epic",
                 "url": "https://example.test/redeem", "code": "CODE-1"}]
        offer = {"title": "Hades", "store": "Epic", "url": "https://example.test/p",
                 "until": "2027-01-07", "note": "", "key": "epic:hades:2027-01-07",
                 "slugs": {"hades"}}
        alerts = rw.build_alerts(rows, [offer])
        self.assertEqual(len(alerts), 1)
        self.assertEqual(alerts[0]["kind"], "code")

    def test_a_changed_code_gets_a_new_key(self):
        a = rw.build_alerts([{"title": "Game", "store": "Prime",
                              "url": "", "code": "CODE-1"}], [])[0]
        b = rw.build_alerts([{"title": "Game", "store": "Prime",
                              "url": "", "code": "CODE-2"}], [])[0]
        self.assertNotEqual(a["key"], b["key"])


class SourceParsing(unittest.TestCase):
    def test_lootscraper_parser_keeps_prime_and_gog_pc_games_only(self):
        offers = rw.parse_lootscraper_atom(SAMPLE_ATOM)
        self.assertEqual(len(offers), 2)
        by_store = {offer["store"]: offer for offer in offers}
        self.assertEqual(set(by_store), {"Prime Gaming", "GOG"})
        offer = by_store["Prime Gaming"]
        self.assertEqual(offer["title"], "WarBreeds")
        self.assertEqual(offer["url"],
                         "https://luna.amazon.com/claims/warbreeds-gog/dp/amzn1.pg.item.1")
        self.assertTrue(offer["key"].startswith("prime:warbreeds:"))
        self.assertEqual(offer["note"], "Prime membership required")
        gog = by_store["GOG"]
        self.assertEqual(gog["title"], "Some GOG Game")
        self.assertEqual(gog["url"], "https://www.gog.com/en/game/some_gog_game")
        self.assertTrue(gog["key"].startswith("gog:some-gog-game:"))
        self.assertEqual(gog["note"], "Free on GOG")

    def test_watcher_has_no_direct_gog_catalog_source(self):
        # GOG's User Agreement bans automated extraction tools; GOG entries
        # may only arrive through the allowed LootScraper feed.
        self.assertFalse(hasattr(rw, "gog_offers"))

    def test_epic_free_offer_conversion(self):
        item = {"title": "Monument Valley 3", "until": "2027-01-07",
                "epic_slug": "monument-valley-3-e8f642"}
        with mock.patch.object(rw.epic, "fetch_json", return_value={}), \
             mock.patch.object(rw.epic, "parse_epic", return_value=([item], [])):
            offers = rw.epic_free_offers(now=NOW)
        self.assertEqual(len(offers), 1)
        self.assertEqual(offers[0]["store"], "Epic")
        self.assertEqual(offers[0]["key"], "epic:monument-valley-3:2027-01-07")
        self.assertEqual(
            offers[0]["url"],
            "https://store.epicgames.com/en-US/p/monument-valley-3-e8f642",
        )
        self.assertIn("monument-valley-3-e8f642", offers[0]["slugs"])

    def test_collect_offers_continues_after_one_source_fails(self):
        good = {"title": "Hades", "store": "Epic", "url": "https://example.test",
                "until": "", "note": "", "key": "epic:hades:x", "slugs": {"hades"}}
        with mock.patch.object(rw, "epic_free_offers", return_value=[good]), \
             mock.patch.object(rw, "epic_deal_offers",
                               side_effect=RuntimeError("Epic GraphQL 403")), \
             mock.patch.object(rw, "lootscraper_offers", return_value=[]):
            offers, errors = rw.collect_offers(now=NOW)
        self.assertEqual(offers, [good])
        self.assertEqual(len(errors), 1)
        self.assertIn("Epic 100%-off deals", errors[0])
        self.assertIn("Epic GraphQL 403", errors[0])


class EmailContent(unittest.TestCase):
    def test_email_lists_offer_and_code_with_http_links(self):
        alerts = [
            {"kind": "offer", "key": "offer:epic:hades:2027-01-07",
             "title": "Hades", "store": "Epic", "url": "https://example.test/hades",
             "until": "2027-01-07", "note": "100% off base game", "code": ""},
            {"kind": "code", "key": "code:abc", "title": "Code Game",
             "store": "Prime Gaming", "url": "https://example.test/code",
             "until": "", "note": "", "code": "ABCD-1234"},
        ]
        subject, body = rw.compose_email(alerts, [], "2026-12-27")
        self.assertIn("2 new", subject)
        self.assertIn("Hades", body)
        self.assertIn("https://example.test/hades", body)
        self.assertIn("Ends: 2027-01-07", body)
        self.assertIn("ABCD-1234", body)
        self.assertIn("https://example.test/code", body)
        self.assertIn("one email", body.lower())

    def test_email_includes_source_errors_when_present(self):
        alerts = [{"kind": "offer", "key": "offer:x", "title": "Hades",
                   "store": "Epic", "url": "https://example.test/hades",
                   "until": "", "note": "", "code": ""}]
        _, body = rw.compose_email(
            alerts, ["LootScraper (Prime/GOG): URLError: down"], "2026-12-27"
        )
        self.assertIn("COULD NOT CHECK", body)
        self.assertIn("LootScraper (Prime/GOG): URLError: down", body)


class EmailConfig(unittest.TestCase):
    ENV = {
        "WATCHER_SMTP_HOST": "smtp.gmail.com",
        "WATCHER_SMTP_PORT": "587",
        "WATCHER_SMTP_USER": "sender@example.test",
        "WATCHER_SMTP_PASSWORD": "app-password",
        "WATCHER_EMAIL_TO": "connor@example.test",
    }
    BREVO_ENV = {
        "WATCHER_BREVO_LOGIN": "12345@smtp-brevo.com",
        "WATCHER_BREVO_KEY": "brevo-smtp-key",
        "WATCHER_EMAIL_TO": "connor@example.test",
    }

    def test_reads_legacy_smtp_settings_and_allows_a_to_override(self):
        config = rw.email_config(env=self.ENV, to="other@example.test")
        self.assertEqual(config["route"], "smtp")
        self.assertEqual(config["host"], "smtp.gmail.com")
        self.assertEqual(config["port"], 587)
        self.assertEqual(config["user"], "sender@example.test")
        self.assertEqual(config["password"], "app-password")
        self.assertEqual(config["from"], "sender@example.test")
        self.assertEqual(config["to"], "other@example.test")

    def test_brevo_route_uses_brevo_login_key_and_relay(self):
        config = rw.email_config(env=self.BREVO_ENV)
        self.assertEqual(config["route"], "brevo")
        self.assertEqual(config["host"], "smtp-relay.brevo.com")
        self.assertEqual(config["port"], 587)
        self.assertEqual(config["user"], "12345@smtp-brevo.com")
        self.assertEqual(config["password"], "brevo-smtp-key")
        self.assertEqual(config["from"], "12345@smtp-brevo.com")
        self.assertEqual(config["to"], "connor@example.test")

    def test_brevo_uses_watcher_email_from_when_set(self):
        env = dict(self.BREVO_ENV, WATCHER_EMAIL_FROM="sender@example.test")
        config = rw.email_config(env=env)
        self.assertEqual(config["from"], "sender@example.test")

    def test_brevo_wins_when_both_routes_are_configured(self):
        env = dict(self.ENV)
        env.update(self.BREVO_ENV)
        config = rw.email_config(env=env)
        self.assertEqual(config["route"], "brevo")
        self.assertEqual(config["host"], "smtp-relay.brevo.com")
        self.assertEqual(config["user"], "12345@smtp-brevo.com")

    def test_partial_brevo_settings_report_missing_key(self):
        env = {
            "WATCHER_BREVO_LOGIN": "12345@smtp-brevo.com",
            "WATCHER_EMAIL_TO": "connor@example.test",
        }
        with self.assertRaises(ValueError) as caught:
            rw.email_config(env=env)
        self.assertIn("WATCHER_BREVO_KEY", str(caught.exception))

    def test_rejects_missing_password(self):
        env = dict(self.ENV)
        env.pop("WATCHER_SMTP_PASSWORD")
        with self.assertRaises(ValueError) as caught:
            rw.email_config(env=env)
        self.assertIn("WATCHER_SMTP_PASSWORD", str(caught.exception))

    def test_send_email_uses_starttls_login_and_plain_text(self):
        class FakeSMTP:
            last = None

            def __init__(self, host, port, timeout=None):
                self.host, self.port, self.timeout = host, port, timeout
                self.started = False
                self.logged = None
                self.message = None
                FakeSMTP.last = self

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

            def starttls(self, context=None):
                self.started = True

            def login(self, user, password):
                self.logged = (user, password)

            def send_message(self, message):
                self.message = message

        config = rw.email_config(env=self.ENV)
        with mock.patch.object(rw.smtplib, "SMTP", FakeSMTP):
            rw.send_email(config, "Redeem Watch test", "Body line\n")
        sent = FakeSMTP.last
        self.assertEqual((sent.host, sent.port), ("smtp.gmail.com", 587))
        self.assertTrue(sent.started)
        self.assertEqual(sent.logged, ("sender@example.test", "app-password"))
        self.assertEqual(sent.message["To"], "connor@example.test")
        self.assertEqual(sent.message["Subject"], "Redeem Watch test")
        self.assertIn("Body line", sent.message.get_content())


class RunFlow(TempDirCase):
    @staticmethod
    def offer(title="Monument Valley 3", key="epic:monument-valley-3:2027-01-07"):
        return {"title": title, "store": "Epic",
                "url": "https://store.epicgames.com/en-US/p/monument-valley-3",
                "until": "2027-01-07", "note": "", "key": key,
                "slugs": {"monument-valley-3"}}

    ENV = {
        "WATCHER_SMTP_USER": "sender@example.test",
        "WATCHER_SMTP_PASSWORD": "secret",
        "WATCHER_EMAIL_TO": "connor@example.test",
    }

    def setUp(self):
        super().setUp()
        self.write_list(
            "title,store,url,code\n"
            "Monument Valley 3,Epic,https://store.epicgames.com/en-US/p/monument-valley-3,\n"
        )

    def test_first_run_sends_once_and_marks_the_item_seen(self):
        calls = []

        def fake_send(config, subject, body):
            calls.append((config, subject, body))

        with mock.patch.object(rw, "collect_offers",
                               return_value=([self.offer()], [])), \
             mock.patch.object(rw, "send_email", side_effect=fake_send):
            code = rw.run_once(self.list_path, self.state_path, send=True,
                               now=NOW, env=self.ENV)
        self.assertEqual(code, 0)
        self.assertEqual(len(calls), 1)
        self.assertIn("Monument Valley 3", calls[0][2])
        state = rw.load_state(self.state_path)
        self.assertEqual(state["last_sent_date"], "2026-12-27")
        self.assertIn("offer:epic:monument-valley-3:2027-01-07", state["seen"])

    def test_no_new_item_does_not_send(self):
        rw.save_state(self.state_path, {
            "seen": {"offer:epic:monument-valley-3:2027-01-07": NOW.isoformat()},
            "last_sent_date": "2026-12-27",
        })
        with mock.patch.object(rw, "collect_offers",
                               return_value=([self.offer()], [])), \
             mock.patch.object(rw, "send_email") as send:
            code = rw.run_once(self.list_path, self.state_path, send=True,
                               now=NOW, env=self.ENV)
        self.assertEqual(code, 0)
        send.assert_not_called()

    def test_preview_does_not_send_or_write_state(self):
        out = io.StringIO()
        with mock.patch.object(rw, "collect_offers",
                               return_value=([self.offer()], [])), \
             mock.patch.object(rw, "send_email") as send, \
             contextlib.redirect_stdout(out):
            code = rw.run_once(self.list_path, self.state_path, send=False,
                               now=NOW, env=self.ENV)
        self.assertEqual(code, 0)
        send.assert_not_called()
        self.assertIn("Monument Valley 3", out.getvalue())
        self.assertFalse(os.path.exists(self.state_path))

    def test_second_new_item_same_day_waits_for_tomorrow(self):
        calls = []
        second = self.offer("Hades", "epic:hades:2027-01-07")
        second["slugs"] = {"hades"}

        def fake_send(config, subject, body):
            calls.append(body)

        self.write_list(
            "title,store,url,code\n"
            "Monument Valley 3,Epic,https://store.epicgames.com/en-US/p/monument-valley-3,\n"
            "Hades,Epic,https://store.epicgames.com/en-US/p/hades,\n"
        )
        with mock.patch.object(rw, "collect_offers",
                               return_value=([self.offer()], [])), \
             mock.patch.object(rw, "send_email", side_effect=fake_send):
            self.assertEqual(rw.run_once(self.list_path, self.state_path,
                                         send=True, now=NOW, env=self.ENV), 0)
            self.assertEqual(len(calls), 1)

        out = io.StringIO()
        with mock.patch.object(rw, "collect_offers",
                               return_value=([self.offer(), second], [])), \
             mock.patch.object(rw, "send_email", side_effect=fake_send), \
             contextlib.redirect_stdout(out):
            self.assertEqual(rw.run_once(self.list_path, self.state_path,
                                         send=True, now=NOW, env=self.ENV), 0)
        self.assertEqual(len(calls), 1)
        self.assertIn("Already sent", out.getvalue())
        self.assertNotIn("offer:epic:hades:2027-01-07",
                         rw.load_state(self.state_path)["seen"])

        with mock.patch.object(rw, "collect_offers",
                               return_value=([self.offer(), second], [])), \
             mock.patch.object(rw, "send_email", side_effect=fake_send):
            self.assertEqual(rw.run_once(self.list_path, self.state_path,
                                         send=True, now=TOMORROW, env=self.ENV), 0)
        self.assertEqual(len(calls), 2)
        self.assertIn("Hades", calls[1])
        self.assertNotIn("Monument Valley 3", calls[1])
        state = rw.load_state(self.state_path)
        self.assertEqual(state["last_sent_date"], "2026-12-28")
        self.assertIn("offer:epic:hades:2027-01-07", state["seen"])

    def test_send_failure_returns_2_and_leaves_state_untouched(self):
        with mock.patch.object(rw, "collect_offers",
                               return_value=([self.offer()], [])), \
             mock.patch.object(rw, "send_email", side_effect=OSError("smtp down")):
            code = rw.run_once(self.list_path, self.state_path, send=True,
                               now=NOW, env=self.ENV)
        self.assertEqual(code, 2)
        self.assertFalse(os.path.exists(self.state_path))

    def test_missing_email_settings_returns_2_and_keeps_state(self):
        with mock.patch.object(rw, "collect_offers",
                               return_value=([self.offer()], [])), \
             mock.patch.object(rw, "send_email") as send:
            code = rw.run_once(self.list_path, self.state_path, send=True,
                               now=NOW, env={})
        self.assertEqual(code, 2)
        send.assert_not_called()
        self.assertFalse(os.path.exists(self.state_path))

    def test_partial_source_failure_still_sends_and_returns_1(self):
        calls = []
        with mock.patch.object(rw, "collect_offers",
                               return_value=([self.offer()],
                                             ["LootScraper (Prime/GOG): URLError: down"])), \
             mock.patch.object(rw, "send_email",
                               side_effect=lambda *args: calls.append(args)):
            code = rw.run_once(self.list_path, self.state_path, send=True,
                               now=NOW, env=self.ENV)
        self.assertEqual(code, 1)
        self.assertEqual(len(calls), 1)
        self.assertIn("COULD NOT CHECK", calls[0][2])


if __name__ == "__main__":
    unittest.main()
