# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import os
import re
import resource
import shutil
import subprocess
import sys
from datetime import datetime

from scaffolded import Scaffolded
from ssss.common.fs.file import overwrite_file
from ssss.common.md import (
    meta_of,
    parse_moment,
    read_meta,
    with_front_matter,
    without_byte_order_mark,
    without_front_matter,
)
from ssss.generate.dates import write_dates
from ssss.render import AutomaticDates
from ssss.render.dates import Change

EARLIER = "2026-01-02 03:04+01:00"
LATER = "2026-02-03 10:00+01:00"
RULE_THAT_LETS_NOBODY_READ = bytes.fromhex(
    "02000000" "01000700ffffffff" "02000600feff0000" "04000000ffffffff" "10000600ffffffff" "20000000ffffffff")
A_MOMENT = r"\d{4}-\d\d-\d\d \d\d:\d\d[+-]\d\d:\d\d"
SOMEONE = {"GIT_AUTHOR_NAME": "Someone", "GIT_AUTHOR_EMAIL": "someone@example.com", "GIT_COMMITTER_NAME": "Someone",
           "GIT_COMMITTER_EMAIL": "someone@example.com", "GIT_CONFIG_SYSTEM": os.devnull}


class WithAutomaticDates(Scaffolded):
    def setUp(self):
        super().setUp()
        self.source = self.root / "site/source"
        self.settings(dates={"published": True, "updated": True})
        self.page("_templates/blog.j2", "{{ date }}|{{ updated }}")
        self.page("_templates/default.j2", "{{ date }}|{{ updated }}")

    def shown(self, name, *args):
        return self.text(self.build(*args), name).split("|")

    def assert_now(self, written):
        self.assertRegex(written, "^" + A_MOMENT + "$")
        self.assertLess(abs((datetime.now().astimezone() - parse_moment(written)).total_seconds()), 180)

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.root, check=True, capture_output=True, env=os.environ | SOMEONE)

    def commit(self):
        self.git("init", "-q")
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", "Words")

    def changed(self, before, after):
        self.page("blog/a.md", before)
        self.commit()
        self.page("blog/a.md", after)
        return self.shown("blog/a.html")


class Published(WithAutomaticDates):
    def test_a_post_is_published_when_it_is_built_the_first_time(self):
        self.page("blog/new.md", "Title: New\n\nText\n")
        published, updated = self.shown("blog/new.html")
        self.assert_now(published)
        self.assertEqual(updated, "")
        written = (self.source / "blog/new.md").read_text(encoding="utf-8")
        self.assertEqual(written, "Date: " + published + "\nTitle: New\n\nText\n")
        before = (self.source / "blog/new.md").stat().st_mtime_ns
        self.assertEqual(self.shown("blog/new.html"), [published, ""])
        self.assertEqual((self.source / "blog/new.md").stat().st_mtime_ns, before)

    def test_ssss_says_which_page_it_wrote_in(self):
        self.page("blog/new.md", "Text\n")
        self.assertIn("Wrote Date in blog/new.md", self.ssss().stderr)
        self.assertNotIn("Wrote", self.ssss().stderr)

    def test_the_date_reaches_lists_feed_and_sitemap(self):
        self.page("blog/first-post.md", "Date: 2026-01-01\n\nText\n")
        self.page("blog/index.md", '{% for post in posts("blog") %}[{{ post.title }} {{ post.date | iso_date }}]{% endfor %}')
        self.page("_templates/blog.j2", "{{ content }}")
        self.page("blog/new.md", "Title: New\nDate: " + EARLIER + "\n\nText\n")
        self.commit()
        self.page("blog/new.md", "Title: New\nDate: " + EARLIER + "\n\nOther text\n")
        first, second = self.build("--agent-ready"), self.build("--agent-ready")
        updated = parse_moment(read_meta(self.source / "blog/new.md")["updated"]).isoformat(timespec="minutes")
        self.assertEqual(first, second)
        self.assertIn("<lastmod>" + updated + "</lastmod>", self.text(first, "sitemap.xml"))
        self.assertIn("[New 2026-01-02][First Post 2026-01-01]", self.text(first, "blog/index.html"))
        self.assertIn("<pubDate>Fri, 02 Jan 2026 03:04:00 +0100</pubDate>", self.text(first, "rss.xml"))
        self.assertIn("date: 2026-01-02T03:04+01:00\nupdated: " + updated, self.text(first, "blog/new.md"))

    def test_other_pages_have_none_unless_they_ask(self):
        self.page("about.md", "# About\n")
        self.page("news.md", "Date: yes\n\n# News\n")
        self.page("blog/tagged.md", "Topics: T\n\nText\n")
        self.page("blog/_draft.md", "Text\n")
        built = self.build()
        for name in ("index.html", "about.html", "blog/index.html"):
            self.assertEqual(self.text(built, name), "|")
        self.assert_now(self.text(built, "news.html").split("|")[0])
        self.assertEqual((self.source / "about.md").read_text(encoding="utf-8"), "# About\n")
        self.assertEqual((self.source / "blog/_draft.md").read_text(encoding="utf-8"), "Text\n")


class YesAndNo(WithAutomaticDates):
    def test_a_written_date_wins(self):
        for header in ("Date: 2025-05-05\nUpdated: 2025-06-06\n", "Date: May 5, 2025\nUpdated: soon\n"):
            with self.subTest(header=header):
                self.page("blog/a.md", header + "\nText\n")
                self.build()
                self.assertEqual((self.source / "blog/a.md").read_text(encoding="utf-8"), header + "\nText\n")

    def test_a_page_can_say_no(self):
        self.assertEqual(self.changed("Date: no\nUpdated: no\n\nText\n", "Date: no\nUpdated: no\n\nOther\n"), ["", ""])
        self.settings(site={"url": "https://example.com", "date": "2019-01-01", "updated": "2020-01-01"})
        self.assertEqual(self.shown("blog/a.html"), ["", ""])
        self.assertEqual((self.source / "blog/a.md").read_text(encoding="utf-8"), "Date: no\nUpdated: no\n\nOther\n")

    def test_a_page_can_say_yes_when_the_site_says_no(self):
        self.settings(dates={"published": False, "updated": False})
        self.page("blog/b.md", "Text\n")
        self.page("blog/c.md", "Date: yes\n\nText\n")
        header = "Date: " + EARLIER + "\nUpdated: yes\n"
        published, updated = self.changed(header + "\nText\n", header + "\nOther\n")
        self.assertEqual(published, EARLIER)
        self.assert_now(updated)
        built = self.build()
        self.assertEqual(self.text(built, "blog/b.html"), "|")
        self.assert_now(self.text(built, "blog/c.html").split("|")[0])

    def test_yes_waits_for_a_change(self):
        header = "Date: " + EARLIER + "\nUpdated: yes\n"
        self.assertEqual(self.changed(header + "\nText\n", header + "\nText\n"), [EARLIER, ""])
        self.assertIn("Updated: yes\n", (self.source / "blog/a.md").read_text(encoding="utf-8"))

    def test_each_field_has_a_choice_of_its_own(self):
        self.settings(dates={"updated": True})
        published, updated = self.changed("Text\n", "Other text\n")
        self.assertEqual(published, "")
        self.assert_now(updated)

    def test_nothing_happens_until_someone_asks(self):
        self.settings(dates={})
        self.assertEqual(self.changed("Text\n", "Other text\n"), ["", ""])
        self.assertEqual((self.source / "blog/a.md").read_text(encoding="utf-8"), "Other text\n")

    def test_a_new_site_has_them_on(self):
        (self.root / "ssss.yml").unlink()
        self.assertEqual(self.ssss("--init").returncode, 0)
        settings = (self.root / "ssss.yml").read_text(encoding="utf-8")
        self.assertIn("dates:\n  published: true\n  updated: true\n", settings)

    def test_settings_that_are_neither_yes_nor_no(self):
        for dates in ("yes please", {"published": "maybe"}, {"created": True}, {"published": "2026-01-01"}):
            with self.subTest(dates=dates):
                self.settings(dates=dates)
                result = self.ssss()
                self.assertEqual(result.returncode, 1)
                self.assertIn("dates must", result.stdout)
        self.settings(dates={"published": "yes"})
        self.assertIn("without quotes", self.ssss().stdout)


class Updated(WithAutomaticDates):
    HEADER = "Date: " + EARLIER + "\n"

    def test_changing_the_text_updates_a_post(self):
        for before, after in (("\nText\n", "\nOther text\n"), ("Title: A\n\nText\n", "Title: B\n\nText\n"),
                              ("Description: A\n\nText\n", "Description: B\n\nText\n")):
            with self.subTest(after=after):
                published, updated = self.changed(self.HEADER + before, self.HEADER + after)
                self.assertEqual(published, EARLIER)
                self.assert_now(updated)
                self.commit()
                self.assertEqual(self.shown("blog/a.html"), [published, updated])

    def test_nothing_else_updates_a_post(self):
        for before, after in (("\nText\n", "\nText\n\n\n"), ("Topics: A\n\nText\n", "Topics: B\n\nText\n"),
                              ("\nText\r\nmore\r\n", "\nText\nmore\n"), ("\nText\n", "\n\nText\n")):
            with self.subTest(after=after):
                self.assertEqual(self.changed(self.HEADER + before, self.HEADER + after), [EARLIER, ""])
        self.page("_templates/blog.j2", "new {{ date }}|{{ updated }}")
        self.assertEqual(self.shown("blog/a.html"), ["new " + EARLIER, ""])

    def test_the_next_change_updates_it_again(self):
        header = self.HEADER + "Updated: " + LATER + "\n"
        self.assert_now(self.changed(header + "\nText\n", header + "\nOther text\n")[1])
        self.settings(dates={})
        self.assertEqual(self.changed(header + "\nText\n", header + "\nOther text\n"), [EARLIER, LATER])

    def test_yes_that_is_new_asks_for_the_date_of_today(self):
        for before in ("", "Updated: " + LATER + "\n"):
            with self.subTest(before=before):
                self.assert_now(self.changed(self.HEADER + before + "\nText\n", self.HEADER + "Updated: yes\n\nText\n")[1])

    def test_a_change_that_was_committed_without_a_build_is_noticed(self):
        for updated in ("", "Updated: " + LATER + "\n"):
            with self.subTest(updated=updated):
                self.page("blog/a.md", self.HEADER + updated + "\nText\n")
                self.page("HEAD", "a name that git knows too")
                self.commit()
                self.page("blog/a.md", self.HEADER + updated + "\nOther text\n")
                self.commit()
                said = self.ssss().stderr
                self.assertIn("blog/a.md was changed in the last commit without a new Updated", said)
                self.assert_now(re.search("Updated: (" + A_MOMENT + ")", said).group(1))
                self.page("blog/a.md", self.HEADER + "Updated: yes\n\nOther text\n")
                self.assertNotIn("without a new Updated", self.ssss().stderr)

    def test_a_date_on_the_line_below_is_kept(self):
        for text in ("Title: A\nDate:\n    " + EARLIER + "\nUpdated:\n    " + LATER + "\n\nText\n",
                     "Title: A\nDate: \n    " + EARLIER + "\n    more\n\nText\n"):
            with self.subTest(text=text):
                self.page("blog/a.md", text)
                self.assertEqual(self.shown("blog/a.html")[0], EARLIER)
                self.assertEqual((self.source / "blog/a.md").read_text(encoding="utf-8"), text)

    def test_a_line_that_was_removed_together_with_a_change_is_noticed(self):
        for before, after in (("Updated: " + LATER + "\n", ""), ("Updated: no\n", ""), ("", "Updated:\n")):
            with self.subTest(before=before, after=after):
                self.page("blog/a.md", self.HEADER + before + "\nText\n")
                self.commit()
                self.page("blog/a.md", self.HEADER + after + "\nOther\n")
                self.commit()
                self.assertIn("blog/a.md was changed in the last commit without a new Updated", self.ssss().stderr)

    def rename_in_one_commit(self, old, before, new, after):
        self.page(old, before)
        self.commit()
        (self.source / old).unlink()
        self.page(new, after)
        self.page("blog/_next_" + new.replace("/", "_"), self.HEADER + "\nA draft\n")
        self.ssss()
        self.commit()
        return new + " was changed in the last commit without a new Updated" in self.ssss().stderr

    def test_a_post_that_got_a_new_name_and_a_new_text_in_the_same_commit_is_noticed(self):
        text, other, yes = (self.HEADER + rest for rest in ("\nText\n", "\nOther\n", "Updated: yes\n\nOther\n"))
        for old, before, new, after, is_told in (("blog/a.md", text, "blog/å b.md", other, True),
                                                 ("notes/a.md", text, "blog/c.md", other, True),
                                                 ("blog/c.md", text, "blog/d.md", yes, True),
                                                 ("blog/e.md", text, "blog/f.md", text, False),
                                                 ("blog/_draft.md", text, "blog/g.md", other, False),
                                                 ("blog/h.md", "Date: 2026-01-01\n\nText\n", "blog/i.md", other, False),
                                                 ("notes/j.md", "Text\n", "notes/k.md", "Updated: yes\n\nOther\n", False)):
            with self.subTest(new=new):
                self.assertEqual(self.rename_in_one_commit(old, before, new, after), is_told)

    def test_no_post_is_taken_for_another_when_several_have_the_same_date(self):
        for name in ("a", "b"):
            self.page("blog/" + name + ".md", self.HEADER + "\nText " + name + "\n")
        self.commit()
        for old, new in (("a", "c"), ("b", "d")):
            (self.source / "blog" / (old + ".md")).unlink()
            self.page("blog/" + new + ".md", self.HEADER + "\nText " + new + "\n")
        self.commit()
        self.assertNotIn("without a new Updated", self.ssss().stderr)

    def test_a_yes_that_was_committed_with_a_change_but_without_a_build_is_noticed(self):
        self.page("notes/a.md", self.HEADER + "\nText\n")
        self.commit()
        self.page("notes/a.md", self.HEADER + "Updated: yes\n\nOther\n")
        self.commit()
        self.assertIn("notes/a.md was changed in the last commit without a new Updated", self.ssss().stderr)

    def test_a_page_in_a_hidden_directory_that_a_list_shows_gets_its_date(self):
        self.page("projects.md", "{% for p in posts('_projects') %}{{ p.updated }}{% endfor %}")
        self.page("_projects/a.md", self.HEADER + "\nText\n")
        self.commit()
        self.page("_projects/a.md", self.HEADER + "Updated: yes\n\nOther\n")
        self.ssss()
        self.assertRegex((self.source / "_projects/a.md").read_text(encoding="utf-8"), "Updated: " + A_MOMENT)

    def test_a_source_that_nobody_may_write_in_is_built_as_git_gives_it(self):
        self.page("index.md", "{% for p in posts('blog') %}{{ p.title }}{% endfor %}")
        for directory in ("_templates", "blog"):
            shutil.rmtree(self.source / directory)
        shutil.rmtree(self.root / "site/build", ignore_errors=True)
        before = set(self.source.rglob("*"))
        self.assertIn("rss.xml", self.build("--read-only"))
        self.assertEqual(set(self.source.rglob("*")), before)

    def test_a_link_that_leads_to_another_page_is_not_a_change_of_text(self):
        link = self.source / "blog/a.md"
        for target, text in (("one.txt", "Text\n"), ("two.txt", "Other\n")):
            self.page("blog/" + target, self.HEADER + "\n" + text)
            self.page("blog/b.md", self.HEADER + "\n" + text)
            link.unlink(missing_ok=True)
            link.symlink_to(target)
            self.commit()
        said = self.ssss().stderr
        self.assertNotIn("blog/a.md was changed in the last commit", said)
        self.assertIn("blog/b.md was changed in the last commit", said)

    def test_a_commit_that_needs_no_update_is_not_mentioned(self):
        now = datetime.now().astimezone().isoformat(" ", "minutes")
        today, updated = "Date: " + now + "\n", self.HEADER + "Updated: " + now + "\n"
        for before, after in ((self.HEADER + "\nText\n", self.HEADER + "Topics: A\n\nText\n"),
                              (today + "\nText\n", today + "\nOther\n"),
                              (self.HEADER + "\nText\n", self.HEADER + "Updated: " + LATER + "\n\nOther\n"),
                              (updated + "\nText\n", updated + "\nOther\n"),
                              (self.HEADER + "Updated: no\n\nText\n", self.HEADER + "Updated: no\n\nOther\n")):
            with self.subTest(after=after):
                self.page("blog/a.md", before)
                self.commit()
                self.page("blog/a.md", after)
                self.commit()
                self.assertNotIn("without a new Updated", self.ssss().stderr)

    def test_a_date_that_is_still_in_the_older_file_is_not_forgotten(self):
        for text in ("Text\n", "Other\n"):
            self.page("blog/a.md", text)
            self.page("blog/b.md", "Updated: 2026-01-08\n\n" + text)
            self.commit()
        both, only_one = "{published: 2026-01-01, updated: 2026-01-09, text: x}", "{published: 2026-01-01, text: x}"
        entries = "blog/a.md: " + both + "\nblog/b.md: " + only_one + "\n"
        (self.root / "ssss.dates.yml").write_text(entries, encoding="utf-8")
        said = self.ssss("--read-only").stderr
        self.assertNotIn("blog/a.md was changed in the last commit", said)
        self.assertIn("blog/b.md was changed in the last commit", said)

    def test_a_date_that_someone_writes_with_the_change_wins(self):
        mine = self.HEADER + "Updated: " + LATER + "\n\nOther text\n"
        self.assertEqual(self.changed(self.HEADER + "\nText\n", mine), [EARLIER, LATER])

    def test_a_change_on_the_day_of_publishing_is_no_update(self):
        for published, changed, is_update in (("2026-03-01 08:00+01:00", "2026-03-01 23:59+01:00", False),
                                              ("2026-03-01 23:59+01:00", "2026-03-02 00:00+01:00", True),
                                              ("2026-03-01 19:10-12:00", "2026-03-02 21:10+14:00", False),
                                              ("2026-03-01", "2026-03-01 21:10+14:00", False), ("", LATER, True)):
            with self.subTest(changed=changed):
                dates = AutomaticDates({"updated": True}, lambda name: "Text\n", parse_moment(changed))
                shown = dates.dated("blog/a.md", {"date": published}, lambda: "Date: " + published + "\n\nOther\n")
                self.assertEqual(shown.get("updated"), changed if is_update else None)

    def test_a_directory_whose_name_starts_with_a_space(self):
        self.page("blog/a.md", self.HEADER + "\nText\n")
        self.source.rename(self.root / " site")
        self.settings(source=" site")
        self.commit()
        (self.root / " site/blog/a.md").write_text(self.HEADER + "\nOther\n", encoding="utf-8")
        self.build()
        self.assertRegex((self.root / " site/blog/a.md").read_text(encoding="utf-8"), "^Updated: " + A_MOMENT)

    def test_a_post_that_git_does_not_know_is_not_updated(self):
        self.page("blog/a.md", self.HEADER + "\nText\n")
        self.assertEqual(self.shown("blog/a.html"), [EARLIER, ""])
        self.git("init", "-q")
        self.assertEqual(self.shown("blog/a.html"), [EARLIER, ""])
        self.commit()
        self.page("blog/new.md", self.HEADER + "\nText\n")
        self.git("add", "-A")
        self.assertEqual(self.shown("blog/new.html"), [EARLIER, ""])

    def test_a_build_in_a_hook_of_a_worktree(self):
        self.page("blog/a.md", self.HEADER + "\nText\n")
        self.commit()
        self.page("blog/a.md", self.HEADER + "\nOther text\n")
        result = subprocess.run([sys.executable, "-m", "ssss"], cwd=self.root, capture_output=True, text=True,
                                env=os.environ | {"GIT_DIR": str(self.root / ".git")})
        self.assertIn("Wrote Updated in blog/a.md", result.stderr)

    def test_a_repository_that_is_kept_somewhere_else(self):
        self.page("blog/a.md", self.HEADER + "\nText\n")
        self.commit()
        self.page("blog/a.md", self.HEADER + "\nOther text\n")
        (self.root / ".git").rename(self.root / "kept")
        result = subprocess.run([sys.executable, "-m", "ssss"], cwd=self.root, capture_output=True, text=True,
                                env=os.environ | {"GIT_DIR": str(self.root / "kept"), "GIT_WORK_TREE": str(self.root)})
        self.assertIn("Wrote Updated in blog/a.md", result.stderr)

    def test_what_git_changes_in_a_page_is_no_update(self):
        (self.root / ".gitattributes").write_text("*.md ident\n", encoding="utf-8")
        self.page("blog/a.md", self.HEADER + "Topics: A\n\n$Id$\n")
        self.commit()
        (self.source / "blog/a.md").unlink()
        self.git("checkout", "--", ".")
        checked_out = (self.source / "blog/a.md").read_text(encoding="utf-8")
        self.assertNotIn("$Id$", checked_out)
        self.page("blog/a.md", checked_out.replace("Topics: A", "Topics: B"))
        self.assertEqual(self.shown("blog/a.html"), [EARLIER, ""])

    def test_a_site_in_another_encoding(self):
        self.settings(encoding="latin-1")
        for words in ("Å", "Ö"):
            (self.source / "blog/å.md").write_bytes((self.HEADER + "\n" + words + "\n").encode("latin-1"))
            if words == "Å":
                self.commit()
        self.build()
        written = (self.source / "blog/å.md").read_bytes().decode("latin-1")
        self.assertRegex(written, "^Updated: " + A_MOMENT + "\n" + re.escape(self.HEADER) + "\nÖ\n$")


class TheHeader(WithAutomaticDates):
    def test_only_the_line_of_the_date_changes(self):
        for before, after in (("# Text\n", "Date: x\n\n# Text\n"), ("", "Date: x\n\n"), ("\nText\n", "Date: x\n\nText\n"),
                              ("Title: A\n\nText", "Date: x\nTitle: A\n\nText"), ("Title: A", "Date: x\nTitle: A"),
                              ("Title: A\r\n\r\nText\r\n", "Date: x\r\nTitle: A\r\n\r\nText\r\n"),
                              ("---\ntitle: A\n---\nText\n", "---\nDate: x\ntitle: A\n---\nText\n"),
                              ("---\n---\nText\n", "---\nDate: x\n---\nText\n"), ("---\n# Text\n", "Date: x\n---\n# Text\n"),
                              ("Title: A\n-----\nText\n", "Date: x\nTitle: A\n-----\nText\n"),
                              ("Title: A\n...and so\n", "Date: x\nTitle: A\n...and so\n"),
                              ("Title: {{ 1\n | abs }}\n", "Date: x\nTitle: {{ 1\n | abs }}\n"),
                              ("Topics: a\n    b\n# Text\n", "Date: x\nTopics: a\n    b\n# Text\n"),
                              ("date:  yes\nTopics: B\n\nDate: no\n", "date: x\nTopics: B\n\nDate: no\n"),
                              ("\ufeffDate:\r\n\r\nText\n", "\ufeffDate: x\r\n\r\nText\n"),
                              ("Text\u2028\x0cmore\n", "Date: x\n\nText\u2028\x0cmore\n")):
            with self.subTest(before=before):
                self.assertEqual(with_front_matter(before, "Date", "x"), after)
                read_before, read_after = without_byte_order_mark(before), without_byte_order_mark(after)
                self.assertEqual(meta_of(read_after), meta_of(read_before) | {"date": "x"})
                self.assertEqual(without_front_matter(read_after), without_front_matter(read_before))

    def test_updated_is_written_above_the_date(self):
        for before, after in (("Title: A\n    B\nDate: 1\n    \nText\n", "Title: A\n    B\nUpdated: x\nDate: 1\n    \nText\n"),
                              ("Date: 1\n\t\nText\n", "Updated: x\nDate: 1\n\t\nText\n"),
                              ("---\ndate: 1\n---\n", "---\nUpdated: x\ndate: 1\n---\n"),
                              ("Title: A\r\nDate: 1", "Title: A\r\nUpdated: x\r\nDate: 1"),
                              ("Title: A\n\nDate: 1\n", "Updated: x\nTitle: A\n\nDate: 1\n")):
            with self.subTest(before=before):
                self.assertEqual(with_front_matter(before, "Updated", "x"), after)

    def test_a_value_on_the_line_below_is_replaced(self):
        for before, after in (("Updated:\n    old\nTitle: A\n\nText\n", "Updated: x\nTitle: A\n\nText\n"),
                              ("---\r\nUpdated: \r\n\told\r\n---\r\nText\r\n", "---\r\nUpdated: x\r\n---\r\nText\r\n"),
                              ("Updated:\n    old\n    more\n\nText\n", "Updated: x\n    more\n\nText\n"),
                              ("Updated: old\n    more\n\nText\n", "Updated: x\n    more\n\nText\n"),
                              ("Updated:\n    \n    code\n", "Updated: x\n    \n    code\n"),
                              ("Updated:\n\n    code\n", "Updated: x\n\n    code\n"),
                              ("Updated:\n    old", "Updated: x\n")):
            with self.subTest(before=before):
                self.assertEqual(with_front_matter(before, "Updated", "x"), after)

    def test_a_header_below_a_tag_is_left_alone(self):
        for page in ("{# a note -#}\nTitle: Seen\n\nText\n", "{# a note #}Title: Seen\n\nText\n",
                     "\n{%- set a = 1 -%}\n\nTitle: Seen\n\nText\n", "{% set a = 1 -%}\n---\nTitle: Seen\n---\n\nText\n",
                     "{% set a = 1 -%}\n{% set b = 2 -%}\nTitle: Seen\n\nText\n", "{# a #}{# b #}Title: Seen\n\nText\n",
                     "{{ 'Bus' -}}\nstop: here\n\nText\n", "---\n{# a note -#}\nTitle: Seen\n---\n\nText\n"):
            with self.subTest(page=page):
                self.page("blog/a.md", page)
                self.assertRegex(self.ssss().stderr, "Date is not saved in blog/a.md.*it starts with a tag or a comment")
                self.assertEqual((self.source / "blog/a.md").read_text(encoding="utf-8"), page)

    def test_a_text_that_starts_with_a_tag_is_the_same_with_a_date(self):
        self.page("_templates/default.j2", "{{ content }}")
        self.page("_templates/blog.j2", "{{ content }}")
        for page in ('{%- set who = "Ann" -%}\nHello {{ who }}\n\nMore\n', "\n{%- if true %}Hello{% endif %}\n\nMore\n",
                     "{#- c -#}\n# Hello\n\nMore\n", "{% set a = 1 %}\nHello: you\n", "{{- 'Hello' }}\n\nMore\n"):
            with self.subTest(page=page):
                self.page("blog/a.md", page)
                before = self.build()["blog/a.html"]
                self.assertIn(b"Hello", before)
                self.assertRegex((self.source / "blog/a.md").read_text(encoding="utf-8"), "^Date: ")
                self.assertEqual(self.build()["blog/a.html"], before)

    def test_a_date_that_someone_writes_during_the_build_wins(self):
        self.page("blog/a.md", "Date: 2021-05-05\n\nText\n")
        with self.assertLogs("ssss.generate.dates", "WARNING") as logs:
            write_dates(self.source, "utf-8", {"blog/a.md": {"Date": Change(None, EARLIER)}})
        self.assertIn("during the build", logs.output[0])
        self.assertEqual((self.source / "blog/a.md").read_text(encoding="utf-8"), "Date: 2021-05-05\n\nText\n")

    def test_a_page_keeps_its_bytes_permissions_and_links(self):
        file = self.source / "blog/a.md"
        file.write_bytes("\ufeffTitle: Å\r\n\r\nText\r\n".encode("utf-8"))
        file.chmod(0o640)
        os.link(file, self.root / "same.md")
        published = self.shown("blog/a.html")[0]
        self.assertEqual(file.read_bytes(), ("\ufeffDate: " + published + "\r\nTitle: Å\r\n\r\nText\r\n").encode("utf-8"))
        self.assertEqual(file.stat().st_mode & 0o777, 0o640)
        self.assertTrue(file.samefile(self.root / "same.md"))

    def test_a_page_is_replaced_whole_so_that_a_kill_never_cuts_it(self):
        self.page("blog/a.md", "Text\n")
        with open(self.source / "blog/a.md", encoding="utf-8") as before:
            overwrite_file(self.source / "blog/a.md", b"Date: x\n\nText\n")
            self.assertEqual(before.read(), "Text\n")
        self.assertEqual((self.source / "blog/a.md").read_bytes(), b"Date: x\n\nText\n")
        self.assertEqual(list((self.source / "blog").glob(".*")), [])

    def test_a_page_with_the_longest_name_is_replaced_whole_too(self):
        name = "blog/" + "n" * 252 + ".md"
        self.page(name, "Text\n")
        with open(self.source / name, encoding="utf-8") as before:
            overwrite_file(self.source / name, b"Date: x\n\nText\n")
            self.assertEqual(before.read(), "Text\n")
        self.assertEqual((self.source / name).read_bytes(), b"Date: x\n\nText\n")

    def test_a_page_gets_no_readers_from_its_directory(self):
        file = self.source / "blog/a.md"
        self.page("blog/a.md", "Text\n")
        os.setxattr(file.parent, "system.posix_acl_default", RULE_THAT_LETS_NOBODY_READ)
        overwrite_file(file, b"Date: x\n\nText\n")
        self.assertEqual((os.listxattr(file), file.read_bytes()), ([], b"Date: x\n\nText\n"))
        self.assertEqual([path for path in file.parent.glob(".*")], [])

    def test_a_hidden_file_beside_a_page_is_left_alone(self):
        self.page("blog/a.md", "Text\n")
        self.page("blog/.a.md.ssss", "Mine")
        self.build()
        self.assertEqual((self.source / "blog/.a.md.ssss").read_text(encoding="utf-8"), "Mine")

    def test_a_page_in_a_directory_that_is_not_writable_is_still_saved(self):
        self.page("blog/deep/a.md", "Date: yes\n\nText\n")
        directory = self.source / "blog/deep"
        directory.chmod(0o500)
        self.addCleanup(directory.chmod, 0o700)
        self.build()
        self.assertRegex((directory / "a.md").read_text(encoding="utf-8"), r"^Date: \d{4}-")

    def test_a_link_is_still_a_link(self):
        (self.root / "words.md").write_text("Text\n", encoding="utf-8")
        (self.source / "blog/a.md").symlink_to(self.root / "words.md")
        self.build()
        self.assertTrue((self.source / "blog/a.md").is_symlink())
        self.assertIn("Date: ", (self.root / "words.md").read_text(encoding="utf-8"))

    def test_a_build_that_fails_writes_in_no_page(self):
        self.page("blog/a.md", "Text\n")
        self.page("blog/b.md", "{{ nothing.at.all }}\n")
        self.assertEqual(self.ssss().returncode, 1)
        self.assertEqual((self.source / "blog/a.md").read_text(encoding="utf-8"), "Text\n")

    def test_a_page_that_cannot_be_written_to_gives_a_warning(self):
        self.page("blog/a.md", "Text\n")
        (self.source / "blog/a.md").chmod(0o400)
        result = self.ssss()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertRegex(result.stderr, "Date is not saved in blog/a.md")
        self.assertEqual((self.source / "blog/a.md").read_text(encoding="utf-8"), "Text\n")

    def test_bytes_that_would_not_stay_the_same_are_left_alone(self):
        big_endian = "\ufeffText\n".encode("utf-16-be")
        (self.source / "blog/a.md").write_bytes(big_endian)
        with self.assertLogs("ssss.generate.dates", "WARNING") as logs:
            write_dates(self.source, "utf-16", {"blog/a.md": {"Date": Change(None, EARLIER)}})
        self.assertIn("Date is not saved in blog/a.md", logs.output[0])
        self.assertEqual((self.source / "blog/a.md").read_bytes(), big_endian)

    def test_a_byte_order_mark_is_neither_added_nor_removed(self):
        self.settings(encoding="utf-8-sig")
        for mark in (b"", b"\xef\xbb\xbf"):
            with self.subTest(mark=mark):
                (self.source / "blog/a.md").write_bytes(mark + b"Text\n")
                self.build()
                self.assertRegex((self.source / "blog/a.md").read_bytes(), b"^" + mark + b"Date: [^\n]+\n\nText\n$")

    def test_two_names_of_one_page_get_one_date(self):
        self.page("blog/a.md", "Text\n")
        (self.source / "blog/b.md").symlink_to("a.md")
        result = self.ssss()
        self.assertNotIn("not saved", result.stdout + result.stderr)
        self.assertEqual((self.source / "blog/a.md").read_text(encoding="utf-8").count("Date: "), 1)

    def test_a_save_that_stops_halfway_leaves_the_old_page(self):
        file = self.source / "blog/a.md"
        self.page("blog/a.md", "Text\n")
        self.addCleanup(resource.setrlimit, resource.RLIMIT_FSIZE, resource.getrlimit(resource.RLIMIT_FSIZE))
        resource.setrlimit(resource.RLIMIT_FSIZE, (20, resource.getrlimit(resource.RLIMIT_FSIZE)[1]))
        with self.assertRaises(OSError):
            overwrite_file(file, b"x" * 40)
        self.assertEqual(file.read_bytes(), b"Text\n")
        self.assertEqual(list(file.parent.glob(".*")), [])

    def test_ssss_yml_is_the_only_file_of_settings(self):
        self.page("blog/a.md", "Text\n")
        self.build("--agent-ready")
        self.assertEqual(sorted(path.name for path in self.root.iterdir()), ["site", "ssss.yml"])
        self.assertEqual([path for path in (self.root / "site").rglob("*") if path.suffix in (".yml", ".yaml")], [])
