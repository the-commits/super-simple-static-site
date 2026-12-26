# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import os
import shutil
import subprocess
import tempfile
import unittest

from scaffolded import Scaffolded

SOMEONE = {"GIT_AUTHOR_NAME": "Someone", "GIT_AUTHOR_EMAIL": "someone@example.com", "GIT_COMMITTER_NAME": "Someone",
           "GIT_COMMITTER_EMAIL": "someone@example.com", "GIT_CONFIG_SYSTEM": os.devnull}
POST = "Date: 2026-01-02\n\n"


class Strict(Scaffolded):
    def setUp(self):
        super().setUp()
        self.source = self.root / "site/source"
        self.set_environment(LC_ALL="C")
        self.settings(dates={"published": True, "updated": True})
        self.page("blog/tea.md", POST + "Tea\n")
        self.ssss()

    def set_environment(self, **variables):
        before = dict(os.environ)
        self.addCleanup(lambda: (os.environ.clear(), os.environ.update(before)))
        os.environ.update(variables)

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.root, check=True, capture_output=True, env=os.environ | SOMEONE)

    def commit(self):
        self.git("init", "-q")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "Words")

    def change(self, updated=""):
        self.commit()
        self.page("blog/tea.md", updated + POST + "Green tea\n")
        self.commit()

    def assert_strict(self, code, *told, flags=()):
        result = self.ssss("--strict", *flags)
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        for text in told:
            self.assertIn(text, result.stdout + result.stderr)
        self.assertTrue((self.root / "site/build/index.html").is_file())


class Faults(Strict):
    def test_a_site_without_faults_passes(self):
        self.change("Updated: 2026-01-03\n")
        self.assert_strict(0)

    def test_a_forgotten_update_is_a_fault_only_when_it_is_asked_for(self):
        self.change()
        self.assert_strict(1, "blog/tea.md was changed", "1 warning")
        self.assertEqual(self.ssss("--read-only").returncode, 0)

    def test_all_faults_are_told_at_once_and_nothing_is_written(self):
        self.change()
        self.page("blog/milk.md", "Milk\n")
        self.assert_strict(1, "blog/tea.md was changed", "blog/milk.md has no Date", "2 warnings")
        self.assertEqual((self.root / "site/source/blog/milk.md").read_text(encoding="utf-8"), "Milk\n")

    def test_every_other_warning_is_a_fault_too(self):
        self.commit()
        self.settings(site={"url": "https://example.com/below"})
        self.assert_strict(1, "is not the root of its host", "1 warning")

    def test_pages_that_choose_to_have_no_dates_are_no_faults(self):
        self.page("blog/milk.md", "Date: no\nUpdated: no\n\nMilk\n")
        self.commit()
        self.page("blog/milk.md", "Date: no\nUpdated: no\n\nOat milk\n")
        self.commit()
        self.assert_strict(0)

    def test_it_is_refused_where_nothing_is_built(self):
        for flag in ("--serve", "--convert-dates", "--init", "--customize", "--scaffold"):
            result = self.ssss("--strict", flag)
            self.assertEqual((result.returncode, "--strict checks a build" in result.stderr), (2, True), flag)

    def test_a_name_that_starts_with_a_space_is_not_taken_for_another(self):
        for source in (".", "site/source"):
            self.settings(source=source)
            for tea, spaced in (("Tea", "Milk"), ("Green tea", "Tea")):
                for name, text in (("tea.md", tea), (" tea.md", spaced)):
                    (self.root / source / name).write_text("Updated: yes\n" + POST + text + "\n", encoding="utf-8")
                self.commit()
            told = self.ssss("--strict").stderr
            self.assertIn("\ntea.md was changed", "\n" + told)
            self.assertIn("\n tea.md was changed", "\n" + told)

    def test_a_change_that_is_not_committed_is_a_fault(self):
        self.commit()
        self.page("blog/tea.md", POST + "Green tea\n")
        self.assert_strict(1, "blog/tea.md was changed after the last commit")

    def test_dates_that_only_an_older_version_has_saved_are_a_fault(self):
        (self.root / "ssss.dates.yml").write_text("blog/tea.md: {published: 2026-01-02, updated: 2026-01-05, text: x}\n",
                                                  encoding="utf-8")
        self.commit()
        before = (self.root / "ssss.dates.yml").read_bytes()
        self.assert_strict(1, "ssss.dates.yml has dates that aren't in the pages")
        self.assertEqual((self.root / "ssss.dates.yml").read_bytes(), before)


class NotChecked(Strict):
    def remove_object(self, name):
        found = subprocess.run(["git", "rev-parse", name], cwd=self.root, check=True, text=True, capture_output=True).stdout
        (self.root / ".git/objects" / found[:2] / found[2:].strip()).unlink()

    def test_without_git(self):
        self.assert_strict(3, "Updated wasn't checked", "not a git repository")
        with tempfile.TemporaryDirectory() as empty:
            self.set_environment(PATH=empty)
            self.assert_strict(3, "Updated wasn't checked", "git")

    def test_when_the_owner_is_another(self):
        self.commit()
        self.set_environment(GIT_TEST_ASSUME_DIFFERENT_OWNER="1", GIT_CONFIG_SYSTEM=os.devnull)
        self.assert_strict(3, "safe.directory")

    def test_when_git_does_not_have_every_post(self):
        for ignored in ("site/\n", "site/source/blog\n"):
            shutil.rmtree(self.root / ".git", ignore_errors=True)
            (self.root / ".gitignore").write_text(ignored, encoding="utf-8")
            self.commit()
            self.assert_strict(3, ".md isn't in the last commit")

    def test_when_the_blog_is_a_link(self):
        shutil.move(self.source / "blog", self.root / "posts")
        (self.source / "blog").symlink_to(self.root / "posts")
        self.commit()
        self.assert_strict(3, "isn't in the last commit")

    def test_when_a_link_became_a_page(self):
        post = self.source / "blog/tea.md"
        post.rename(self.root / "tea.txt")
        post.symlink_to(self.root / "tea.txt")
        self.commit()
        post.unlink()
        self.page("blog/tea.md", POST + "Green tea\n")
        self.commit()
        self.assert_strict(3, "blog/tea.md was a symbolic link before the last commit")

    def test_when_the_older_text_is_gone(self):
        self.change()
        self.remove_object("HEAD^:site/source/blog/tea.md")
        self.assert_strict(3, "Updated wasn't checked", "blog/tea.md")

    def test_when_the_commit_before_the_last_is_gone(self):
        self.change()
        self.remove_object("HEAD^")
        self.assert_strict(3, "git can't tell when the last commit was made")

    def test_when_the_name_of_a_page_has_a_line_break(self):
        self.settings(data=r"(?s).*\.md$")
        for text in ("Tea\n", "Green tea\n"):
            self.page("blog/a\nb.md", POST + text)
            self.commit()
        self.assert_strict(3, "Updated wasn't checked")

    def test_a_reason_is_told_also_where_it_can_not_be_printed(self):
        self.commit()
        self.page("blog/å.md", POST + "Tea\n")
        self.set_environment(PYTHONIOENCODING="ascii")
        self.assert_strict(3, "blog/\\xe5.md isn't in the last commit")

    def test_when_a_filter_is_missing(self):
        (self.root / ".gitattributes").write_text("*.md filter=missing\n", encoding="utf-8")
        self.change()
        for key, value in (("required", "true"), ("smudge", "no-such-program")):
            self.git("config", "filter.missing." + key, value)
        self.assert_strict(3, "Updated wasn't checked")

    def test_one_page_that_asks_for_it_is_enough(self):
        self.settings(dates={"published": True})
        self.page("blog/tea.md", "Updated: yes\n" + POST + "Tea\n")
        self.assert_strict(3, "Updated wasn't checked")

    def test_in_a_clone_with_only_one_commit(self):
        self.change("Updated: 2026-01-03\n")
        clone = self.root.with_name(self.root.name + "-clone")
        self.addCleanup(shutil.rmtree, clone)
        for depth, code, told in (("1", 3, "fetch-depth: 2"), ("2", 0, "")):
            shutil.rmtree(clone, ignore_errors=True)
            self.git("clone", "-q", "--depth", depth, "file://" + str(self.root), str(clone))
            self.root, original = clone, self.root
            self.assert_strict(code, told)
            self.root = original

    def test_the_first_commit_has_nothing_to_check(self):
        self.commit()
        self.assert_strict(0)

    def test_a_site_that_has_no_automatic_updated(self):
        self.settings(dates={"published": True})
        self.assert_strict(0)

    def test_a_fault_wins(self):
        self.page("blog/milk.md", "Milk\n")
        self.assert_strict(1, "1 warning", "Updated wasn't checked")


if __name__ == "__main__":
    unittest.main()
