# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import re
import unittest
import xml.etree.ElementTree as ElementTree

from scaffolded import Scaffolded
from ssss.common.md import iso_moment, iso_moment_with_offset, readable_date, rss_date


class Moments(unittest.TestCase):
    def test_a_time_is_kept(self):
        for written, machine, shown in (
                ("2026-12-23 23:19+01:00", "2026-12-23T23:19+01:00", "2026-12-23 23:19"),
                ("2026-12-23 23:19 +01:00", "2026-12-23T23:19+01:00", "2026-12-23 23:19"),
                ("2026-12-23T23:19:45Z", "2026-12-23T23:19:45+00:00", "2026-12-23 23:19"),
                ("2026-12-23 12:30", "2026-12-23T12:30", "2026-12-23 12:30"),
                ("2026-7-9 8:05", "2026-07-09T08:05", "2026-07-09 08:05"),
                ("2026-11-05 23.19", "2026-11-05T23:19", "2026-11-05 23:19"),
                ("2026-11-05 8:05:07.5 +0100", "2026-11-05T08:05:07+01:00", "2026-11-05 08:05"),
                ("5 Nov 2026 10.30", "2026-11-05T10:30", "5 Nov 2026 10.30"),
                (["2026-12-23 12:30", "again"], "2026-12-23T12:30", "2026-12-23 12:30"),
                ("Wed, 29 Jul 2026 10:00:00 +0200", "2026-07-29T10:00+02:00", "Wed, 29 Jul 2026 10:00:00 +0200")):
            with self.subTest(written=written):
                self.assertEqual((iso_moment(written), readable_date(written)), (machine, shown))

    def test_a_date_without_a_time_is_as_before(self):
        for written, machine in (("2026-12-23", "2026-12-23"), ("2026-7-9", "2026-07-09"), ("July 29, 2026", "2026-07-29"),
                                 ("29 Jul 2026", "2026-07-29"), ("soon", "")):
            with self.subTest(written=written):
                self.assertEqual((iso_moment(written), readable_date(written)), (machine, written))

    def test_a_time_that_does_not_exist_is_left_as_text(self):
        for written in ("2026-12-23 in the evening", "2026-12-23 24:00", "2026-12-23 23", "2026-12-23 10:75"):
            with self.subTest(written=written):
                self.assertEqual((iso_moment(written), readable_date(written)), ("2026-12-23", written))

    def test_a_number_that_is_too_large_is_no_date(self):
        for written in ("7 Mar 99999999999 09:05", "7 Mar 2026 09:05 +9999999999999", "99999999999 Mar 2026 09:05",
                        "7 Mar 2026 99999999999:05"):
            with self.subTest(written=written):
                self.assertEqual((iso_moment(written), readable_date(written), rss_date(written)), ("", written, ""))

    def test_a_time_in_the_first_or_last_year_is_only_a_day(self):
        for written, day in (("0001-01-01 00:00+14:00", "0001-01-01"), ("9999-12-31 23:59-12:00", "9999-12-31"),
                             ("31 Dec 9999 23:59 -1200", "9999-12-31")):
            with self.subTest(written=written):
                self.assertEqual(iso_moment(written), day)

    def test_an_offset_that_no_place_has_is_no_time_in_any_form(self):
        self.assertEqual(iso_moment("7 Mar 2026 09:05 +2000"), "2026-03-07")

    def test_no_date_is_no_text(self):
        for nothing in (None, "", []):
            self.assertEqual((iso_moment(nothing), readable_date(nothing), rss_date(nothing)), ("", "", ""))

    def test_a_sitemap_only_takes_a_time_with_an_offset(self):
        self.assertEqual(iso_moment_with_offset("2026-12-23 23:19+01:00"), "2026-12-23T23:19+01:00")
        self.assertEqual(iso_moment_with_offset("2026-12-23 23:19"), "2026-12-23")
        self.assertEqual(iso_moment_with_offset("2026-12-23"), "2026-12-23")
        self.assertEqual(iso_moment_with_offset("soon"), "")

    def test_a_feed_takes_a_time_without_an_offset_as_utc(self):
        self.assertEqual(rss_date("2026-12-23 8:05"), "Wed, 23 Dec 2026 08:05:00 +0000")

    def test_an_offset_that_no_place_has_is_no_time(self):
        for period in ("2026-12-23 18:00-21", "2026-12-23 18:00-21:00", "2026-12-23 08:00+15"):
            self.assertEqual((iso_moment(period), readable_date(period)), ("2026-12-23", period))
        for furthest in ("2026-12-23T18:00-12:00", "2026-12-23T18:00+14:00"):
            self.assertEqual(iso_moment(furthest), furthest)

    def test_an_offset_has_at_most_59_minutes(self):
        for clock in ("+01:99", "+0199", "+01:60", "-0160"):
            for written in ("2026-12-23 08:00" + clock, "2026-12-23T08:00:30 " + clock, "Wed, 23 Dec 2026 08:00:00 " + clock,
                            "23 Dec 2026 08:00 " + clock + " (CET)"):
                with self.subTest(written=written):
                    self.assertEqual(iso_moment(written), "2026-12-23")
                    self.assertEqual(rss_date(written), "Wed, 23 Dec 2026 00:00:00 +0000")
        self.assertEqual(iso_moment("2026-12-23 08:00+01:59"), "2026-12-23T08:00+01:59")
        self.assertEqual(iso_moment("Wed, 23 Dec 2026 08:00:00 -0159"), "2026-12-23T08:00-01:59")

    def test_an_offset_can_be_in_whole_hours(self):
        self.assertEqual(rss_date("2026-12-23 8:05+02"), "Wed, 23 Dec 2026 08:05:00 +0200")
        self.assertEqual(iso_moment("2026-12-23T08:05-08"), "2026-12-23T08:05-08:00")


class WithDates(Scaffolded):
    def post(self, name, *lines):
        self.page("blog/" + name + ".md", "\n".join(("Title: " + name, *lines, "", "Text", "")))


HOW_TO_WRITE_IT = ". Write it as 2026-12-24 or 2026-12-24 18:00"


class Unreadable(WithDates):
    def warnings_for(self, front_matter, name="blog/tea.md"):
        self.page(name, front_matter + "\n\nTea\n")
        result = self.ssss()
        (self.root / "site/source" / name).unlink()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return [line for line in result.stderr.splitlines() if "can't be read" in line]

    def test_a_date_that_does_not_exist_is_warned_about_on_every_page(self):
        for written in ("soon", "2026-02-30", "9999-99-99", "2026/12/24"):
            for name in ("blog/tea.md", "tea.md", "blog/old/tea.md"):
                self.assertEqual(self.warnings_for("Date: " + written, name),
                                 [name + ": Date can't be read, so it doesn't count: " + written
                                  + HOW_TO_WRITE_IT])

    def test_a_time_that_does_not_exist_is_warned_about(self):
        for written in ("2026-12-20 10:00+01:99", "2026-12-20 25:00", "2026-12-20 soon", "20 Dec 2026 10:00 +0199",
                        "December 24, 2026 6:00 PM", "Thu, 24 Dec 2026 18:00:00 +01:00", "24 Dec 2026 18:00 CET",
                        "24 Dec 2026 18:00 +1", "24 Dec 2026 18:00 - 20:00"):
            self.assertEqual(self.warnings_for("Date: " + written),
                             ["blog/tea.md: the time in Date can't be read as it is written: " + written + HOW_TO_WRITE_IT])

    def test_each_date_of_a_page_is_warned_about_once(self):
        self.assertEqual(len(self.warnings_for("Date: soon\nUpdated: later")), 2)

    def test_what_can_be_read_is_not_warned_about(self):
        for written in ("24 Dec 2026 18:00", "24 Dec 2026 18:00:30 GMT", "24 Dec 2026 18:00 EST", "24 Dec 2026 18:00 Z",
                        "December 24, 2026 18:00", "2026-1-2", "2026-01-02 9.05", "2026-01-02T09:05:30Z",
                        "Fri, 02 Jan 2026 09:05:00 +0100",
                        "January 2, 2026", "yes", "no", ""):
            self.assertEqual(self.warnings_for("Date: " + written + "\nUpdated: " + written), [], written)

    def test_a_page_that_is_not_published_is_not_warned_about(self):
        self.assertEqual(self.warnings_for("Date: soon", "blog/_draft.md"), [])


class EndOfTime(WithDates):
    def test_a_changed_post_from_there_never_stops_the_build(self):
        for written in ("0001-01-01 00:00+14:00", "9999-12-31 23:59-12:00"):
            with self.subTest(written=written):
                for text in ("Text", "Other text"):
                    self.page("blog/a.md", "Date: " + written + "\nUpdated: yes\n\n" + text + "\n")
                    self.build()


class TimeOfDay(WithDates):
    def test_a_post_shows_and_tells_its_time(self):
        self.post("late", "Date: 2026-12-23 23:19+01:00", "Topics: T")
        built = self.build("--agent-ready")
        page = self.text(built, "blog/late.html")
        self.assertIn('<time datetime="2026-12-23T23:19+01:00">2026-12-23 23:19</time>', page)
        self.assertIn('<meta property="article:published_time" content="2026-12-23T23:19+01:00">', page)
        self.assertIn("date: 2026-12-23T23:19+01:00", self.text(built, "blog/late.md"))
        for lists in ("blog/index.html", "blog/topics/t.html"):
            self.assertIn("late</a> &mdash; 2026-12-23 23:19</li>", self.text(built, lists))

    def test_the_latest_post_of_a_day_is_first(self):
        self.page("blog/index.md", '{% for post in posts("blog") %}{{ post.title }} {% endfor %}')
        self.page("blog/first-post.md", "Title: undated\n\nText\n")
        self.post("a", "Date: 2026-12-23 08:00+01:00")
        self.post("b", "Date: 2026-12-23 23:19+01:00")
        self.post("c", "Date: 2026-12-23 12:30")
        self.post("d", "Date: 2026-12-23")
        self.post("e", "Date: 2026-12-24 00:10+14:00")
        self.assertIn("e b c a d undated", self.text(self.build(), "blog/index.html"))

    def test_the_order_within_a_day_is_the_one_that_the_reader_sees(self):
        self.page("blog/index.md", '{% for post in posts("blog") %}{{ post.title }} {% endfor %}')
        self.post("early", "Date: 2026-12-20 09:30")
        self.post("late", "Date: 2026-12-20 10:00+01:00")
        self.post("latest", "Date: 2026-12-20 10:30-08:00")
        self.assertIn("latest late early", self.text(self.build(), "blog/index.html"))


class Filters(WithDates):
    def test_every_kind_of_file_has_them(self):
        shown = "{{ '2026-7-9 8:05' | iso_date }} {{ '2026-7-9 8:05' | iso_moment }} {{ '2026-7-9 8:05' | readable_date }}"
        for name in ("page.md", "page.txt", "_templates/__other.j2", "_templates/sitemap.xml.j2"):
            self.page(name, shown)
        self.page("other.md", "Text\n")
        built = self.build()
        for name in ("page.html", "page.txt", "other.html", "sitemap.xml"):
            self.assertIn("2026-07-09 2026-07-09T08:05 2026-07-09 08:05", self.text(built, name))


class Updated(WithDates):
    def test_a_post_shows_and_tells_when_it_was_updated(self):
        self.post("a", "Date: 2026-12-23", "Updated: 2026-12-24 07:30+01:00\n    again")
        built = self.build("--agent-ready")
        page = self.text(built, "blog/a.html")
        self.assertIn('<span>updated <time datetime="2026-12-24T07:30+01:00">2026-12-24 07:30</time></span>', page)
        self.assertIn('<meta property="article:modified_time" content="2026-12-24T07:30+01:00">', page)
        self.assertIn("updated: 2026-12-24T07:30+01:00", self.text(built, "blog/a.md"))

    def test_the_sitemap_tells_when_any_page_was_updated(self):
        self.post("a", "Updated: 2026-12-24 07:30")
        self.page("about.md", "Updated: 2026-12-24 07:30+01:00\n\n# About\n")
        self.page("soon.md", "Updated: soon\n\n# Soon\n")
        built = self.build()
        found = re.findall(r"<loc>\S+/([^/]+)</loc>\s*<lastmod>(.*?)</lastmod>", self.text(built, "sitemap.xml"))
        self.assertEqual(found, [("about.html", "2026-12-24T07:30+01:00"), ("a.html", "2026-12-24")])
        self.assertNotIn("updated", self.text(built, "soon.html"))
        self.assertNotIn("modified_time", self.text(built, "about.html"))

    def test_an_updated_post_is_neither_moved_nor_new(self):
        self.post("old", "Date: 2026-01-01", "Updated: 2026-12-24")
        self.post("new", "Date: 2026-05-01")
        built = self.build()
        listed = self.text(built, "blog/index.html")
        self.assertLess(listed.index("new.html"), listed.index("old.html"))
        items = ElementTree.fromstring(built["rss.xml"]).iter("item")
        dates = {item.findtext("title"): item.findtext("pubDate") for item in items}
        self.assertEqual(dates["old"], "Thu, 01 Jan 2026 00:00:00 +0000")

    def test_a_template_can_list_it(self):
        self.post("a", "Date: 2026-01-01", "Updated: 2026-12-24")
        self.page("list.md", '{% for post in posts("blog") if post.updated %}{{ post.updated | readable_date }}{% endfor %}')
        self.assertIn("<p>2026-12-24</p>", self.text(self.build(), "list.html"))
