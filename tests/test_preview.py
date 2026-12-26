# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import gc
import os
import random
import re
import shutil
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

from PIL import Image
from scaffolded import Scaffolded

from ssss.common.application import application_default_config_data
from ssss.configuration.application import Application
from ssss.configuration.arguments import read_arguments
from ssss.configuration.settings import build_config, read_settings, with_defaults
from ssss.render.cache import NEWLY_SAVED
from ssss.render.site import Site
from ssss.serve.preview import Preview

LAYOUT = "<title>{{ title }}</title>{% for post in posts('blog') %}{{ post.title }}|{% endfor %}{{ content }}"


class Previewed(Scaffolded):
    FLAGS = ("--read-only",)

    def setUp(self):
        super().setUp()
        os.chdir(self.root)
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.shown = Path(temporary.name)
        self.preview = Preview(self.read_config, self.shown)

    def read_config(self):
        settings = with_defaults(application_default_config_data(), read_settings("ssss.yml"))
        return build_config(settings, read_arguments(self.FLAGS), "ssss.yml")

    def files(self):
        return {path: (path.read_bytes(), path.stat().st_mtime_ns) for path in self.root.rglob("*") if path.is_file()}

    def assert_same_as_a_build(self, told=""):
        built = self.build(*self.FLAGS)
        self.preview.forget()
        for name in random.sample(sorted(built), len(built)):
            if name != ".ssss":
                self.assertEqual(self.preview.show(name), built[name], told + name)


class SameAsABuild(Previewed):
    def test_every_file(self):
        self.page("blog/tea.md", "Title: Tea\nDate: 2026-01-02\nTopics: Drinks\n\nHello\n")
        self.page("photo.png", "not really")
        self.page("own.txt", "{{ site.title }}")
        self.assert_same_as_a_build()

    def test_smaller_copies_of_images(self):
        self.settings(images={"sizes": [40, 80], "lazy": True})
        for name in ("a.png", "blog/b.png"):
            Image.effect_noise((99, 60), 90 + len(name)).save(self.root / "site/source" / name)
        self.page("blog/tea.md", "Title: Tea\nDate: 2026-01-02\n\n![x](/a.png) ![x](b.png)\n")
        self.assert_same_as_a_build()

    def test_a_copy_is_there_when_its_page_was_shown(self):
        self.settings(images={"sizes": [40]})
        Image.effect_noise((99, 60), 90).save(self.root / "site/source/a.png")
        self.page("a.md", "![x](/a.png)\n")
        name = re.search(rb"resized/\S+", self.preview.show("a.html")).group().decode("utf-8")
        self.assertTrue(self.preview.show(name).startswith(b"\x89PNG"))
        self.assertFalse((self.shown / "whole").exists())
        secret = self.shown / "secret.txt"
        secret.write_text("secret")
        for outside in ("missing.png", "../../secret.txt", "../../" * 20 + str(secret), str(secret), "", "\0"):
            self.assertIsNone(self.preview.show("resized/" + outside), outside)

    def test_with_every_choice_that_moves_or_adds_files(self):
        self.settings(clean_urls=True, agent_ready=True, encoding="latin-1", site={"blog_url": "/news/all"})
        self.page("blog/tea.md", "Topics: Drinks\n\n# Tea & milk\n")
        self.page("rss.xml", "my own")
        self.assert_same_as_a_build()

    def test_an_older_build_in_the_source_is_no_source(self):
        self.settings(output="site/source/public", source="site/source")
        self.assertEqual(self.ssss().returncode, 0)
        self.assertIsNone(self.preview.show("public/index.html"))
        self.assertIsNotNone(self.preview.show("index.html"))

    def test_without_a_blog(self):
        shutil.rmtree(self.root / "site/source/blog")
        self.page("index.md", "{% for p in posts('blog') %}{{ p.title }}{% endfor %}Nothing yet")
        shown = {name: self.preview.show(name) for name in ("index.html", "rss.xml", "sitemap.xml")}
        self.assertFalse((self.root / "site/source/blog").exists())
        self.assertIn(b"Nothing yet", shown["index.html"])
        self.assert_same_as_a_build()

    def test_a_page_that_another_file_replaces_has_no_copy(self):
        self.settings(agent_ready=True, data=r".*\.(adoc|md)$")
        self.page("tea.adoc", "# Hidden\n")
        self.page("tea.html", "Shown")
        self.assertIsNone(self.preview.show("tea.md"))
        self.assertNotIn("tea.md", self.build(*self.FLAGS))
        self.assert_same_as_a_build()

    def test_when_the_encoding_is_changed(self):
        self.page("blog/named.md", "Title: T\u00e9\n")
        self.page("blog/headed.md", "# T\u00e9\n")
        time.sleep(NEWLY_SAVED / 10 ** 9)
        self.assert_same_as_a_build("utf-8: ")
        self.settings(encoding="latin-1")
        self.assert_same_as_a_build("latin-1: ")

    def test_after_many_changes(self):
        chosen = random.Random(158)
        blog = self.root / "site/source/blog"
        changes = (
            lambda: self.page("blog/" + chosen.choice("abc") + ".md", "Topics: Tea\n\n# " + str(chosen.random())),
            lambda: self.page("blog/" + chosen.choice("abc") + ".md", "Title: {{ 1 + 1 }}\nTopics: Rust\n    Tea\n\nHi"),
            lambda: self.page("_templates/blog.j2", LAYOUT + str(chosen.random())),
            lambda: (self.root / "site/source/_templates/blog.j2").unlink(missing_ok=True),
            lambda: self.settings(site={"title": str(chosen.random())}),
            lambda: self.settings(clean_urls=chosen.choice([True, False]), encoding=chosen.choice(["utf-8", "latin-1"])),
            lambda: (blog / "a.md").rename(blog / "d.md") if (blog / "a.md").exists() else None,
            lambda: (blog / "b.md").unlink(missing_ok=True),
        )
        for number in range(14):
            chosen.choice(changes)()
            self.assert_same_as_a_build("change " + str(number) + ": ")


class Memory(Previewed):
    def test_old_sites_are_not_kept(self):
        self.settings(images={"lazy": True})
        for number in range(6):
            self.page("a.md", "![x](/a.png) " + str(number) + "\n")
            self.preview.forget()
            self.assertIn(b"decoding", self.preview.show("a.html"))
        gc.collect()
        self.assertLessEqual(sum(isinstance(thing, Site) for thing in gc.get_objects()), 2)


class WithPlugins(Previewed):
    CODE = """
def plugin(add, settings):
    add.markdown("toc", permalink="WORD")

    @add.function
    def tea(): return "WORD"

    @add.hook("html")
    def end(html, page): return html + "WORD"

    @add.files
    def files(pages): return {"data/titles.txt": "WORD" + ",".join(page["title"] for page in pages)}
"""
    WATCHING = """
def plugin(add, settings):
    @add.event("*")
    def log(event):
        with open(settings["file"], "a") as file: file.write(event.step + " " + event.page + "\\n")
"""

    def setUp(self):
        super().setUp()
        sys.argv = ["ssss", "--serve", "--read-only"]
        self.addCleanup(setattr, sys, "argv", ["ssss"])
        (self.root / "plugins").mkdir()
        self.settings(plugins={"hooks": True, "events": True, "production": {"tea": None},
                               "dev": {"log": {"file": str(self.root / "log.txt")}}})
        (self.root / "plugins/log.py").write_text(self.WATCHING.replace("\\\\", "\\"))
        self.write("one")
        self.page("a.md", "# Green\n\n{{ tea() }}\n")
        self.preview = Preview(Application().read_config_again, self.shown)

    def write(self, word):
        (self.root / "plugins/tea.py").write_text(self.CODE.replace("WORD", word))

    def test_the_same_as_a_build_also_when_a_plugin_changes(self):
        for word in ("one", "two", "six"):
            self.write(word)
            self.assert_same_as_a_build(word)
            self.assertIn(word.encode(), self.preview.show("a.html"))
            self.assertTrue(self.preview.show("data/titles.txt").startswith(word.encode()))
        self.assertIsNone(self.preview.show("data/nothing.txt"))
        self.assertIn("html a.md\n", (self.root / "log.txt").read_text())

    def test_a_dev_plugin_may_only_watch(self):
        for line in ("@add.function", "@add.filter", "@add.variables", "@add.files", "@add.hook('html')"):
            (self.root / "plugins/log.py").write_text(
                "def plugin(add, settings):\n    " + line + "\n    def x(*a): return 1\n")
            self.preview.forget()
            with self.assertRaisesRegex(ValueError, r"plugin log \(log.py, line 2\).*Move it to production"):
                self.preview.show("a.html")
        (self.root / "plugins/log.py").write_text("def plugin(add, settings): add.markdown('toc')")
        with self.assertRaisesRegex(ValueError, "Move it to production"):
            self.preview.show("a.html")


class WhileSomeoneWrites(Previewed):
    def test_nothing_is_written_in_the_site(self):
        self.settings(dates={"published": True, "updated": True})
        self.page("blog/tea.md", "# Tea\n")
        before = self.files()
        for name in ("index.html", "blog/tea.html", "rss.xml"):
            self.assertIsNotNone(self.preview.show(name))
        self.assertEqual(self.files(), before)

    def test_new_dates_are_the_same_everywhere_until_the_next_day(self):
        moments = iter([datetime(2026, 3, 1, 23, 58).astimezone(), datetime(2026, 3, 1, 23, 59).astimezone(),
                        datetime(2026, 3, 2, 0, 1).astimezone()])
        self.settings(dates={"published": True})
        self.page("_templates/blog.j2", "{{ date }}")
        self.page("blog/tea.md", "Tea")
        preview = Preview(self.read_config, self.shown, lambda: next(moments))
        self.assertIn(b"2026-03-01 23:58", preview.show("blog/tea.html"))
        self.assertIn(b"01 Mar 2026 23:58", preview.show("rss.xml"))
        self.assertIn(b"2026-03-02 00:01", preview.show("blog/tea.html"))

    def test_only_what_is_asked_for_is_made(self):
        self.preview.show("index.html")
        self.assertEqual([path.name for path in self.shown.rglob("*") if path.is_file()], ["index.html"])

    def test_a_missing_file_costs_no_build(self):
        for name in ("favicon.ico", "nowhere/index.html", "../ssss.yml", "", "_templates/blog.j2", "static"):
            self.assertIsNone(self.preview.show(name), name)
        self.assertEqual([path for path in self.shown.rglob("*") if path.is_file()], [])

    def test_a_mistake_says_where_and_goes_away_when_it_is_corrected(self):
        self.page("tea.md", "# Tea\n\n{{ 1 / 0 }}\n")
        with self.assertRaisesRegex(ValueError, r"tea\.md.*3"):
            self.preview.show("tea.html")
        self.assertIsNotNone(self.preview.show("index.html"))
        self.page("tea.md", "# Tea\n")
        self.preview.forget()
        self.assertIn(b"Tea", self.preview.show("tea.html"))

    def test_so_does_a_mistake_in_the_settings(self):
        written = (self.root / "ssss.yml").read_text(encoding="utf-8")
        (self.root / "ssss.yml").write_text("site: [", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "ssss.yml"):
            self.preview.show("index.html")
        (self.root / "ssss.yml").write_text(written, encoding="utf-8")
        self.assertIsNotNone(self.preview.show("index.html"))

    def test_a_change_is_seen_when_it_is_told(self):
        self.page("tea.md", "# Green\n")
        self.assertIn(b"Green", self.preview.show("tea.html"))
        self.page("tea.md", "# Black\n")
        self.preview.forget()
        self.assertIn(b"Black", self.preview.show("tea.html"))
