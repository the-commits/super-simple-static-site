# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import re

import yaml

from scaffolded import Scaffolded
from ssss.generate.dates import change_dates
from ssss.render import Change

ONE = "Title: One\nDescription: First words\n\n# One\n\nText\n"
TWO = "# Two\n\nText\n"
MARK_OF_ONE = "543beb6510e1fdd1"
MARK_OF_TWO = "490e16579205c524"
PUBLISHED = "2026-01-02 03:04+01:00"
UPDATED = "2026-02-03 10:00+01:00"
NOW = r"\d{4}-\d\d-\d\d \d\d:\d\d[+-]\d\d:\d\d"


class WithDatesFrom370(Scaffolded):
    def setUp(self):
        super().setUp()
        self.file = self.root / "ssss.dates.yml"
        self.settings(dates={"published": True, "updated": True})
        (self.root / "site/source/blog/first-post.md").unlink()
        self.page("blog/one.md", ONE)
        self.page("blog/two.md", TWO)
        self.older({"blog/one.md": {"published": PUBLISHED, "updated": UPDATED, "text": MARK_OF_ONE},
                    "blog/two.md": {"published": PUBLISHED, "text": MARK_OF_TWO}})

    def older(self, dates):
        self.file.write_text("# ssss keeps the dates of the pages here.\n" + yaml.safe_dump(dates), encoding="utf-8")

    def left(self):
        return sorted(yaml.safe_load(self.file.read_text(encoding="utf-8")))

    def source(self, name):
        return (self.root / "site/source" / name).read_text(encoding="utf-8")

    def forbid_writing(self, *names):
        for name in names:
            path = self.root / name
            self.addCleanup(path.chmod, path.stat().st_mode)
            path.chmod(path.stat().st_mode & 0o555)

    def files_of_build(self):
        built = self.root / "site/build"
        return {path: path.read_bytes() for path in built.rglob("*") if path.is_file()}

    def output_of(self, *args):
        result = self.ssss(*args)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout + result.stderr


class InABuild(WithDatesFrom370):
    def test_the_dates_move_to_the_pages_and_the_file_goes_away(self):
        said = self.output_of()
        self.assertEqual(self.source("blog/one.md"), "Updated: " + UPDATED + "\nDate: " + PUBLISHED + "\n" + ONE)
        self.assertEqual(self.source("blog/two.md"), "Date: " + PUBLISHED + "\n\n" + TWO)
        self.assertFalse(self.file.exists())
        self.assertIn("Moved the dates of 2 pages from ssss.dates.yml to their front matter. Commit them", said)
        self.assertIn("Removed ssss.dates.yml, because no page needs it. Commit the removal", said)
        self.assertIn("On a server that builds what you have committed, use --read-only", said)
        self.assertIn("Fri, 02 Jan 2026 03:04:00 +0100", self.text(self.build(), "rss.xml"))

    def test_a_text_that_changed_after_the_last_build_is_an_update(self):
        self.page("blog/two.md", TWO + "More\n")
        self.build()
        self.assertRegex(self.source("blog/two.md"), "^Updated: " + NOW + "\nDate: " + re.escape(PUBLISHED) + "\n")
        self.assertNotIn(UPDATED, self.source("blog/two.md"))

    def test_a_renamed_page_keeps_its_dates(self):
        self.page("blog/other.md", TWO)
        (self.root / "site/source/blog/two.md").unlink()
        self.build()
        self.assertIn("Date: " + PUBLISHED, self.source("blog/other.md"))
        self.assertFalse(self.file.exists())

    def test_what_a_page_says_itself_wins(self):
        self.page("blog/one.md", "Date: 2025-05-05\nUpdated: no\n" + ONE)
        self.page("blog/two.md", "Date: no\n\n" + TWO)
        self.build()
        self.assertEqual(self.source("blog/one.md"), "Date: 2025-05-05\nUpdated: no\n" + ONE)
        self.assertEqual(self.source("blog/two.md"), "Date: no\n\n" + TWO)
        self.assertFalse(self.file.exists())

    def test_a_page_that_said_yes_gets_its_date(self):
        self.page("about.md", "Date: yes\n\n" + TWO)
        self.older({"about.md": {"published": PUBLISHED, "text": MARK_OF_TWO}})
        self.build()
        self.assertEqual(self.source("about.md"), "Date: " + PUBLISHED + "\n\n" + TWO)

    def test_an_update_before_the_date_of_the_page_is_left_out(self):
        self.page("blog/one.md", "Date: 2026-03-03\n" + ONE)
        self.build()
        self.assertEqual(self.source("blog/one.md"), "Date: 2026-03-03\n" + ONE)

    def test_dates_of_pages_that_are_not_there_stay_in_the_file(self):
        self.page("blog/_two.md", TWO + "Unfinished\n")
        (self.root / "site/source/blog/two.md").unlink()
        self.assertIn("ssss.dates.yml still has the dates of 1 page: blog/two.md. ", self.output_of())
        self.assertEqual(self.left(), ["blog/two.md"])
        self.assertIn("ssss.dates.yml still has the dates of 1 page", self.output_of())
        self.page("blog/two.md", TWO)
        self.build()
        self.assertIn("Date: " + PUBLISHED, self.source("blog/two.md"))
        self.assertFalse(self.file.exists())

    def test_a_page_without_dates_leaves_nothing_in_the_file(self):
        self.older({"blog/one.md": {"published": PUBLISHED, "text": MARK_OF_ONE}, "blog/gone.md": {"text": MARK_OF_TWO}})
        self.assertNotIn("still has the dates", self.output_of())
        self.assertFalse(self.file.exists())

    def test_it_says_that_a_file_without_dates_is_removed(self):
        self.older({"blog/gone.md": {"text": MARK_OF_TWO}})
        said = self.output_of("--convert-dates")
        self.assertIn("Removed ssss.dates.yml, because no page needs it. Commit the removal", said)
        self.assertFalse(self.file.exists())

    def test_two_names_of_one_page_move_its_date_once(self):
        (self.root / "site/source/blog/two.md").unlink()
        (self.root / "site/source/blog/two.md").symlink_to("one.md")
        self.older({"blog/one.md": {"published": PUBLISHED, "text": MARK_OF_ONE},
                    "blog/two.md": {"published": UPDATED, "text": MARK_OF_ONE}})
        self.output_of()
        self.assertEqual(self.source("blog/one.md"), "Date: " + PUBLISHED + "\n" + ONE)

    def test_nothing_moves_when_the_site_has_dates_off(self):
        self.settings(dates={"published": False, "updated": False})
        self.assertIn("ssss --convert-dates", self.output_of())
        self.assertEqual((self.source("blog/one.md"), self.left()), (ONE, ["blog/one.md", "blog/two.md"]))

    def test_a_date_that_can_not_move_stays_in_the_file_and_is_used_in_every_build(self):
        self.page("_templates/blog.j2", "{{ date }}")
        self.page("blog/two.md", "{# a note -#}\nTitle: Two\n\nText\n")
        for _ in range(2):
            said = self.output_of()
            self.assertIn("blog/two.md keeps its dates in ssss.dates.yml", said)
            self.assertIn("Write this first in the page, or second if its first line is ---:\nDate: " + PUBLISHED + "\n", said)
            self.assertNotIn("still has the dates", said)
            self.assertEqual((self.root / "site/build/blog/two.html").read_text(encoding="utf-8"), PUBLISHED)
            self.assertEqual(self.left(), ["blog/two.md"])
        self.assertIn("Date: " + PUBLISHED, self.source("blog/one.md"))

    def test_a_renamed_page_that_can_not_be_written_keeps_its_entry(self):
        (self.root / "site/source/blog/two.md").rename(self.root / "site/source/blog/moved.md")
        self.forbid_writing("site/source/blog", "site/source/blog/moved.md")
        self.assertIn("blog/moved.md keeps its dates", self.output_of())
        self.assertEqual(self.left(), ["blog/moved.md"])

    def test_a_changed_page_that_can_not_be_written_is_updated_once(self):
        self.page("_templates/blog.j2", "{{ date }}|{{ updated }}")
        self.page("blog/two.md", "{# a note -#}\nTitle: Two\n\nText\n")
        self.output_of()
        entry = yaml.safe_load(self.file.read_text(encoding="utf-8"))["blog/two.md"]
        self.older({"blog/two.md": entry | {"updated": UPDATED}})
        built = self.build()
        self.assertEqual(self.text(built, "blog/two.html"), PUBLISHED + "|" + UPDATED)

    def test_a_date_that_is_new_for_a_page_that_can_not_be_written_is_saved_in_the_file(self):
        self.page("blog/two.md", "{# a note -#}\nTitle: Two\n\nText\n")
        self.settings(dates={"published": True, "updated": False})
        self.older({"blog/two.md": {"updated": UPDATED, "text": MARK_OF_TWO}})
        self.assertRegex(self.output_of(), "Write this first in the page, or second if its first line is ---:\nDate: " + NOW)
        self.assertRegex(yaml.safe_load(self.file.read_text(encoding="utf-8"))["blog/two.md"]["published"], NOW)

    def test_what_does_not_move_follows_the_name_of_the_page(self):
        self.settings(dates={"published": True, "updated": False})
        (self.root / "site/source/blog/one.md").rename(self.root / "site/source/blog/moved.md")
        self.output_of()
        self.assertEqual(self.source("blog/moved.md"), "Date: " + PUBLISHED + "\n" + ONE)
        self.assertEqual(yaml.safe_load(self.file.read_text(encoding="utf-8")),
                         {"blog/moved.md": {"updated": UPDATED, "text": MARK_OF_ONE}})
        self.page("blog/copy.md", ONE)
        self.output_of()
        self.assertNotIn(PUBLISHED, self.source("blog/copy.md"))

    def test_a_page_with_a_date_does_not_take_the_dates_of_another(self):
        self.page("blog/two.md", "Date: 2025-05-05\n\n" + TWO)
        self.older({"blog/gone.md": {"published": PUBLISHED, "updated": UPDATED, "text": MARK_OF_TWO}})
        self.output_of()
        self.assertEqual((self.source("blog/two.md"), self.left()), ("Date: 2025-05-05\n\n" + TWO, ["blog/gone.md"]))

    def test_an_update_follows_a_renamed_page_that_has_a_date_of_its_own(self):
        self.page("blog/two.md", "Date: 2025-05-05\n\n" + TWO)
        self.older({"blog/gone.md": {"updated": UPDATED, "text": MARK_OF_TWO}})
        self.output_of()
        self.assertEqual(self.source("blog/two.md"), "Updated: " + UPDATED + "\nDate: 2025-05-05\n\n" + TWO)

    def test_an_update_before_a_date_that_is_written_now_is_left_out(self):
        for page in ("Date: yes\n\n" + TWO, TWO):
            with self.subTest(page=page):
                self.page("blog/two.md", page)
                self.older({"blog/two.md": {"updated": UPDATED, "text": MARK_OF_TWO}})
                self.build()
                self.assertRegex(self.source("blog/two.md"), "^Date: " + NOW + "\n\n# Two")

    def test_two_names_of_a_page_that_can_not_be_written_keep_their_entries(self):
        (self.root / "site/source/blog/two.md").unlink()
        (self.root / "site/source/blog/two.md").symlink_to("one.md")
        self.forbid_writing("site/source/blog", "site/source/blog/one.md")
        self.assertNotIn("Moved the dates", self.output_of())
        self.assertEqual(self.left(), ["blog/one.md", "blog/two.md"])

    def test_a_page_that_is_gone_when_its_date_is_written_does_not_stop_the_others(self):
        date = {"Date": Change(None, PUBLISHED)}
        failed = change_dates(self.root / "site/source", "utf-8", {"blog/gone.md": date, "blog/two.md": date})
        self.assertEqual(list(failed), ["blog/gone.md"])
        self.assertIn("Date: " + PUBLISHED, self.source("blog/two.md"))

    def test_the_file_is_replaced_and_never_half_written(self):
        self.older({"blog/one.md": {"published": PUBLISHED, "text": MARK_OF_ONE},
                    "blog/gone.md": {"published": PUBLISHED, "text": "x"}})
        before = self.file.stat().st_ino
        self.output_of()
        self.assertEqual(self.left(), ["blog/gone.md"])
        self.assertNotEqual(self.file.stat().st_ino, before)

    def test_a_site_where_nothing_can_be_written_is_built(self):
        self.output_of("--read-only")
        built = self.files_of_build()
        self.forbid_writing(".", "ssss.dates.yml", "site/source/blog", "site/source/blog/one.md", "site/source/blog/two.md")
        said = self.output_of()
        self.assertEqual(self.files_of_build(), built)
        self.assertIn("On a server that builds what you have committed, use --read-only", said)

    def test_a_file_that_can_not_be_removed_does_not_stop_the_build(self):
        self.older({"blog/gone.md": {"text": MARK_OF_TWO}})
        self.output_of("--read-only")
        self.forbid_writing(".")
        said = self.output_of()
        self.assertIn("ssss.dates.yml can't be changed", said)
        self.assertNotIn("Removed", said)

    def test_a_build_that_stops_has_moved_nothing(self):
        self.page("blog/zero.md", "{{ nothing.here }}\n")
        self.assertEqual(self.ssss().returncode, 1)
        self.assertEqual((self.source("blog/one.md"), self.left()), (ONE, ["blog/one.md", "blog/two.md"]))

    def test_it_says_when_the_file_and_the_page_have_another_date(self):
        self.page("blog/two.md", "Date: 2025-05-05\n\n" + TWO)
        self.page("blog/one.md", "Updated: no\n" + ONE)
        said = self.output_of()
        self.assertIn("blog/two.md says Date: 2025-05-05, and ssss.dates.yml " + PUBLISHED + ". The page decides", said)
        self.assertIn("blog/one.md says Updated: no, and ssss.dates.yml " + UPDATED + ". The page decides", said)
        self.assertFalse(self.file.exists())

    def test_a_file_with_something_else_in_it_stops_the_build(self):
        for text in ("- a\n", "a: b\n", "a.md: {published: soon, text: b}\n", "a: [\n"):
            with self.subTest(text=text):
                self.file.write_text(text, encoding="utf-8")
                result = self.ssss()
                self.assertEqual(result.returncode, 1)
                self.assertIn("ssss.dates.yml", result.stdout)
                self.assertEqual(self.file.read_text(encoding="utf-8"), text)

    def test_the_file_is_never_published(self):
        self.settings(source=".", output="public", dates={})
        self.output_of()
        self.assertFalse((self.root / "public/ssss.dates.yml").exists())


class OnAServer(WithDatesFrom370):
    def test_a_read_only_build_has_the_dates_and_changes_no_source(self):
        self.page("_templates/blog.j2", "{{ date }}|{{ updated }}")
        self.page("blog/new.md", "New\n")
        self.page("blog/two.md", TWO + "More\n")
        before = {path: path.read_bytes() for path in [self.file, *(self.root / "site/source").rglob("*.md")]}
        built = self.build("--read-only")
        self.assertEqual({path: path.read_bytes() for path in before}, before)
        self.assertEqual(self.text(built, "blog/one.html"), PUBLISHED + "|" + UPDATED)
        self.assertRegex(self.text(built, "blog/two.html"), "^" + re.escape(PUBLISHED) + r"\|" + NOW + "$")
        self.assertRegex(self.text(built, "blog/new.html"), "^" + NOW + r"\|$")

    def test_it_says_which_pages_have_dates_that_are_not_saved(self):
        self.page("blog/new.md", "New\n")
        self.assertIn("blog/new.md has no Date of its own, and is new in every build", self.output_of("--read-only"))

    def test_it_builds_the_same_pages_as_a_build_that_writes(self):
        built = self.build("--read-only")
        self.assertEqual(self.build(), built)


class FromTheCommandLine(WithDatesFrom370):
    def test_it_converts_without_building(self):
        self.build()
        self.setUp()
        built = self.root / "site/build/blog/one.html"
        built.unlink(missing_ok=True)
        self.assertIn("Moved the dates of 2 pages", self.output_of("--convert-dates"))
        self.assertIn("Date: " + PUBLISHED, self.source("blog/one.md"))
        self.assertFalse(built.exists())

    def test_it_fails_when_a_date_can_not_move(self):
        self.page("blog/two.md", "{# a note -#}\nTitle: Two\n\nText\n")
        result = self.ssss("--convert-dates")
        self.assertEqual(result.returncode, 1)
        self.assertIn("Not every date could be moved", result.stdout)
        self.assertIn("Date: " + PUBLISHED, self.source("blog/one.md"))
        self.assertEqual(self.left(), ["blog/two.md"])

    def test_it_fails_when_the_file_can_not_be_removed(self):
        self.forbid_writing(".")
        result = self.ssss("--convert-dates")
        self.assertEqual(result.returncode, 1)
        self.assertIn("ssss.dates.yml can't be changed", result.stdout + result.stderr)
        self.assertIn("Date: " + PUBLISHED, self.source("blog/one.md"))

    def test_a_change_while_dates_were_off_is_no_update(self):
        self.settings(dates={})
        self.page("blog/one.md", ONE + "More\n")
        self.output_of("--convert-dates")
        self.assertIn("Updated: " + UPDATED, self.source("blog/one.md"))

    def test_it_never_makes_a_date_up(self):
        self.settings(dates={"updated": True})
        self.older({"blog/one.md": {"text": MARK_OF_ONE}, "blog/two.md": {"updated": UPDATED, "text": MARK_OF_TWO}})
        self.output_of("--convert-dates")
        self.assertEqual(self.source("blog/one.md"), ONE)
        self.assertEqual(self.source("blog/two.md"), "Updated: " + UPDATED + "\n\n" + TWO)

    def test_it_also_converts_when_the_site_has_dates_off(self):
        self.settings(dates={})
        self.output_of("--convert-dates")
        self.assertIn("Date: " + PUBLISHED, self.source("blog/two.md"))
        self.assertFalse(self.file.exists())

    def test_it_does_not_convert_when_nothing_may_be_written(self):
        result = self.ssss("--convert-dates", "--read-only")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("--convert-dates writes in the pages", result.stdout + result.stderr)
        self.assertEqual((self.source("blog/one.md"), self.left()), (ONE, ["blog/one.md", "blog/two.md"]))

    def test_it_says_when_there_is_nothing_to_convert(self):
        self.file.unlink()
        self.assertIn("There is no ssss.dates.yml to convert", self.output_of("--convert-dates"))
        self.assertEqual(self.source("blog/one.md"), ONE)

    def test_the_file_is_named_after_the_settings(self):
        (self.root / "ssss.yml").rename(self.root / "other.yml")
        self.file.rename(self.root / "other.dates.yml")
        self.output_of("--convert-dates", "-c", "other.yml")
        self.assertIn("Date: " + PUBLISHED, self.source("blog/one.md"))
        self.assertFalse((self.root / "other.dates.yml").exists())

    def test_a_new_site_does_not_convert(self):
        (self.root / "ssss.yml").unlink()
        self.output_of("--init", "--convert-dates")
        self.assertEqual(self.source("blog/one.md"), ONE)
