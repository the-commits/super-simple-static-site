# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import gzip
import os
import re
import shutil
import xml.etree.ElementTree as ElementTree
from email.utils import parsedate_to_datetime
from pathlib import Path

import yaml

from ssss.common.application.variables import scaffold_directory
from tests.scaffolded import Scaffolded


class Refusing(Scaffolded):
    def refused(self, *reasons, args=()):
        result = self.ssss(*args)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        for reason in reasons:
            self.assertIn(reason, result.stdout)

    def replace_settings(self, content):
        (self.root / "ssss.yml").write_text(content, encoding="utf-8")


class PagesWithAnotherExtension(Scaffolded):
    def test_a_post_is_the_same_in_every_list(self):
        self.settings(data=r".*\.(md|markdown)$")
        self.page("blog/mark.markdown", "Title: Marked\nDate: 2026-05-05\nTopics: Odd\n\nText\n")
        self.page("blog/index.markdown", "Title: Not a post\n\nText\n")
        (self.root / "site/source/blog/index.md").unlink()
        self.page("list.md", '{% for post in posts("blog") %}[{{ post.title }}]{% endfor %}')
        built = self.build()
        self.assertIn("[Marked]", self.text(built, "list.html"))
        self.assertNotIn("[Not a post]", self.text(built, "list.html"))
        for name in ("rss.xml", "blog/topics/odd.html"):
            self.assertIn("Marked", self.text(built, name))


class TwoFilesForOnePage(Scaffolded):
    def test_only_the_file_that_is_built_is_listed(self):
        self.settings(data=r".*\.(md|markdown)$")
        self.page("blog/guide.markdown", "Title: Old guide\nDate: 2026-12-02\nTopics: Rust, Legacy\n\nText\n")
        self.page("blog/guide.md", "Title: New guide\nDate: 2026-12-01\nTopics: Rust\n\nText\n")
        self.page("list.md", '{% for topic in all_topics() %}[{{ topic.title }} {{ topic.count }}]{% endfor %}')
        built = self.build()
        for name in ("blog/index.html", "blog/topics/rust.html", "rss.xml"):
            self.assertIn("New guide", self.text(built, name))
            self.assertNotIn("Old guide", self.text(built, name))
        self.assertIn("[Rust 1]", self.text(built, "list.html"))
        self.assertNotIn("blog/topics/legacy.html", built)


class TheSameEverywhere(Scaffolded):
    def test_the_feed_has_the_newest_post_first_as_the_lists_have(self):
        for name, day in (("a", "2026-12-01"), ("b", "2026-12-05"), ("c", "2026-12-03")):
            self.page("blog/" + name + ".md", "Title: Post " + name + "\nDate: " + day + "\n\nText\n")
        self.page("blog/undated.md", "Title: Post without\nDate: no\n\nText\n")
        built = self.build()
        for name in ("blog/index.html", "rss.xml", "feed.xml"):
            self.assertEqual(re.findall("Post (?:[abc]|without)(?=<)", self.text(built, name)),
                             ["Post b", "Post c", "Post a", "Post without"], name)

    def test_a_post_without_a_title_is_called_what_its_heading_says(self):
        self.page("blog/no-title.md", "Date: 2026-12-05\nTopics: Rust\n\nFirst.\n\n# The *real* heading\n")
        self.page("blog/setext.md", "Another heading\n===============\n\nText\n")
        self.page("blog/no-heading.md", "Date: 2026-12-04\n\nText\n")
        built = self.build()
        for name in ("blog/index.html", "rss.xml", "llms.txt"):
            for title in ("The real heading", "Another heading", "No Heading"):
                self.assertIn(title, self.text(built, name), name)
        self.assertIn("The real heading", self.text(built, "blog/topics/rust.html"))

    def test_a_post_with_tags_and_no_title_is_called_what_its_file_is_called(self):
        for name, text in (("heading", "# {{ site.title }}\n"), ("comment", "{#\nremember a picture\n#}\n\n# Trip\n"),
                           ("hidden", "{#\n# Old heading\n#}\n\n# Trip\n"),
                           ("choice", "{% if false %}# No{% else %}# Yes{% endif %}\n")):
            self.page("blog/tag-in-" + name + ".md", "Date: 2026-12-01\n\n" + text)
        found = re.findall(r">(Tag In \w+|[^<]*[{}#][^<]*|Old heading|No)</a>", self.text(self.build(), "blog/index.html"))
        self.assertEqual(sorted(found), ["Tag In Choice", "Tag In Comment", "Tag In Heading", "Tag In Hidden"])

    def test_a_logo_in_capitals_is_not_the_title_of_a_page(self):
        self.page("_templates/default.j2", "<html><H1>Site Logo</H1>{{ content }}</html>")
        self.page("blog/plain.md", "# Blog post\n")
        built = self.build()
        self.assertIn("<title>Blog post</title>", self.text(built, "rss.xml"))
        self.assertNotIn("Site Logo", self.text(built, "llms.txt"))

    def test_a_page_is_the_same_with_and_without_a_title(self):
        text = "# Open\n\nA file starts with\n\n<?php\necho 1;\n"
        self.page("_templates/default.j2", "{{ content }}")
        self.page("blog/named.md", "Title: Open\n\n" + text)
        self.page("blog/unnamed.md", "Date: 2026-12-01\n\n" + text)
        built = self.build()
        self.assertEqual(built["blog/named.html"], built["blog/unnamed.html"])

    def test_a_heading_in_html_is_found_but_not_in_a_comment(self):
        self.page("blog/comment.md", "<!-- <h1>Old heading</h1> -->\n\n# New heading\n")
        self.page("blog/capitals.md", "<H1>Upper heading</H1>\n\nText\n")
        built = self.build()
        for name in ("blog/index.html", "rss.xml", "llms.txt"):
            for title in ("New heading", "Upper heading"):
                self.assertIn(title, self.text(built, name))
            self.assertNotIn("Old heading", re.sub("<description>.*?</description>", "", self.text(built, name)))


class OnlyBuiltFilesAreDeleted(Refusing):
    def files(self):
        return {path.relative_to(self.root): path.read_bytes() for path in self.root.rglob("*") if path.is_file()}

    def test_output_with_the_source_or_the_settings_in_it_is_refused(self):
        for output in (".", "site", "site/source", str(self.root), "site/build/../.."):
            with self.subTest(output=output):
                self.settings(output=output)
                before = self.files()
                self.refused("output", "is emptied before every build")
                self.assertEqual(self.files(), before)

    def test_output_reached_through_a_link_is_refused(self):
        (self.root / "public").symlink_to("site")
        self.settings(output="public")
        before = self.files()
        self.refused("is emptied before every build")
        self.assertEqual(self.files(), before)

    def test_output_among_the_source_files_is_refused(self):
        for output in ("site/source/blog", "site/source/static", "site/source/_templates"):
            with self.subTest(output=output):
                self.settings(output=output)
                self.page(output.removeprefix("site/source/") + "/mine.txt", "Mine")
                before = self.files()
                self.refused("holds files that ssss did not build")
                self.assertEqual(self.files(), before)

    def test_output_with_files_from_somewhere_else_is_refused(self):
        self.settings(output="public")
        (self.root / "public/deep").mkdir(parents=True)
        (self.root / "public/deep/thesis.txt").write_text("Mine", encoding="utf-8")
        before = self.files()
        self.refused("holds files that ssss did not build")
        self.assertEqual(self.files(), before)

    def test_a_site_from_another_tool_is_refused(self):
        self.settings(output="public")
        (self.root / "public/photos").mkdir(parents=True)
        for name in ("robots.txt", "index.php", "photos/one.jpg"):
            (self.root / "public" / name).write_text("Mine", encoding="utf-8")
        before = self.files()
        self.refused("holds files that ssss did not build")
        self.assertEqual(self.files(), before)

    def built_by_an_older_ssss(self, output, *args):
        self.settings(output=output)
        self.assertEqual(self.ssss(*args).returncode, 0)
        (self.root / output / ".ssss").unlink()

    def test_a_build_by_an_older_ssss_is_known(self):
        for output, args in (("site/build", ()), ("site/build", ("--no-feed", "--no-llm")), ("public", ()),
                             ("docs", ("--no-llm",)), ("dist", ("--no-feed",)), ("www", ("--no-sitemap", "--agent-ready")),
                             ("web", ("--no-feed", "--no-sitemap")), ("html", ("--no-feed", "--agent-ready"))):
            with self.subTest(output=output, args=args):
                self.built_by_an_older_ssss(output, *args)
                (self.root / output / "old.html").write_text("Old", encoding="utf-8")
                self.assertEqual(self.ssss().returncode, 0)
                self.assertTrue((self.root / output / ".ssss").is_file())
                self.assertFalse((self.root / output / "old.html").exists())

    def test_a_build_that_failed_in_an_older_ssss_can_be_built_again(self):
        built = self.root / "site/build"
        for path in built.iterdir():
            shutil.rmtree(path) if path.is_dir() else path.unlink()
        (built / "robots.txt").touch()
        (built / "index.html").write_text("Half", encoding="utf-8")
        self.assertEqual(self.ssss().returncode, 0)

    def test_the_usual_place_is_the_same_from_another_directory(self):
        self.built_by_an_older_ssss("site/build", "--no-feed", "--no-llm")
        site = self.root / "deep/site"
        site.parent.mkdir()
        (self.root / "site").rename(site)
        self.settings(source="deep/site/source", output="deep/site/build")
        self.assertEqual(self.ssss().returncode, 0)

    def test_a_build_with_windows_line_endings_is_known(self):
        self.built_by_an_older_ssss("public", "--no-feed")
        robots = self.root / "public/robots.txt"
        robots.write_bytes(robots.read_bytes().replace(b"\n", b"\r\n"))
        self.assertEqual(self.ssss().returncode, 0)

    def test_the_file_that_is_in_the_way_is_named(self):
        self.settings(output="public")
        (self.root / "public/deep").mkdir(parents=True)
        (self.root / "public/deep/.hidden").write_text("Mine", encoding="utf-8")
        self.refused("did not build, such as deep/.hidden", "also if an older ssss built it")

    def test_a_build_by_an_older_ssss_with_your_own_robots_is_known(self):
        self.page("robots.txt", "User-agent: *\nDisallow: /secret/\n")
        self.built_by_an_older_ssss("public")
        self.assertEqual(self.ssss().returncode, 0)

    def test_emptying_that_stopped_halfway_can_go_on(self):
        self.built_by_an_older_ssss("public")
        locked = self.root / "public/blog"
        locked.chmod(0o500)
        self.addCleanup(locked.chmod, 0o700)
        self.assertEqual(self.ssss().returncode, 1)
        self.assertTrue((self.root / "public/robots.txt").is_file())
        locked.chmod(0o700)
        self.assertEqual(self.ssss().returncode, 0)

    def emptied_by_hand(self):
        self.settings(output="public")
        self.assertEqual(self.ssss().returncode, 0)
        for path in (self.root / "public").iterdir():
            if path.name != ".ssss":
                shutil.rmtree(path) if path.is_dir() else path.unlink()

    def test_the_mark_of_a_build_does_not_give_away_what_came_after_it(self):
        self.emptied_by_hand()
        for name in ("index.html", "thesis.txt", "photos/one.jpg"):
            (self.root / "public" / name).parent.mkdir(exist_ok=True)
            (self.root / "public" / name).write_text("Mine", encoding="utf-8")
        before = self.files()
        self.refused("holds files that ssss did not build")
        self.assertEqual(self.files(), before)

    def test_a_mark_that_cannot_be_changed_is_kept(self):
        self.settings(output="public")
        (self.root / "public").mkdir()
        os.symlink("/proc/version", self.root / "public/.ssss")
        (self.root / "public/robots.txt").touch()
        self.assertEqual(self.ssss().returncode, 0)

    def test_an_old_build_in_the_source_is_not_published(self):
        self.settings(output="site/source/old")
        self.assertEqual(self.ssss().returncode, 0)
        self.settings(output="site/build")
        result = self.ssss()
        self.assertIn("Skipping old in the source, because ssss built it", result.stdout + result.stderr)
        self.assertEqual([name for name in self.build() if name.startswith("old/")], [])

    def test_a_directory_with_only_one_of_the_two_files_is_published(self):
        for name in ("one/.ssss", "two/robots.txt", ".ssss", "robots.txt"):
            self.page(name, "")
        self.page("one/page.md", "One")
        self.page("two/page.md", "Two")
        built = self.build()
        for name in ("index.html", "one/page.html", "two/page.html"):
            self.assertIn(name, built)

    def test_an_address_with_a_space_is_known(self):
        self.settings(url="https://example.com/my site")
        self.built_by_an_older_ssss("public", "--no-feed")
        self.assertEqual(self.ssss().returncode, 0)

    def test_a_build_that_is_emptied_by_hand_can_be_built_again(self):
        self.emptied_by_hand()
        self.assertEqual(self.ssss().returncode, 0)
        self.assertTrue((self.root / "public/index.html").is_file())

    def test_a_build_with_some_files_removed_or_added_is_still_a_build(self):
        (self.root / "site/build/llms.txt").unlink()
        (self.root / "site/build/index.html.gz").write_bytes(b"old")
        self.assertNotIn("index.html.gz", self.build())

    def test_a_build_that_failed_or_was_killed_can_be_built_again(self):
        self.settings(output="public")
        self.page("wrong.md", "{{ nothing.here }}")
        self.assertEqual(self.ssss().returncode, 1)
        self.assertTrue((self.root / "public/index.html").exists())
        self.assertEqual((self.root / "public/robots.txt").read_bytes(), b"")
        self.page("wrong.md", "Right")
        self.assertEqual(self.ssss().returncode, 0)

    def test_a_build_that_was_changed_in_place_is_still_a_build(self):
        self.settings(output="public")
        self.assertEqual(self.ssss("--no-llm", "--no-feed").returncode, 0)
        for path in (self.root / "public").rglob("*"):
            if path.is_file():
                path.write_bytes(gzip.compress(path.read_bytes()))
        self.assertEqual(self.ssss("--no-llm", "--no-feed").returncode, 0)

    def test_a_link_in_the_output_never_leads_to_your_file(self):
        self.settings(output="public")
        self.assertEqual(self.ssss().returncode, 0)
        (self.root / "mine.txt").write_text("Mine", encoding="utf-8")
        (self.root / "public/robots.txt").unlink()
        (self.root / "public/robots.txt").symlink_to(self.root / "mine.txt")
        self.assertEqual(self.ssss().returncode, 0)
        self.assertEqual((self.root / "mine.txt").read_text(encoding="utf-8"), "Mine")

    def test_a_file_name_that_is_no_text_can_be_named(self):
        self.settings(output="public")
        (self.root / "public").mkdir()
        (self.root / "public" / os.fsdecode(b"\xff.txt")).write_text("Mine", encoding="utf-8")
        self.refused("holds files that ssss did not build")

    def test_a_mark_that_is_no_file_is_refused(self):
        self.settings(output="public")
        (self.root / "public/.ssss").mkdir(parents=True)
        self.refused(".ssss", "is no file")

    def test_a_page_among_the_files_of_the_repository_is_not_read(self):
        name = ".git/logs/refs/heads/fix-index.html"
        (self.root / "site/build" / name).parent.mkdir(parents=True)
        (self.root / "site/build" / name).write_text('<link rel="stylesheet" href="/static/css/ssss.css">', encoding="utf-8")
        self.assertNotIn(name, self.text(self.build(), "sitemap.xml"))

    def test_what_only_looks_like_a_build_is_refused(self):
        robots = "User-agent: *\nAllow: /\n\nSitemap: https://example.com/sitemap.xml"
        for files in ({"robots.txt": robots, "sitemap.xml": "<urlset/>"},
                      {"robots.txt": robots, "llms.txt": "# Mine\n"},
                      {"robots.txt": robots, "rss.xml": "<rss>1</rss>", "feed.xml": "<rss>2</rss>"},
                      {"robots.txt": robots, "rss.xml": "", "feed.xml": ""},
                      {"robots.txt": "User-agent: *\nDisallow: /wp-admin/\n", "rss.xml": "<rss/>", "feed.xml": "<rss/>"},
                      {"rss.xml": "<rss/>", "feed.xml": "<rss/>"}):
            with self.subTest(files=sorted(files)):
                shutil.rmtree(self.root / "public", ignore_errors=True)
                (self.root / "public").mkdir()
                for name, text in files.items():
                    (self.root / "public" / name).write_text(text, encoding="utf-8")
                self.settings(output="public")
                self.refused("holds files that ssss did not build", "empty this one yourself")

    def test_the_repository_in_the_output_is_kept(self):
        for kind in ("clone", "worktree"):
            with self.subTest(kind=kind):
                output = self.root / kind
                self.settings(output=kind)
                output.mkdir()
                if kind == "clone":
                    (output / ".git").mkdir()
                    (output / ".git/HEAD").write_text("ref: refs/heads/pages\n", encoding="utf-8")
                    kept = output / ".git/HEAD"
                else:
                    kept = output / ".git"
                    kept.write_text("gitdir: /somewhere/else\n", encoding="utf-8")
                before = kept.read_bytes()
                for _ in range(2):
                    self.assertEqual(self.ssss().returncode, 0)
                    self.assertEqual(kept.read_bytes(), before)
                self.assertTrue((output / "index.html").is_file())

    def test_a_repository_with_files_of_its_own_is_refused(self):
        self.settings(output="public")
        (self.root / "public/.git").mkdir(parents=True)
        (self.root / "public/.git/HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
        (self.root / "public/thesis.txt").write_text("Mine", encoding="utf-8")
        self.refused("holds files that ssss did not build")
        self.assertEqual((self.root / "public/thesis.txt").read_text(encoding="utf-8"), "Mine")

    def test_output_with_only_empty_files_is_used(self):
        self.settings(output="public")
        (self.root / "public").mkdir()
        (self.root / "public/.gitkeep").touch()
        self.assertEqual(self.ssss().returncode, 0)

    def test_a_build_that_stopped_halfway_can_be_built_again(self):
        self.settings(output="public")
        self.page("zebra.md", "{{ nothing.here.at.all }}")
        self.refused("zebra.md")
        self.assertTrue(any((self.root / "public").iterdir()))
        self.page("zebra.md", "Fixed")
        result = self.ssss()
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_output_of_its_own_inside_the_source_works(self):
        self.settings(output="site/source/_out")
        for _ in range(2):
            self.assertEqual(self.ssss().returncode, 0)
            self.assertTrue((self.root / "site/source/_out/index.html").is_file())

    def test_the_whole_directory_can_be_the_source(self):
        self.settings(source=".", output="public")
        for name, content in (("_templates/default.j2", "{{ content }}"), ("index.md", "# A\n")):
            self.page("../../" + name, content)
        shutil.rmtree(self.root / "site")
        for _ in range(2):
            result = self.ssss()
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual((self.root / "public/index.html").read_text(encoding="utf-8"), "<h1>A</h1>")

    def test_files_behind_a_link_in_the_build_are_kept(self):
        kept = self.root / "photos/one.txt"
        kept.parent.mkdir()
        kept.write_text("precious", encoding="utf-8")
        (self.root / "site/build/media").symlink_to(kept.parent)
        (self.root / "site/build/broken").symlink_to("nowhere")
        self.build()
        self.assertEqual(kept.read_text(encoding="utf-8"), "precious")
        self.assertFalse((self.root / "site/build/media").is_symlink())
        self.assertFalse((self.root / "site/build/broken").is_symlink())

    def test_a_missing_source_leaves_the_build_alone(self):
        self.build()
        self.settings(source="site/sorce")
        before = self.files()
        self.refused("source directory not found", "site/sorce")
        self.assertEqual(self.files(), before)
        self.assertFalse((self.root / "site/sorce").exists())

    def test_init_creates_directories_and_settings_only(self):
        (self.root / "public").mkdir()
        (self.root / "public/mine.txt").write_text("mine", encoding="utf-8")
        self.settings(output="public", source="content")
        before = self.files()
        self.assertEqual(self.ssss("--init").returncode, 0)
        self.assertEqual(self.files(), before)
        self.assertTrue((self.root / "content/_templates").is_dir())


class UnusableSettings(Refusing):
    def test_invalid_yaml_names_the_line(self):
        for content in ("site:\n  title: My site: the best\n", "site:\n  twitter: @me\n"):
            with self.subTest(content=content):
                self.replace_settings(content)
                self.refused("line 2")
        self.replace_settings("site:\n  since: 2026-13-45\n")
        self.refused("ssss.yml", "month")

    def test_settings_that_are_no_names_and_values(self):
        for content, name in (("- a\n", "ssss.yml"), ("site: yes\n", "site")):
            with self.subTest(content=content):
                self.replace_settings(content)
                self.refused(name + " must hold names and values")

    def test_settings_of_the_wrong_kind(self):
        for name, value in (("source", 5), ("output", ["a"]), ("data", {"a": 1})):
            with self.subTest(name=name):
                self.setUp()
                self.settings(**{name: value})
                self.refused(name + " must be text")

    def test_data_that_is_no_pattern(self):
        self.settings(data="*.md")
        self.refused("data is no regular expression: *.md")

    def test_settings_in_another_encoding(self):
        (self.root / "ssss.yml").write_bytes("site:\n  title: Å\n".encode("latin-1"))
        self.refused("ssss.yml", "utf-8")

    def test_paths_that_are_no_files_or_directories(self):
        self.refused("is a directory. Name a file in it", args=("-c", "site"))
        self.page("../notes.txt", "x")
        self.settings(output="site/notes.txt")
        self.refused("site/notes.txt")

    def test_unknown_encoding(self):
        for encoding in ("latin-99", "rot13", "hex"):
            with self.subTest(encoding=encoding):
                self.settings(encoding=encoding)
                self.refused("encoding is unknown: " + encoding)

    def test_an_encoding_can_be_a_number(self):
        self.settings(encoding=1252)
        (self.root / "site/source/page.md").write_bytes(b"# \xe5\x80\n")
        self.assertIn(b"<h1>\xe5\x80</h1>", self.build()["page.html"])

    def test_blog_url_with_the_name_of_a_built_file(self):
        self.page("about.md", "# About\n")
        for url in ("/index.html", "/about.html", "/about.html/news", "/sitemap.xml", "/rss.xml", "/feed.xml", "/llms.txt",
                    "/robots.txt"):
            with self.subTest(url=url):
                self.settings(site={"blog_url": url})
                self.refused("blog_url " + url + " is taken")


class BlankSettings(Scaffolded):
    def test_blank_values_are_empty(self):
        for name in ("title", "description", "author", "url", "email", "image", "twitter", "language", "breadcrumbs", "extra"):
            with self.subTest(name=name):
                self.setUp()
                self.settings(site={name: None})
                built = self.build()
                texts = [self.text(built, file) for file in ("index.html", "blog/first-post.html", "rss.xml", "llms.txt",
                                                             "sitemap.xml", "robots.txt")]
                self.assertNotIn("None", "".join(texts))

    def test_a_blank_title_leaves_no_dash(self):
        self.settings(site={"title": None})
        self.assertIn("<title>Hello, World!</title>", self.text(self.build(), "blog/first-post.html"))

    def test_blank_settings_of_your_own_are_none_as_before(self):
        self.settings(site={"social": None})
        self.page("a.html", "{% if site.social.mastodon %}x{% endif %}{% if social is none %}none{% endif %}")
        self.assertEqual(self.text(self.build(), "a.html"), "none")

    def test_blank_sections_are_as_good_as_none(self):
        (self.root / "ssss.yml").write_text("site:\n", encoding="utf-8")
        self.assertIn("Site Name", self.text(self.build(), "index.html"))

    def test_numbers_are_text(self):
        self.settings(site={"title": 2026, "description": 1999, "author": 7})
        page = self.text(self.build(), "index.html")
        self.assertIn('<meta name="description" content="1999">', page)
        self.assertIn('<meta name="author" content="7">', page)


class UnusableSources(Refusing):
    def test_errors_in_a_layout_name_the_layout(self):
        path = self.root / "site/source/_templates/base.html"
        path.write_text("one\ntwo {{ foo.bar }}\n", encoding="utf-8")
        self.refused("_templates/base.html, line 2: 'foo' is undefined")
        path.write_bytes(b"one \xe5\n")
        self.refused("Unable to decode _templates/base.html")

    def test_errors_in_a_page_name_the_line(self):
        self.page("page.md", "Title: A\n\n# A\n\n{{ 'a' + 1 }}\n")
        self.refused("page.md, line 5: can only concatenate str")

    def test_undecodable_special_template(self):
        (self.root / "site/source/_templates/rss.xml.j2").write_bytes(b"one \xe5\n")
        self.refused("Unable to decode", "rss.xml.j2")

    def test_a_heading_that_the_encoding_does_not_have_is_no_title(self):
        self.settings(encoding="latin-1")
        self.page("blog/a-dash.md", "# C &mdash; D\n\nText\n")
        self.page("titles.txt", "{% for post in posts('blog') %}{{ post.title }}\n{% endfor %}")
        self.assertIn(b"A Dash\n", self.build()["titles.txt"])

    def test_a_listed_page_that_is_not_built_can_have_any_encoding(self):
        parts = self.root / "site/source/_parts"
        parts.mkdir()
        (parts / "a-part.md").write_bytes(b"# Heading\n\n" + b"Words. " * 3000 + b"\xe5\n")
        self.page("titles.txt", "{% for post in posts('_parts') %}{{ post.title }}\n{% endfor %}")
        self.assertEqual(self.build()["titles.txt"], b"A Part\n")

    def test_text_that_the_encoding_does_not_have(self):
        self.settings(encoding="latin-1", site={"title": "A \u2014 B"})
        self.refused("blog/first-post.md: the encoding lacks '\\u2014' (EM DASH). It can come from the page, ssss.yml")

    def test_a_name_that_the_encoding_does_not_have(self):
        self.settings(encoding="latin-1")
        self.page("blog/\u03a9.md", "Text\n")
        self.refused("blog/index.md: the encoding lacks '\\u03a9' (GREEK CAPITAL LETTER OMEGA)")
        self.page("blog/\u03a9.md", "Title: Omega\n\nText\n")
        self.assertIn(b'<a href="/blog/%CE%A9.html">Omega</a>', self.build()["blog/index.html"])

    def test_a_name_with_bytes_that_are_no_letters(self):
        os.mkdir(self.root / "site/source/docs")
        Path(os.fsdecode(os.fsencode(self.root / "site/source/docs") + b"/caf\xe9.md")).write_text("Text\n", encoding="utf-8")
        self.refused("llms.txt: the encoding lacks '\\udce9' (a letter without a name)")

    def test_a_name_with_bytes_that_are_no_letters_can_be_printed(self):
        page = Path(os.fsdecode(os.fsencode(self.root / "site/source") + b"/caf\xe9.md"))
        page.write_text("{{ nothing.here }}\n", encoding="utf-8")
        self.refused("caf\\udce9.md, line 1: 'nothing' is undefined")

    def test_a_markdown_copy_can_say_letters_that_the_encoding_does_not_have(self):
        self.settings(encoding="latin-1")
        self.page("a-dash.md", "# C &mdash; D\n\nText\n")
        self.page("\u03a9.md", "Text\n")
        built = self.build("--agent-ready")
        for name, title in (("a-dash.md", "C \u2014 D"), ("\u03a9.md", "\u03a9")):
            header = built[name].decode("latin-1").split("---\n")[1]
            self.assertEqual(yaml.safe_load(header)["title"], title)

    def test_a_missing_layout_part_of_your_own(self):
        self.page("_templates/default.j2", "{% include '_templates/sidebar.html' %}")
        self.refused("_templates/sidebar.html is missing")

    def test_template_errors_name_the_file(self):
        for name, content, reason in (
            ("page.md", "# A\n\n```\nkey: ${{ secrets.TOKEN }}\n```\n", "'secrets' is undefined"),
            ("app.js", "one\nclass A{#b=1}\n", "line 2"),
            ("_templates/default.j2", "one\n{% wrong %}\n", "line 2"),
            ("_templates/sitemap.xml.j2", "one\n{% wrong %}\n", "line 2"),
            ("_templates/llms.txt.j2", "{{ nothing.here }}\n", "'nothing' is undefined"),
        ):
            with self.subTest(name=name):
                self.setUp()
                self.page(name, content)
                self.refused(name.removeprefix("_templates/"), reason)

    def test_missing_file_that_a_page_includes(self):
        self.page("page.md", "# A\n\n{% include '_templates/base.html' %}\n")
        self.refused("page.md, line 3", "only layouts can include _templates/base.html")


class Feed(Scaffolded):
    def items(self, built, name="rss.xml"):
        channel = ElementTree.fromstring(built[name]).find("channel")
        return channel, {item.findtext("link").rsplit("/", 1)[1]: item for item in channel.iter("item")}

    def test_dates_are_written_the_way_rss_wants(self):
        dates = {"iso": ("2026-07-29", "2026-07-29T00:00:00+00:00"),
                 "short": ("2026-7-9", "2026-07-09T00:00:00+00:00"),
                 "time": ("2026-07-29 10:30", "2026-07-29T10:30:00+00:00"),
                 "short time": ("2026-7-9 10:30", "2026-07-09T10:30:00+00:00"),
                 "lines": ("July 29, 2026\n    Updated", "2026-07-29T00:00:00+00:00"),
                 "words": ("July 29, 2026", "2026-07-29T00:00:00+00:00"),
                 "mail": ("Wed, 29 Jul 2026 10:00:00 +0200", "2026-07-29T10:00:00+02:00")}
        for name, (written, _) in dates.items():
            self.page("blog/" + name + ".md", "Title: A\nDate: " + written + "\n\n# A\n")
        self.page("blog/soon.md", "Title: A\nDate: soon\n\n# A\n")
        self.page("blog/undated.md", "Title: A\n\n# A\n")
        built = self.build()
        for feed in ("rss.xml", "feed.xml"):
            items = self.items(built, feed)[1]
            for name, (_, moment) in dates.items():
                found = items[name.replace(" ", "%20") + ".html"].findtext("pubDate")
                self.assertRegex(found, r"^\w{3}, \d{2} \w{3} \d{4} \d{2}:\d{2}:\d{2} [+-]\d{4}$")
                self.assertEqual(parsedate_to_datetime(found).isoformat(), moment)
            self.assertIsNone(items["soon.html"].find("pubDate"))
            self.assertIsNone(items["undated.html"].find("pubDate"))

    def test_a_template_of_your_own_gets_the_dates_as_written(self):
        item = "{{ post.date }}<pubDate>{{ post.date }}</pubDate>"
        self.page("_templates/rss.xml.j2", "{% for post in posts if post.date %}" + item + "{% endfor %}")
        self.page("blog/first-post.md", "Date: 2026-07-29\n\n# A\n")
        self.assertEqual(self.text(self.build(), "rss.xml"), "2026-07-29<pubDate>Wed, 29 Jul 2026 00:00:00 +0000</pubDate>")

    def test_only_posts_are_in_it(self):
        self.page("about.md", "Title: About\n\nText\n")
        self.page("news.md", "Title: News\nDate: 2026-01-01\n\nText\n")
        self.page("blog/tagged.md", "Title: Tagged\nTopics: T\n\nText\n")
        self.page("blog/series/index.md", "Title: Series\n\nText\n")
        self.page("blog/series/part.md", "Title: Part\n\nText\n")
        self.page("blog/own.html", "<h1>Own</h1>")
        for blog_url in ("/blog", "/åsikter"):
            with self.subTest(blog_url=blog_url):
                self.settings(site={"blog_url": blog_url})
                built = self.build()
                for feed in ("rss.xml", "feed.xml"):
                    self.assertEqual(sorted(self.items(built, feed)[1]),
                                     ["first-post.html", "news.html", "own.html", "tagged.html"])

    def test_several_authors_stay_apart(self):
        self.page("a.md", "Author: Ann Lee\n    Bo Ek\n\n{% for name in author %}[{{ name }}]{% endfor %}\n")
        self.assertIn("[Ann Lee][Bo Ek]", self.text(self.build(), "a.html"))

    def test_language_is_the_sites(self):
        self.assertEqual(self.items(self.build())[0].findtext("language"), "en")
        self.settings(site={"language": "sv"})
        self.assertEqual(self.items(self.build())[0].findtext("language"), "sv")

    def test_a_heading_becomes_a_title_without_markup(self):
        self.page("blog/tips.md", "# Tips & Tricks with `ssss`, *fast*\n")
        built = self.build()
        self.assertEqual(self.items(built)[1]["tips.html"].findtext("title"), "Tips & Tricks with ssss, fast")
        self.assertIn("- [Tips & Tricks with ssss, fast](", self.text(built, "llms.txt"))

    def test_a_line_break_in_a_heading_becomes_a_space_in_a_title(self):
        for number, line_break in enumerate(("<br>", " <BR/> ", "  \n", '<br class="wide" />')):
            heading = "<h1>Fast" + line_break + "and<wbr>simple</h1>"
            self.page("blog/break-" + str(number) + ".md", "Date: 2026-01-01\n\n" + heading + "\n\nText\n")
        self.page("blog/only-a-space.md", "# &nbsp;\n\nText\n")
        built = self.build("--agent-ready")
        for name in ("blog/index.html", "llms.txt"):
            self.assertEqual(self.text(built, name).count("Fast andsimple"), 4)
            self.assertIn("Only A Space", self.text(built, name))
        self.assertIn("title: Fast andsimple\n", self.text(built, "blog/break-0.md"))
        self.assertEqual(self.items(built)[1]["break-0.html"].findtext("title"), "Fast andsimple")

    def test_texts_on_several_lines_are_joined(self):
        texts = "Title: A long\n    title\nAuthor: One\n    Two\nDescription: First\n    second\nDate: 2026-01-01\n    again\n"
        self.page("long.md", texts + "Image: a.png\nImage_alt: Three\n    horses\n\n# A\n")
        built = self.build()
        item = self.items(built)[1]["long.html"]
        self.assertEqual((item.findtext("title"), item.findtext("description")), ("A long title", "First second"))
        page = self.text(built, "long.html")
        self.assertIn('<meta property="og:title" content="A long title">', page)
        self.assertIn('<meta name="author" content="One, Two">', page)
        self.assertIn('<meta property="og:image:alt" content="Three horses">', page)
        self.assertNotIn("again", page)


class SpecialFiles(Scaffolded):
    def test_one_slash_between_the_site_and_the_page(self):
        self.settings(site={"url": "https://example.com/"})
        built = self.build()
        for name in ("sitemap.xml", "rss.xml", "feed.xml", "llms.txt", "robots.txt"):
            with self.subTest(name=name):
                self.assertIn("https://example.com/", self.text(built, name))
                self.assertNotRegex(self.text(built, name), "example.com//")

    def test_nothing_links_to_a_file_that_is_left_out(self):
        omitted = {"--no-sitemap": ("sitemap.xml",), "--no-feed": ("rss.xml", "feed.xml"), "--no-llm": ("llms.txt",)}
        for flag, files in omitted.items():
            with self.subTest(flag=flag):
                everything = "".join(text.decode("utf-8") for text in self.build(flag).values())
                for file in files:
                    self.assertNotIn("example.com/" + file, everything)

    def test_everything_that_is_built_is_linked_to(self):
        built = self.build()
        page = self.text(built, "index.html")
        for file in ("rss.xml", "sitemap.xml", "llms.txt"):
            self.assertIn('href="https://example.com/' + file + '"', page)
        self.assertTrue(self.text(built, "robots.txt").endswith("Allow: /\n\nSitemap: https://example.com/sitemap.xml"))
        self.assertTrue(self.text(built, "llms.txt").endswith(
            "## Feeds\n\n- RSS: https://example.com/rss.xml\n- Sitemap: https://example.com/sitemap.xml"))

    def test_llms_txt_starts_the_way_browsers_recognize(self):
        self.assertTrue(self.build()["llms.txt"].startswith(b"\xef\xbb\xbf# "))

    def test_a_file_of_your_own_is_kept(self):
        own = ("robots.txt", "sitemap.xml", "rss.xml", "feed.xml", "llms.txt")
        for name in own:
            self.page(name, "Mine: {{ site.url }}")
        built = self.build()
        for name in own:
            self.assertEqual(self.text(built, name), "Mine: https://example.com")

    def test_feed_is_a_copy_of_your_own_rss(self):
        self.page("rss.xml", "<rss>{{ site.url }}</rss>")
        for flags in ((), ("--no-feed",)):
            built = self.build(*flags)
            self.assertEqual((built["rss.xml"], built["feed.xml"]), (b"<rss>https://example.com</rss>",) * 2)

    def test_an_rss_of_your_own_that_becomes_a_page_is_no_feed(self):
        self.settings(data=r".*\.(md|xml)")
        self.page("rss.xml", "Text")
        built = self.build()
        self.assertIn("rss.html", built)
        self.assertNotIn("feed.xml", built)

    def test_a_feed_layout_of_your_own_can_choose_among_all_pages(self):
        self.page("guide/one.md", "# One\n")
        self.page("_templates/rss.xml.j2", "{% for page in pages %}<{{ page.url }}>{% endfor %}"
                                           "{% for post in posts %}[{{ post.url }}]{% endfor %}")
        feed = self.text(self.build(), "rss.xml")
        self.assertIn("</guide/one.html>", feed)
        self.assertIn("[/blog/first-post.html]", feed)
        self.assertNotIn("[/guide/one.html]", feed)

    def test_a_file_of_your_own_is_linked_to_also_when_ssss_writes_none(self):
        for name in ("sitemap.xml", "rss.xml", "llms.txt"):
            self.page(name, "Mine")
        built = self.build("--no-sitemap", "--no-feed", "--no-llm")
        self.assertIn("Sitemap: https://example.com/sitemap.xml", self.text(built, "robots.txt"))
        for name in ("sitemap.xml", "rss.xml", "llms.txt"):
            self.assertIn('href="https://example.com/' + name + '"', self.text(built, "index.html"))

    def test_blank_sitemap_values_become_the_usual_ones(self):
        self.page("q.md", "Title: Q\nchangefreq:\npriority:\n\n# Q\n")
        sitemap = self.text(self.build(), "sitemap.xml")
        self.assertRegex(sitemap, r"q\.html</loc>\s*<changefreq>monthly</changefreq>\s*<priority>0\.5</priority>")

    def test_pages_from_files_with_another_extension_are_described(self):
        self.settings(data=r".*\.(md|markdown)$")
        self.page("x.markdown", "Title: Real\nDescription: Told\nDate: 2026-01-01\npriority: 0.9\n\n# Heading\n")
        built = self.build()
        described = r"(?s)<title>Real</title>.*<description>Told</description>\s*<pubDate>Thu, 01 Jan"
        self.assertRegex(self.text(built, "rss.xml"), described)
        self.assertIn("<priority>0.9</priority>", self.text(built, "sitemap.xml"))


class Pages(Scaffolded):
    def test_a_tag_that_trims_after_the_header_takes_no_text_with_it(self):
        for name, header in (("plain", "Title: Trim\nDate: 2026-12-10\n\n"), ("fenced", "---\nTitle: Trim\n---\n"),
                             ("none", ""), ("blank", "Title: Trim\n\n\n\n"),
                             ("tag", "Title: Trim\nNote: {% set who = 'Ann' %}\n\n")):
            with self.subTest(name=name):
                tag = "{%- set name = who | default('Ann') -%}"
                self.page(name + ".md", header + tag + "\n\nFirst by {{ name }}.\n\nSecond.\n")
                page = self.text(self.build(), name + ".html")
                self.assertIn("<p>First by Ann.</p>\n<p>Second.</p>", page)

    def test_a_header_that_cannot_be_read_names_its_page(self):
        page = self.root / "site/source/blog/swedish.md"
        page.write_bytes("Title: Åäö\n\nText\n".encode("latin-1"))
        result = self.ssss()
        self.assertEqual(result.returncode, 1)
        self.assertIn("Unable to decode", result.stdout + result.stderr)
        self.assertIn("swedish.md", result.stdout + result.stderr)

    def test_a_page_that_is_not_utf_16_is_named(self):
        self.settings(encoding="utf-16")
        result = self.ssss()
        self.assertEqual(result.returncode, 1)
        self.assertRegex(result.stdout + result.stderr, r"Unable to decode .*\.(md|j2|css)")

    def test_an_empty_title_leaves_no_empty_link(self):
        self.page("blog/quiet-day.md", "Title:\nDate: 2026-12-06\n\nText\n")
        self.assertRegex(self.text(self.build(), "blog/index.html"), r">\s*Quiet Day\s*</a>")

    def test_a_byte_order_mark_does_not_hide_the_frontmatter(self):
        self.page("blog/bom.md", "\ufeffTitle: Marked\nDate: 2026-01-01\n\n# {{ title }}\n")
        built = self.build("--agent-ready")
        page = self.text(built, "blog/bom.html")
        self.assertIn('<meta property="og:title" content="Marked">', page)
        self.assertNotIn("Title:", page)
        self.assertIn(">Marked</a>", self.text(built, "blog/index.html"))
        self.assertNotIn("\ufeff", page + self.text(built, "blog/bom.md"))

    def test_only_markdown_becomes_pages(self):
        self.page("file.zip.md5", "abc  file.zip\n")
        self.page("x.mdx", "hello\n")
        built = self.build()
        self.assertEqual(self.text(built, "file.zip.md5"), "abc  file.zip")
        self.assertIn("x.mdx", built)
        self.assertNotIn("x.html", built)

    def test_a_layout_with_the_whole_stem_comes_first(self):
        for name in ("v1.md", "v1.2.md"):
            self.page(name, "# A\n")
        self.page("_templates/__v1.j2", "first")
        self.assertEqual(self.text(self.build(), "v1.2.html"), "first")
        self.page("_templates/__v1.2.j2", "second")
        built = self.build()
        self.assertEqual((self.text(built, "v1.html"), self.text(built, "v1.2.html")), ("first", "second"))

    def test_two_sources_of_the_same_page_are_told(self):
        self.page("about.md", "# Markdown\n")
        self.page("about.html", "<h1>HTML</h1>\n")
        result = self.ssss()
        self.assertEqual(result.returncode, 0)
        self.assertIn("about.html and about.md both become about.html: about.md is used", result.stderr)
        self.assertIn("Markdown</h1>", (self.root / "site/build/about.html").read_text(encoding="utf-8"))

    def test_a_pdf_without_nul_bytes_is_copied(self):
        content = b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n1 0 obj<</Type/Catalog>>endobj\n%%EOF\n"
        (self.root / "site/source/cv.pdf").write_bytes(content)
        self.assertEqual(self.build()["cv.pdf"], content)

    def test_dates_in_words_are_valid_in_the_page(self):
        self.page("blog/d.md", "Title: D\nDate: July 29, 2026\n\n# D\n")
        self.page("blog/e.md", "Title: E\nDate: soon\n\n# E\n")
        built = self.build()
        self.assertIn('<time datetime="2026-07-29">July 29, 2026</time>', self.text(built, "blog/d.html"))
        self.assertRegex(self.text(built, "blog/e.html"), r'<p class="post-meta">\s*<span>soon</span>\s*</p>')

    def test_the_starter_templates_work_in_every_encoding(self):
        for path in scaffold_directory().rglob("*"):
            if path.is_file():
                self.assertTrue(path.read_bytes().isascii(), path.name)
        self.settings(encoding="latin-1")
        page = self.build()["blog/first-post.html"].decode("latin-1")
        self.assertIsNone(re.search("[^\x00-\x7f]", page))
        self.assertIn('<meta charset="iso8859-1">', page)
        self.assertIn("&larr; Back to blog", page)
        self.assertRegex(page, "<title>Hello, World! &mdash; It&#39;s: &#34;mine&#34;</title>")
