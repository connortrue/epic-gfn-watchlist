"""Offline tests for the free game tracker. No network, no clock, no fixtures."""

import datetime as dt
import os
import tempfile
import unittest

from freetracker import promises as P
from freetracker import render, sources

TODAY = dt.date(2026, 12, 12)


def row(title, service="Amazon Luna", kind="day", until=None, month=None,
        url="", origin="published", note="", label=""):
    if kind == "day":
        promise = P.day_promise(until, origin=origin, note=note, label=label)
    elif kind == "month":
        promise = P.month_promise(month, origin=origin, note=note, label=label)
    else:
        promise = P.unknown_promise(note or "no end date published")
    return {"title": title, "service": service, "service_key": "luna",
            "tier": "Prime", "cost": "included with Prime", "url": url,
            "joined": None, "note": "", "promise": promise}


class TestParsing(unittest.TestCase):
    def test_day_with_year(self):
        self.assertEqual(P.parse_day("January 4, 2027", TODAY), "2027-01-04")

    def test_day_without_year_rolls_forward(self):
        self.assertEqual(P.parse_day("Monday January 4", TODAY), "2027-01-04")

    def test_day_same_month_keeps_year(self):
        self.assertEqual(P.parse_day("December 15", TODAY), "2026-12-15")

    def test_day_short_month_and_weekday(self):
        self.assertEqual(P.parse_day("before Dec 13 @ 3:00am", TODAY),
                         "2026-12-13")

    def test_day_none_when_no_date(self):
        self.assertIsNone(P.parse_day("free to keep while supplies last", TODAY))
        self.assertIsNone(P.parse_day(None, TODAY))

    def test_impossible_day_is_rejected(self):
        self.assertIsNone(P.parse_day("February 31", TODAY))

    def test_month_iso(self):
        self.assertEqual(P.parse_month("2027-01", TODAY), "2027-01")

    def test_month_name_rolls_forward(self):
        self.assertEqual(P.parse_month("January", TODAY), "2027-01")

    def test_month_name_with_year(self):
        self.assertEqual(P.parse_month("January 2027", TODAY), "2027-01")

    def test_month_none(self):
        self.assertIsNone(P.parse_month("sometime", TODAY))


class TestCounting(unittest.TestCase):
    def test_days_left(self):
        self.assertEqual(P.days_left(P.day_promise("2026-12-15"), TODAY), 3)
        self.assertEqual(P.days_left(P.day_promise("2026-12-12"), TODAY), 0)
        self.assertEqual(P.days_left(P.day_promise("2026-12-01"), TODAY), -11)

    def test_days_left_only_for_day_promises(self):
        self.assertIsNone(P.days_left(P.month_promise("2027-01"), TODAY))
        self.assertIsNone(P.days_left(P.unknown_promise("x"), TODAY))

    def test_urgent_boundary(self):
        # Six days is under a week; seven days is exactly a week, not under it.
        self.assertTrue(P.is_urgent(P.day_promise("2026-12-18"), TODAY))
        self.assertFalse(P.is_urgent(P.day_promise("2026-12-19"), TODAY))
        self.assertTrue(P.is_urgent(P.day_promise("2026-12-12"), TODAY))
        self.assertFalse(P.is_urgent(P.day_promise("2026-12-01"), TODAY))
        self.assertFalse(P.is_urgent(P.unknown_promise("x"), TODAY))

    def test_days_phrase(self):
        self.assertEqual(P.days_phrase(3), "3 days left")
        self.assertEqual(P.days_phrase(1), "1 day left")
        self.assertEqual(P.days_phrase(0), "last day")
        self.assertEqual(P.days_phrase(7), "7 days left")
        self.assertEqual(P.days_phrase(-9), "9 days ago")
        self.assertEqual(P.days_phrase(None), "")

    def test_labels(self):
        self.assertEqual(P.leaves_label(P.day_promise("2026-12-15")), "15 Dec")
        self.assertEqual(P.leaves_label(P.month_promise("2027-01")), "January 2027")
        self.assertEqual(P.leaves_label(P.unknown_promise("x")), "unknown")
        self.assertEqual(P.days_label(P.day_promise("2026-12-15"), TODAY), "3 days")
        self.assertEqual(P.days_label(P.day_promise("2026-12-13"), TODAY), "1 day")
        self.assertEqual(P.days_label(P.day_promise("2026-12-12"), TODAY), "today")
        self.assertEqual(P.days_label(P.day_promise("2026-12-10"), TODAY), "2 days ago")
        self.assertEqual(P.days_label(P.month_promise("2027-01"), TODAY),
                         "month promise")
        self.assertEqual(P.days_label(P.unknown_promise("x"), TODAY), "unknown")

    def test_month_days_left(self):
        self.assertEqual(P.month_days_left(P.month_promise("2027-01"), TODAY), 20)


class TestOrder(unittest.TestCase):
    def test_title_key_ignores_punctuation_and_leading_the(self):
        self.assertEqual(P.title_key("Tony Hawk’s Pro Skater 3+4"),
                         P.title_key("Tony Hawk's Pro Skater 3 + 4"))
        self.assertEqual(P.title_key("The Elder Scrolls Online"),
                         P.title_key("elder scrolls online"))

    def test_title_key_matches_a_roman_numeral(self):
        self.assertEqual(P.title_key("Warhammer 40,000: Space Marine II"),
                         P.title_key("Warhammer 40,000: Space Marine 2"))

    def test_title_key_ignores_trademark_signs(self):
        self.assertEqual(P.title_key("LEGO® Star Wars™: The Skywalker Saga"),
                         P.title_key("LEGO Star Wars: The Skywalker Saga"))

    def test_order_puts_soonest_first(self):
        rows = [
            row("Late", until="2026-12-30"),
            row("Gone", until="2026-12-01"),
            row("Soon", until="2026-12-15"),
            row("Month only", kind="month", month="2027-01"),
            row("No date", kind="unknown"),
        ]
        titles = [r["title"] for r in rows]
        ordered = P.play_order(rows, titles, TODAY)
        self.assertEqual([r["title"] for r in ordered],
                         ["Gone", "Soon", "Late", "Month only", "No date"])

    def test_order_only_includes_list_titles(self):
        rows = [row("On list", until="2026-12-15"), row("Off list", until="2026-12-13")]
        ordered = P.play_order(rows, ["on list"], TODAY)
        self.assertEqual([r["title"] for r in ordered], ["On list"])

    def test_order_empty(self):
        self.assertEqual(P.play_order([row("A")], [], TODAY), [])

    def test_week_line_names_the_urgent_rows(self):
        rows = [row("Soon", service="Luna", until="2026-12-15"),
                row("Later", service="Epic", until="2027-02-01")]
        sentence = P.week_line(rows, TODAY)
        self.assertIn("Soon", sentence)
        self.assertIn("3 days left", sentence)
        self.assertNotIn("Later", sentence)

    def test_week_line_when_nothing_is_urgent(self):
        rows = [row("Later", service="Epic", until="2027-02-01")]
        sentence = P.week_line(rows, TODAY)
        self.assertIn("Nothing on your list ends this week", sentence)
        self.assertIn("Later", sentence)

    def test_week_line_empty(self):
        self.assertIn("empty", P.week_line([], TODAY))


class TestLunaParsing(unittest.TestCase):
    PAGE = """
    <p>Available this month on Luna Standard</p>
    <p>Now Available: <a href="https://luna.amazon.com/game/a/B01">Game A</a>
    – a description.</p>
    <p>Coming December 16: <a href="https://luna.amazon.com/game/b/B02">Game B</a>
    - another description.</p>
    <p><a href="https://luna.amazon.com/game/c/B03">Not under a heading</a></p>
    """

    def test_article_rows(self):
        rows = sources.parse_luna_article(self.PAGE, TODAY, "2026-12-03")
        self.assertEqual([r["title"] for r in rows], ["Game A", "Game B"])
        self.assertEqual(rows[0]["joined"], "2026-12-03")
        self.assertEqual(rows[1]["joined"], "2026-12-16")

    def test_article_never_invents_an_end_date(self):
        for row_ in sources.parse_luna_article(self.PAGE, TODAY, "2026-12-03"):
            self.assertEqual(row_["promise"]["kind"], "unknown")
            self.assertEqual(row_["promise"]["origin"], "unknown")

    def test_leaving_file_overrides_unknown(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "leaving.csv")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("# comment\n")
                handle.write('title,leaving,source\n')
                handle.write('Game A,2026-12-20,"GameScriptions, 1 Dec 2026"\n')
            entries = sources.read_luna_leaving(path)
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["until"], "2026-12-20")

    def test_leaving_file_missing_is_empty(self):
        self.assertEqual(sources.read_luna_leaving("/nonexistent/x.csv"), [])

    def test_leaving_day_record(self):
        promise = sources.leaving_promise(
            {"title": "X", "until": "2026-12-20", "source": "note"})
        self.assertEqual(promise["kind"], "day")
        self.assertEqual(promise["until"], "2026-12-20")
        self.assertEqual(promise["origin"], "third-party")

    def test_leaving_month_record_stays_a_month(self):
        promise = sources.leaving_promise(
            {"title": "X", "until": "2027-01", "source": "note"})
        self.assertEqual(promise["kind"], "month")
        self.assertEqual(promise["month"], "2027-01")
        self.assertIn("Only the month", promise["note"])

    def test_leaving_record_without_a_date_is_dropped(self):
        self.assertIsNone(
            sources.leaving_promise({"title": "X", "until": "soon"}))


def luna_row(title, promise):
    return {"title": title, "service": "Amazon Luna", "service_key": "luna",
            "tier": "Prime", "cost": "included with Prime", "url": "",
            "joined": None, "note": "", "promise": promise}


class TestLunaTracker(unittest.TestCase):
    PAGE = (
        '<h5 class="x" title="Time on Frog Island (2022)">'
        '<a href="/game/165399">Time on Frog Island</a></h5>'
        '<div><span class="text-red-300">Leaves: Dec 15</span></div>'
        '<h5 class="x" title="Azul (2026)"><a href="/game/432939">Azul</a></h5>'
        '<div>Added: Dec 3</div>'
    )

    def test_parse_reads_dates_and_leaves_the_rest_unknown(self):
        entries = sources.parse_luna_tracker(self.PAGE, TODAY)
        self.assertEqual([e["title"] for e in entries],
                         ["Time on Frog Island", "Azul"])
        self.assertEqual(entries[0]["until"], "2026-12-15")
        self.assertEqual(entries[0]["url"],
                         "https://gamescriptions.com/game/165399")
        self.assertIsNone(entries[1]["until"])

    def test_no_cards_is_no_entries(self):
        self.assertEqual(sources.parse_luna_tracker("<p>nothing</p>", TODAY), [])

    def test_join_key_drops_an_edition_tail(self):
        self.assertEqual(sources.join_key("WRC Generations"),
                         sources.join_key("WRC Generations: Fully Loaded Edition"))
        self.assertNotEqual(sources.join_key("Century: Age of Ashes"),
                            sources.join_key("Century: Age of Ashes II"))

    def test_tracker_date_fills_an_unknown_row(self):
        rows = [luna_row("Trepang2", P.unknown_promise("no date"))]
        merged, count = sources.merge_luna_rows(
            rows, [], [{"title": "Trepang2", "until": "2026-12-21", "url": ""}])
        self.assertEqual(count, 1)
        promise = merged[0]["promise"]
        self.assertEqual(promise["kind"], "day")
        self.assertEqual(promise["until"], "2026-12-21")
        self.assertEqual(promise["origin"], "third-party")
        self.assertEqual(promise["label"], P.TRACKER_LABEL)

    def test_agreeing_sources_do_not_create_a_disagreement(self):
        rows = [luna_row("Trepang2", P.unknown_promise("no date"))]
        merged, _ = sources.merge_luna_rows(
            rows,
            [{"title": "Trepang2", "until": "2026-12-21", "source": "n"}],
            [{"title": "Trepang2", "until": "2026-12-21", "url": ""}])
        self.assertEqual(merged[0]["promise"]["until"], "2026-12-21")
        self.assertNotIn("others", merged[0]["promise"])
        self.assertEqual(merged[0]["promise"]["agreeing"], [P.TRACKER_LABEL])

    def test_disagreeing_sources_keep_both_dates(self):
        rows = [luna_row("WRC Generations", P.unknown_promise("no date"))]
        merged, _ = sources.merge_luna_rows(
            rows,
            [{"title": "WRC Generations", "until": "2026-12-20",
              "source": "GameScriptions, 1 Dec"}],
            [{"title": "WRC Generations: Fully Loaded Edition",
              "until": "2026-12-22", "url": ""}])
        self.assertEqual(len(merged), 1, "the two spellings must join, not duplicate")
        promise = merged[0]["promise"]
        self.assertEqual(promise["until"], "2026-12-20", "the earlier date is used")
        self.assertEqual(promise["label"], P.HAND_LABEL)
        self.assertEqual(len(promise["others"]), 1)
        self.assertEqual(promise["others"][0]["until"], "2026-12-22")
        self.assertEqual(promise["others"][0]["label"], P.TRACKER_LABEL)

    def test_tracker_without_a_date_says_so_and_stays_unknown(self):
        rows = [luna_row("Azul", P.unknown_promise("no date"))]
        merged, count = sources.merge_luna_rows(
            rows, [], [{"title": "Azul", "until": None, "url": ""}])
        self.assertEqual(count, 0)
        self.assertEqual(merged[0]["promise"]["kind"], "unknown")
        self.assertIn("no leaving date either", merged[0]["note"])

    def test_tracker_adds_a_game_no_other_source_lists(self):
        merged, count = sources.merge_luna_rows(
            [], [], [{"title": "Some Game", "until": "2026-12-30",
                      "url": "https://gamescriptions.com/game/1"}])
        self.assertEqual(count, 1)
        self.assertEqual(merged[0]["title"], "Some Game")
        self.assertEqual(merged[0]["url"], "https://gamescriptions.com/game/1")
        self.assertEqual(merged[0]["promise"]["label"], P.TRACKER_LABEL)


class TestDataRules(unittest.TestCase):
    def test_epic_placeholder_is_dropped(self):
        self.assertTrue(sources.is_epic_placeholder("Mystery Game 2 - Holiday Sale 2026"))
        self.assertTrue(sources.is_epic_placeholder("mystery game 1"))

    def test_a_real_title_is_not_a_placeholder(self):
        self.assertFalse(sources.is_epic_placeholder("Skull and Bones Deluxe Edition"))
        self.assertFalse(sources.is_epic_placeholder("Mystery Dungeon"))
        self.assertFalse(sources.is_epic_placeholder(""))

    def test_a_pack_is_not_a_free_game(self):
        self.assertFalse(sources.is_free_game("dlc"))
        self.assertFalse(sources.is_free_game("bundle"))
        self.assertFalse(sources.is_free_game("music"))
        self.assertTrue(sources.is_free_game("game"))
        self.assertTrue(sources.is_free_game(None))


class TestOtherParsers(unittest.TestCase):
    def test_xbox_editions_collapse(self):
        entries = [
            ("Century: Age of Ashes", "A1"),
            ("Century: Age of Ashes - Champion's Edition", "A2"),
            ("Century: Age of Ashes - Elite Sentry Edition", "A3"),
            ("Call of Duty: Modern Warfare II", "B1"),
            ("Call of Duty: Modern Warfare III", "B2"),
        ]
        collapsed = sources.collapse_editions(entries)
        titles = [title for title, _ in collapsed]
        self.assertEqual(len(collapsed), 3)
        self.assertIn("Century: Age of Ashes", titles)
        self.assertIn("Call of Duty: Modern Warfare II", titles)
        self.assertIn("Call of Duty: Modern Warfare III", titles)

    def test_xbox_ids(self):
        page = '<script>{"products":["BT5P2X999VH2","9NNFG8BQRCXL","BT5P2X999VH2"]}</script>'
        self.assertEqual(sources.parse_xbox_ids(page),
                         ["BT5P2X999VH2", "9NNFG8BQRCXL"])

    def test_xbox_ids_from_every_array(self):
        page = ('{"products":["BT5P2X999VH2"]}'
                '{"products":["9NNFG8BQRCXL","9P4837D6TSFD"]}')
        self.assertEqual(sources.parse_xbox_ids(page),
                         ["BT5P2X999VH2", "9NNFG8BQRCXL", "9P4837D6TSFD"])

    def test_steam_search(self):
        fragment = ('<a href="x" data-ds-appid="4355450" onmouseover="y">'
                    '<span class="title">Dying Light: The Beast - Essentials</span>')
        self.assertEqual(sources.parse_steam_search(fragment),
                         [("4355450", "Dying Light: The Beast - Essentials")])

    def test_ps_monthly_window_and_titles(self):
        body = ("<p>Available from Tuesday, December 1 to Monday January 4.</p>"
                "<p><strong>Tony Hawk’s Pro Skater 3+4</strong> | PS5, PS4</p>"
                "<p><strong>Amnesia: The Bunker</strong> | PS4</p>")
        rows = sources.parse_ps_monthly(
            body, "PlayStation Plus Monthly Games for December: X", TODAY)
        self.assertEqual([r["title"] for r in rows],
                         ["Tony Hawk’s Pro Skater 3+4", "Amnesia: The Bunker"])
        self.assertEqual(rows[0]["promise"]["until"], "2027-01-04")
        self.assertEqual(rows[0]["joined"], "2026-12-01")

    def test_ps_falls_back_to_post_title(self):
        body = "<p>No window sentence here.</p>"
        rows = sources.parse_ps_monthly(
            body, "PlayStation Plus Monthly Games for May: Game One, Game Two", TODAY)
        self.assertEqual([r["title"] for r in rows], ["Game One", "Game Two"])
        self.assertEqual(rows[0]["promise"]["kind"], "unknown")


class TestStaleMerge(unittest.TestCase):
    def test_failed_source_keeps_last_good_rows(self):
        import fetch_free_games as fetcher
        previous = {
            "rows": [{"service_key": "luna", "title": "Old", "promise": {}}],
            "sources": [{"key": "luna", "last_good": "2026-12-05"}],
        }
        results = {"luna": {"rows": [], "meta": {
            "key": "luna", "ok": False, "stale": True, "count": 0,
            "last_good": None, "note": "", "error": "boom"}}}
        merged = fetcher.merge_stale(results, previous)
        self.assertEqual([r["title"] for r in merged["luna"]["rows"]], ["Old"])
        self.assertEqual(merged["luna"]["meta"]["count"], 1)
        self.assertEqual(merged["luna"]["meta"]["last_good"], "2026-12-05")
        self.assertTrue(merged["luna"]["meta"]["stale"])

    def test_healthy_source_is_left_alone(self):
        import fetch_free_games as fetcher
        results = {"epic": {"rows": [{"service_key": "epic"}], "meta": {
            "key": "epic", "ok": True, "stale": False, "count": 1,
            "last_good": "2026-12-12", "note": "", "error": ""}}}
        merged = fetcher.merge_stale(results, {"rows": [], "sources": []})
        self.assertEqual(merged["epic"]["meta"]["count"], 1)
        self.assertFalse(merged["epic"]["meta"]["stale"])


class TestRender(unittest.TestCase):
    def data(self, rows):
        metas = [{
            "key": "luna", "name": "Amazon Luna", "source": "Amazon post",
            "url": "https://luna.amazon.com/", "reliability": "additions only",
            "count": len(rows), "fetched": "2026-12-12", "last_good": "2026-12-12",
            "ok": True, "stale": False, "error": "", "note": "",
            "tier": "Prime", "section": True, "third_party": False,
        }]
        return {"built": "2026-12-12T00:00:00+00:00", "date": "2026-12-12",
                "sources": metas, "rows": rows}

    def test_deadline_line_carries_year_days_and_cost(self):
        rows = [row("Dated", until="2026-12-15")]
        page = render.render_page(self.data(rows), rows, TODAY, "Play Soon.", 1)
        self.assertIn("leaves 15 Dec 2026", page)
        self.assertIn("3 days left", page)
        self.assertIn("included with Prime", page)
        self.assertIn("Play Soon.", page)

    def test_page_never_says_unknown(self):
        rows = [row("Dated", until="2026-12-15"), row("Undated", kind="unknown")]
        page = render.render_page(self.data(rows), rows, TODAY, "x", 1)
        self.assertNotIn("unknown", page.lower())
        self.assertIn("No end date", page)

    def test_no_end_rows_are_one_compact_list_not_cards(self):
        rows = [row(f"Free game {index:03d}", kind="unknown") for index in range(40)]
        page = render.render_page(self.data(rows), [], TODAY, "x", 0)
        self.assertEqual(page.count('<p class="compact">'), 1)
        self.assertNotIn('<li class="row', page)
        self.assertIn("Free game 000", page)

    def test_build_timestamp_is_not_on_the_page(self):
        rows = [row("Dated", until="2026-12-15")]
        page = render.render_page(self.data(rows), rows, TODAY, "x", 1)
        self.assertNotIn("2026-12-12T", page)
        self.assertIn("Checked 12 Dec 2026", page)

    def test_a_game_that_has_not_started_does_not_leave(self):
        upcoming = row("Next Week", until="2026-12-18")
        upcoming["joined"] = "2026-12-18"
        page = render.render_page(self.data([upcoming]), [upcoming], TODAY, "x", 1)
        self.assertIn("free from 18 Dec 2026", page)
        self.assertIn("starts in 6 days", page)
        self.assertNotIn("leaves 18 Dec 2026", page)

    def test_month_promise_says_so(self):
        rows = [row("Later", kind="month", month="2027-01")]
        page = render.render_page(self.data(rows), rows, TODAY, "x", 1)
        self.assertIn("leaves January 2027", page)
        self.assertIn("a month promise", page)

    def test_under_a_week_is_flagged(self):
        rows = [row("Soon", until="2026-12-15")]
        page = render.render_page(self.data(rows), rows, TODAY, "x", 1)
        self.assertIn("under a week", page)

    def test_seven_days_is_not_called_under_a_week(self):
        rows = [row("A week", until="2026-12-19")]
        page = render.render_page(self.data(rows), rows, TODAY, "x", 1)
        self.assertIn("7 days left", page)
        self.assertNotIn("under a week", page)

    def test_gone_row_says_left_and_how_long_ago(self):
        rows = [row("Gone", until="2026-12-01")]
        page = render.render_page(self.data(rows), rows, TODAY, "x", 1)
        self.assertIn("left 1 Dec 2026", page)
        self.assertIn("11 days ago", page)
        self.assertIn("gone", page)

    def test_stale_source_is_shown(self):
        data = self.data([row("A", until="2026-12-15")])
        data["sources"][0].update(stale=True, last_good="2026-12-05")
        page = render.render_page(data, [], TODAY, "x", 0)
        self.assertIn("last good 2026-12-05", page)

    def test_third_party_row_carries_its_label(self):
        rows = [row("Tracked", until="2026-12-15", origin="third-party",
                    label=P.TRACKER_LABEL)]
        page = render.render_page(self.data(rows), rows, TODAY, "x", 1)
        self.assertIn("third party", page)
        self.assertIn("GameScriptions tracker", page)

    def test_hand_record_is_named_as_such(self):
        rows = [row("Handled", until="2026-12-15", origin="third-party",
                    label=P.HAND_LABEL)]
        page = render.render_page(self.data(rows), rows, TODAY, "x", 1)
        self.assertIn("third party", page)
        self.assertIn("your CSV record", page)

    def test_published_row_is_not_labelled_third_party(self):
        rows = [row("Sony", service="PlayStation Plus", until="2026-12-15")]
        page = render.render_page(self.data(rows), rows, TODAY, "x", 1)
        self.assertNotIn("third party", page)

    def test_disagreement_shows_both_dates_and_both_sources(self):
        promise = P.reconcile([
            P.day_promise("2026-12-20", origin="third-party", label=P.HAND_LABEL),
            P.day_promise("2026-12-22", origin="third-party", label=P.TRACKER_LABEL),
        ])
        rows = [luna_row("WRC Generations", promise)]
        page = render.render_page(self.data(rows), [], TODAY, "x", 0)
        self.assertIn("your CSV record says 20 Dec", page)
        self.assertIn("GameScriptions tracker says 22 Dec", page)
        self.assertIn("earlier date is used", page)
        self.assertIn("Both are shown", page)

    def test_title_is_escaped(self):
        rows = [row("Tom & Jerry <script>", until="2026-12-15")]
        page = render.render_page(self.data(rows), rows, TODAY, "x", 1)
        self.assertNotIn("<script>", page)
        self.assertIn("Tom &amp; Jerry &lt;script&gt;", page)


if __name__ == "__main__":
    unittest.main()
