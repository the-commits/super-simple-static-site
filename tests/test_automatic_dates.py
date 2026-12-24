# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import re
import resource
from datetime import datetime

import yaml
from scaffolded import Scaffolded
from ssss.common.md import parse_moment
from ssss.generate.dates import keep_dates, read_dates
from ssss.render import AutomaticDates

EARLIER = "2026-01-02 03:04+01:00"
A_MOMENT = re.compile(r"\d{4}-\d\d-\d\d \d\d:\d\d[+-]\d\d:\d\d")


class WithAutomaticDates(Scaffolded):
    def setUp(self):
        super().setUp()
        self.file = self.root / "ssss.dates.yml"
        self.file.unlink(missing_ok=True)
        self.settings(dates={"published": True, "updated": True})
        self.page("_templates/blog.j2", "{{ date }}|{{ updated }}")
        self.page("_templates/default.j2", "{{ date }}|{{ updated }}")

    def dates(self):
        return yaml.safe_load(self.file.read_text(encoding="utf-8"))

    def shown(self, name, *args):
        return self.text(self.build(*args), name).split("|")

    def assert_now(self, written):
        self.assertRegex(written, A_MOMENT)
        self.assertLess(abs((datetime.now().astimezone() - parse_moment(written)).total_seconds()), 180)

    def move(self, before, after):
        (self.root / "site/source" / before).rename(self.root / "site/source" / after)

    def published_earlier(self, *names):
        dates = self.dates()
        for name in names:
            dates[name]["published"] = EARLIER
        self.file.write_text(yaml.safe_dump(dates), encoding="utf-8")


class Published(WithAutomaticDates):
    def test_a_post_is_published_when_it_is_built_the_first_time(self):
        self.page("blog/new.md", "# New\n")
        published, updated = self.shown("blog/new.html")
        self.assert_now(published)
        self.assertEqual(updated, "")
        self.published_earlier("blog/new.md")
        self.assertEqual(self.shown("blog/new.html"), [EARLIER, ""])

    def test_the_date_reaches_lists_feed_and_sitemap(self):
        self.page("blog/first-post.md", "Date: 2026-01-01\n\nText\n")
        self.page("blog/new.md", "Title: New\n\nText\n")
        self.page("blog/index.md", '{% for post in posts("blog") %}[{{ post.title }} {{ post.date | iso_date }}]{% endfor %}')
        self.page("_templates/blog.j2", "{{ content }}")
        self.build()
        self.published_earlier("blog/new.md")
        self.page("blog/new.md", "Title: New\n\nOther text\n")
        built = self.build("--agent-ready")
        updated = parse_moment(self.dates()["blog/new.md"]["updated"]).isoformat(timespec="minutes")
        self.assertIn("<lastmod>" + updated + "</lastmod>", self.text(built, "sitemap.xml"))
        self.assertIn("[New 2026-01-02][First Post 2026-01-01]", self.text(built, "blog/index.html"))
        self.assertIn("<pubDate>Fri, 02 Jan 2026 03:04:00 +0100</pubDate>", self.text(built, "rss.xml"))
        self.assertIn("date: 2026-01-02T03:04+01:00", self.text(built, "blog/new.md"))

    def test_a_written_date_wins(self):
        self.page("blog/old.md", "Date: 2025-05-05\nUpdated: 2025-06-06\n\nText\n")
        self.assertEqual(self.shown("blog/old.html"), ["2025-05-05", "2025-06-06"])
        self.page("blog/old.md", "Date: 2025-05-05\nUpdated: 2025-06-06\n\nOther text\n")
        self.assertEqual(self.shown("blog/old.html"), ["2025-05-05", "2025-06-06"])

    def test_other_pages_have_none_unless_they_ask(self):
        self.page("about.md", "# About\n")
        self.page("news.md", "Date: yes\n\n# News\n")
        self.page("blog/tagged.md", "Topics: T\n\nText\n")
        built = self.build()
        for name in ("index.html", "about.html", "blog/index.html"):
            self.assertEqual(self.text(built, name), "|")
        self.assert_now(self.text(built, "news.html").split("|")[0])
        self.assertEqual(sorted(self.dates()), ["blog/first-post.md", "blog/tagged.md", "news.md"])


class YesAndNo(WithAutomaticDates):
    def test_a_page_can_say_no(self):
        self.page("blog/a.md", "Date: no\nUpdated: no\n\nText\n")
        self.assertEqual(self.shown("blog/a.html"), ["", ""])
        self.assertNotIn("blog/a.md", self.dates())
        self.settings(site={"url": "https://example.com", "date": "2019-01-01", "updated": "2020-01-01"})
        self.assertEqual(self.shown("blog/a.html"), ["", ""])

    def test_a_page_can_say_yes_when_the_site_says_no(self):
        self.settings(dates={"published": False, "updated": False})
        self.page("blog/a.md", "Date: yes\nUpdated: true\n\nText\n")
        self.page("blog/b.md", "Text\n")
        built = self.build()
        self.assert_now(self.text(built, "blog/a.html").split("|")[0])
        self.assertEqual(self.text(built, "blog/b.html"), "|")
        self.assertEqual(list(self.dates()), ["blog/a.md"])

    def test_each_field_has_a_choice_of_its_own(self):
        self.settings(dates={"updated": True})
        self.page("blog/a.md", "Text\n")
        self.assertEqual(self.shown("blog/a.html"), ["", ""])
        self.page("blog/a.md", "Other text\n")
        published, updated = self.shown("blog/a.html")
        self.assertEqual(published, "")
        self.assert_now(updated)

    def test_nothing_happens_until_someone_asks(self):
        settings = yaml.safe_load((self.root / "ssss.yml").read_text(encoding="utf-8"))
        del settings["dates"]
        (self.root / "ssss.yml").write_text(yaml.safe_dump(settings), encoding="utf-8")
        self.page("blog/a.md", "Text\n")
        self.page("blog/b.md", "Date: no\n\nText\n")
        self.assertEqual(self.shown("blog/a.html"), ["", ""])
        self.assertEqual(self.shown("blog/b.html"), ["", ""])
        self.assertFalse(self.file.exists())

    def test_a_new_site_has_them_on(self):
        self.assertIn("dates:\n  published: true\n  updated: true\n", self.ssss_of_a_new_site())

    def ssss_of_a_new_site(self):
        (self.root / "ssss.yml").unlink()
        self.assertEqual(self.ssss("--init").returncode, 0)
        return (self.root / "ssss.yml").read_text(encoding="utf-8")


class Updated(WithAutomaticDates):
    def changed(self, before, after):
        self.page("blog/a.md", before)
        self.build()
        self.published_earlier("blog/a.md")
        self.page("blog/a.md", after)
        return self.shown("blog/a.html")

    def test_changing_the_text_updates_a_post(self):
        for before, after in (("Text\n", "Other text\n"), ("Title: A\n\nText\n", "Title: B\n\nText\n"),
                              ("Description: A\n\nText\n", "Description: B\n\nText\n")):
            with self.subTest(after=after):
                self.file.unlink(missing_ok=True)
                published, updated = self.changed(before, after)
                self.assertEqual(published, EARLIER)
                self.assert_now(updated)
                self.assertEqual(self.shown("blog/a.html"), [published, updated])

    def test_nothing_else_updates_a_post(self):
        for before, after in (("Text\n", "Text\n\n\n"), ("Topics: A\npriority: 1\n\nText\n", "Topics: B\n\nText\n"),
                              ("Text\r\nmore\r\n", "Text\nmore\n"), ("Text\n", "Updated: yes\n\nText\n")):
            with self.subTest(after=after):
                self.file.unlink(missing_ok=True)
                self.assertEqual(self.changed(before, after), [EARLIER, ""])
        self.page("_templates/blog.j2", "new {{ date }}|{{ updated }}")
        self.assertEqual(self.shown("blog/a.html"), ["new " + EARLIER, ""])

    def test_a_change_on_the_day_of_publishing_is_no_update(self):
        for published, changed, updated in (("2026-03-01 08:00+01:00", "2026-03-01 23:59+01:00", None),
                                            ("2026-03-01 23:59+01:00", "2026-03-02 00:00+01:00", "2026-03-02 00:00+01:00"),
                                            ("2026-03-01 19:10-12:00", "2026-03-02 21:10+14:00", None)):
            with self.subTest(changed=changed):
                known = self.dated_at(published, {}, "Text")
                known = self.dated_at(changed, known, "Text without a typo")
                self.assertEqual(known["blog/a.md"].get("updated"), updated)
                known = self.dated_at("2026-04-01 08:00+01:00", known, "Text without a typo")
                self.assertEqual(known["blog/a.md"].get("updated"), updated)

    def dated_at(self, moment, known, words):
        dates = AutomaticDates(known, {"published": True, "updated": True}, now=parse_moment(moment))
        dates.dated("blog/a.md", {}, lambda: words)
        return dates.kept()

    def test_it_is_never_before_the_day_of_publishing(self):
        self.changed("Text\n", "Other text\n")
        dates = self.dates()
        dates["blog/a.md"]["updated"] = "2026-02-03 10:00+01:00"
        self.file.write_text(yaml.safe_dump(dates), encoding="utf-8")
        self.assertEqual(self.shown("blog/a.html"), [EARLIER, "2026-02-03 10:00+01:00"])
        self.page("blog/a.md", "Date: 2026-02-04\n\nOther text\n")
        self.assertEqual(self.shown("blog/a.html"), ["2026-02-04", ""])

    def test_a_post_with_a_written_date_is_updated_too(self):
        self.page("blog/a.md", "Date: 2025-05-05\n\nText\n")
        self.build()
        self.page("blog/a.md", "Date: 2025-05-05\n\nOther text\n")
        published, updated = self.shown("blog/a.html")
        self.assertEqual(published, "2025-05-05")
        self.assert_now(updated)


class TheFile(WithAutomaticDates):
    def test_it_is_written_only_when_something_changes(self):
        self.assertIn("ssss.dates.yml", self.ssss().stderr)
        before = self.file.stat().st_mtime_ns
        self.assertNotIn("ssss.dates.yml", self.ssss().stderr)
        self.assertEqual(self.file.stat().st_mtime_ns, before)

    def test_a_post_that_moves_keeps_its_date(self):
        self.page("blog/a.md", "Text\n")
        self.build()
        self.published_earlier("blog/a.md")
        self.move("blog/a.md", "blog/b.md")
        self.assertEqual(self.shown("blog/b.html"), [EARLIER, ""])
        self.assertNotIn("blog/a.md", self.dates())

    def test_changing_only_the_case_of_a_name_keeps_the_date(self):
        self.page("blog/hello.md", "Text\n")
        with_other_case = {"blog/Hello.md": {"text": self.mark_of("Text"), "published": EARLIER}}
        dates = AutomaticDates(with_other_case, {"published": True}, self.root / "site/source")
        self.assertEqual(dates.dated("blog/hello.md", {}, lambda: "Text"), {"date": EARLIER})

    def mark_of(self, words):
        dates = AutomaticDates({}, {"published": True})
        dates.dated("blog/a.md", {}, lambda: words)
        return dates.kept()["blog/a.md"]["text"]

    def test_two_moved_posts_with_the_same_text_keep_a_date_each(self):
        for name in ("a", "b"):
            self.page("blog/" + name + ".md", "Soon\n")
        self.build()
        self.published_earlier("blog/a.md")
        self.move("blog/a.md", "blog/c.md")
        self.move("blog/b.md", "blog/d.md")
        built = self.build()
        self.assertEqual(self.text(built, "blog/c.html"), EARLIER + "|")
        self.assertNotEqual(self.text(built, "blog/d.html"), EARLIER + "|")

    def test_a_post_that_is_away_for_a_while_keeps_its_date(self):
        self.page("blog/a.md", "Text\n")
        self.build()
        self.published_earlier("blog/a.md")
        self.move("blog/a.md", "blog/_a.md")
        self.build()
        self.move("blog/_a.md", "blog/a.md")
        self.assertEqual(self.shown("blog/a.html"), [EARLIER, ""])

    def test_a_post_that_moves_while_the_site_says_no_keeps_its_date(self):
        self.page("blog/a.md", "Text\n")
        self.build()
        self.published_earlier("blog/a.md")
        self.settings(dates={"published": False, "updated": False})
        self.move("blog/a.md", "blog/b.md")
        self.build()
        self.settings(dates={"published": True, "updated": True})
        self.assertEqual(self.shown("blog/b.html"), [EARLIER, ""])

    def test_a_save_that_stops_halfway_leaves_the_old_file(self):
        old = {"blog/a.md": {"text": "a", "published": EARLIER}}
        keep_dates(self.file, old)
        self.addCleanup(resource.setrlimit, resource.RLIMIT_FSIZE, resource.getrlimit(resource.RLIMIT_FSIZE))
        resource.setrlimit(resource.RLIMIT_FSIZE, (20, resource.getrlimit(resource.RLIMIT_FSIZE)[1]))
        with self.assertLogs("ssss.generate.dates", "WARNING"):
            keep_dates(self.file, old | {"blog/b.md": {"text": "b", "published": EARLIER}})
        self.assertEqual(read_dates(self.file), old)
        self.assertEqual(list(self.root.glob(".*")), [])

    def test_a_copy_is_a_new_post(self):
        self.page("blog/a.md", "Text\n")
        self.build()
        self.published_earlier("blog/a.md")
        self.page("blog/b.md", "Text\n")
        self.assert_now(self.shown("blog/b.html")[0])

    def test_turning_it_off_forgets_nothing(self):
        self.build()
        before = self.dates()
        self.settings(dates={"published": False, "updated": False})
        self.build()
        self.assertEqual(self.dates(), before)

    def test_it_is_not_a_page(self):
        self.build()
        self.settings(source=".", output="build")
        self.page("../../index.md", "# Home\n")
        self.assertEqual(self.ssss().returncode, 0)
        self.assertEqual(list((self.root / "build").glob("*.yml")), [])

    def test_it_is_named_after_the_settings(self):
        (self.root / "ssss.yml").rename(self.root / "other.yml")
        self.build("-c", "other.yml")
        self.assertTrue((self.root / "other.dates.yml").exists())

    def test_a_build_that_fails_dates_nothing(self):
        self.page("blog/a.md", "{{ nothing.at.all }}\n")
        self.assertEqual(self.ssss().returncode, 1)
        self.assertFalse(self.file.exists())

    def test_a_directory_that_cannot_be_written_to_gives_a_warning(self):
        self.file.mkdir()
        self.assertEqual(self.ssss().returncode, 1)
        self.file.rmdir()
        self.root.chmod(0o500)
        self.addCleanup(self.root.chmod, 0o700)
        result = self.ssss()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertRegex(result.stderr, "ssss.dates.yml .*not .*saved")


class Unusable(WithAutomaticDates):
    def refused(self, *reasons):
        before = {path for path in (self.root / "site").rglob("*")}
        result = self.ssss()
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        for reason in reasons:
            self.assertIn(reason, result.stdout)
        self.assertEqual({path for path in (self.root / "site").rglob("*")}, before)

    def test_settings_that_are_neither_yes_nor_no(self):
        for dates in ("yes please", {"published": "maybe"}, {"created": True}, {"published": "2026-01-01"}):
            with self.subTest(dates=dates):
                self.settings(dates=dates)
                self.refused("dates must")

    def test_a_file_that_is_not_from_ssss(self):
        for content in ("<<<<<<< HEAD\na: b\n", "- a\n", "blog/a.md: 5\n", "blog/a.md: {published: x}\n",
                        "5: {text: x}\n", "blog/a.md: {text: x, published: }\n", "blog/a.md: {text: x, updated: soon}\n"):
            with self.subTest(content=content):
                self.file.write_text(content, encoding="utf-8")
                self.refused("ssss.dates.yml")
