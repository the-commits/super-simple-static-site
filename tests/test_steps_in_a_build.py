# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import hashlib
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from collections import Counter
from datetime import date

from PIL import Image
from scaffolded import Scaffolded

from ssss.common.application import application_default_config_data
from ssss.common.steps import CHANGED, WATCHED, Steps
from ssss.configuration.application import Application
from ssss.configuration.arguments import read_arguments
from ssss.configuration.settings import build_config, read_settings, with_defaults
from ssss.generate.site import build
from ssss.generate.special_files import is_special
from ssss.render.heading import heading_text
from ssss.serve.preview import Preview

LAYOUT = ("<title>{{ title }}</title>{% for post in posts('blog') %}[{{ post.title }}|{{ post.date }}|{{ post.page_url }}]"
          "{% endfor %}<nav>{% for crumb in breadcrumbs %}{{ crumb.title }}/{% endfor %}</nav>{{ content }}")
PAGE_STEPS = ("read", "meta", "markdown", "html", "layout", "write")


class Settings(dict):
    @property
    def config(self):
        return self


class Hooked(Scaffolded):
    FLAGS = ()

    def setUp(self):
        super().setUp()
        os.chdir(self.root)
        shutil.rmtree(self.root / "site/source/blog")
        self.page("_templates/default.j2", LAYOUT)
        self.page("blog/tea.md", "Title: Tea\nDate: 2026-01-02\nTopics: Drinks\n\nHello :)\n")
        self.page("blog/milk.md", "Date: 2026-01-01\n\n# Milk\n\nWhite\n")

    def read_config(self, hooks=(), listeners=()):
        settings = with_defaults(application_default_config_data(), read_settings("ssss.yml"))
        config = build_config(settings, read_arguments(self.FLAGS), "ssss.yml")
        return Settings(config | {"steps": Steps(hooks, listeners)})

    def built_with(self, *hooks, listeners=()):
        build(self.read_config(hooks, listeners))
        output = self.root / "site/build"
        return {path.relative_to(output).as_posix(): path.read_bytes().decode("utf-8-sig", "replace")
                for path in output.rglob("*") if path.is_file()}

    def source(self, name):
        return (self.root / "site/source" / name).read_text(encoding="utf-8")


class Pages(Hooked):
    def test_steps_that_change_nothing_give_the_same_site(self):
        self.settings(agent_ready=True, clean_urls=True)
        self.page("tags.md", "Title: List\n\n{% for post in posts('blog') %}{{ post.title }}{% endfor %}\n")
        plain = self.built_with()
        self.assertEqual(self.built_with(*((step, lambda value, page: value) for step in PAGE_STEPS)), plain)

    def test_read_changes_the_page_everywhere(self):
        built = self.built_with(("read", lambda text, page: text.replace("Tea", "Chai").replace("# Milk", "# Cream")))
        for name in ("index.html", "blog/tea.html"):
            self.assertIn("[Chai|2026-01-02|/blog/tea.html][Cream|2026-01-01|/blog/milk.html]", built[name], name)
        self.assertIn("<title>Chai</title>", built["blog/tea.html"])
        self.assertIn("<h1>Cream</h1>", built["blog/milk.html"])
        self.assertIn("<title>Chai</title>", built["rss.xml"])

    def test_meta_changes_lists_topics_breadcrumbs_and_feed_alike(self):
        self.settings(site={"breadcrumbs": True})

        def rename(meta, page):
            return meta | ({"title": "Chai", "topics": "Hot drinks"} if page == "blog/tea.md" else {})

        built = self.built_with(("meta", rename))
        self.assertIn("<title>Chai</title>", built["blog/tea.html"])
        self.assertIn("[Chai|", built["index.html"])
        self.assertIn("Chai/</nav>", built["blog/tea.html"])
        self.assertIn("blog/topics/hot-drinks.html", built)
        self.assertNotIn("blog/topics/drinks.html", built)
        self.assertIn("<title>Chai</title>", built["rss.xml"])
        self.assertIn("[Chai]", built["llms.txt"])

    def test_meta_of_the_page_of_a_topic(self):
        built = self.built_with(("meta", lambda meta, page: meta | {"title": page}))
        self.assertIn("<title>blog/topics/drinks.md</title>", built["blog/topics/drinks.html"])

    def test_markdown_changes_the_text_after_its_tags_and_not_the_front_matter(self):
        self.settings(agent_ready=True)
        self.page("tags.md", "Title: {{ 1 }}\n\n{{ 40 + 2 }}\n")
        self.page("none.md", "Hello\n")
        given = {}

        def note(text, page):
            given[page] = text
            return "Note: " + text

        built = self.built_with(("markdown", note))
        self.assertEqual([given[name].strip() for name in ("tags.md", "none.md", "blog/tea.md")], ["42", "Hello", "Hello :)"])
        self.assertIn("<p>Note: 42</p>", built["tags.html"])
        self.assertIn("<p>Note: Hello</p>", built["none.html"])
        self.assertIn("\nNote: Hello :)\n", built["blog/tea.md"])

    def test_html_changes_the_heading_in_lists_too(self):
        built = self.built_with(("html", lambda html, page: html.replace("Milk", "Cream")))
        self.assertIn("[Cream|", built["index.html"])
        self.assertIn("<h1>Cream</h1>", built["blog/milk.html"])

    def test_layout_changes_only_what_the_layout_gets(self):
        built = self.built_with(("layout", lambda page, name: page | {"title": page.get("title", "") + "!"}))
        self.assertIn("<title>Tea!</title>[Tea|", built["blog/tea.html"])

    def test_write_changes_every_text_file_and_gets_its_name_in_the_built_site(self):
        self.page("own.css", "p {}")
        self.page("photo.png", "\0not really")
        given = []

        def sign(text, name):
            given.append(name)
            return text + "<!-- " + name + " -->"

        built = self.built_with(("write", sign))
        for name in ("index.html", "blog/tea.html", "blog/topics/drinks.html", "own.css"):
            self.assertTrue(built[name].endswith("<!-- " + name + " -->"), name)
        self.assertEqual(built["photo.png"], "\0not really")
        self.assertEqual(len(given), len(set(given)))

    def test_write_changes_the_special_files_too(self):
        self.settings(agent_ready=True)
        built = self.built_with(("write", lambda text, name: text.replace("Example", "") + "\n"))
        plain = self.built_with()
        special = [name for name in plain if is_special(name)]
        self.assertEqual(len(special), 8)
        for name in special:
            self.assertEqual(built[name].count("\n"), plain[name].count("\n") + 1, name)
        skill = built[".well-known/agent-skills/read-site/SKILL.md"].encode("utf-8")
        self.assertIn(hashlib.sha256(skill).hexdigest(), built[".well-known/agent-skills/index.json"])
        self.assertEqual(built["rss.xml"], built["feed.xml"])

    def test_each_step_is_run_once_for_a_page(self):
        told = []
        self.built_with(*((step, lambda value, page: value) for step in PAGE_STEPS), listeners=[("*", told.append)])
        for page in ("blog/tea.md", "blog/milk.md"):
            self.assertEqual(sorted(event.step for event in told if event.page == page),
                             sorted((*PAGE_STEPS[:-1], "breadcrumbs")), page)


class RunOnce(Hooked):
    def test_a_page_is_converted_once_also_when_others_ask_for_its_heading(self):
        self.settings(site={"breadcrumbs": True})
        self.page("about.md", "# About\n\nHi\n")
        self.page("docs/index.md", "# Docs\n\nHi\n")
        self.page("docs/zebra.md", "# Zebra\n\nHi\n")
        self.page("docs/a/index.md", "# A\n\nHi\n")
        self.page("docs/a/b.md", "# B\n\nHi\n")
        times = Counter()

        def count(html, page):
            times[page] += 1
            return html.replace("</h1>", " " + str(times[page]) + "</h1>")

        built = self.built_with(("html", count))
        self.assertEqual(set(times.values()), {1}, times)
        self.assertIn("Docs 1/A 1/B 1/</nav>", built["docs/a/b.html"])

    def test_a_page_is_converted_once_also_when_its_heading_is_asked_for_afterwards(self):
        self.page("docs/tea.md", "# Tea\n\nHi\n")
        self.page("zebra.md", "Title: Z\n\n{% for post in posts('docs') %}[{{ post.title }}]{% endfor %}\n")
        pages = []
        built = self.built_with(("html", lambda html, page: pages.append(page) or html))
        self.assertEqual(pages.count("docs/tea.md"), 1, pages)
        self.assertIn("[Tea]", built["zebra.html"])


class LongText(unittest.TestCase):
    def test_a_heading_is_found_at_once_among_thousands_that_never_end(self):
        for text, heading in (("<h1>" * 20000, ""), ("<h1>Tea</h1>" + "<h1>" * 20000, "Tea"),
                              ("<h1>" * 20000 + "Tea</H1>", "Tea")):
            started = time.process_time()
            self.assertEqual(heading_text(text), heading)
            self.assertLess(time.process_time() - started, 1)


class LostText(Hooked):
    def test_text_from_a_hook_is_never_taken_for_front_matter(self):
        self.settings(agent_ready=True)
        for page in ("Title: x\nHello\n", "---\nHello\n", "Hello\n", "---\nTitle: x\n---\nHello\n", "Title: x\n\nHello\n"):
            for before, shown in (("Note: ", "<p>Note: Hello</p>"),
                                  ("    code\n\n", "<pre><code>code\n</code></pre>\n<p>Hello</p>"),
                                  ("---\nA: b\n---\n", "A: b")):
                with self.subTest(page=page, before=before):
                    self.page("one.md", page)
                    built = self.built_with(("markdown", lambda text, name: before + text if name == "one.md" else text))
                    self.assertIn(shown, built["one.html"])
                    self.assertIn(before + "Hello\n", built["one.md"])

    def test_a_hook_that_changes_nothing_changes_nothing(self):
        self.settings(agent_ready=True)
        for separator in ("\u2028", "\x0c", "\x85", "\x0b"):
            self.page("one.md", "Title: a" + separator + "b\n\nHello {{ 1 + 1 }}\n")
            without = self.built_with()
            self.assertEqual(self.built_with(("markdown", lambda text, page: text))["one.html"], without["one.html"])
            self.assertEqual(without["one.html"].count("<p>"), 1, repr(separator))

    def test_a_layout_needs_what_ssss_gives_it(self):
        for name, kind in (("content", "str"), ("page_url", "str"), ("breadcrumbs", "list")):
            for hook in (lambda page, _: {key: page[key] for key in page if key != name}, lambda page, _: page | {name: None}):
                with self.assertRaisesRegex(ValueError, "a hook for layout must keep " + name + ", as " + kind):
                    self.built_with(("layout", hook))


class Watched(Hooked):
    def told_about(self):
        told = []
        self.built_with(listeners=[("*", told.append)])
        return [(event.step, event.page) for event in told]

    def test_what_is_made_of_the_whole_site(self):
        self.settings(agent_ready=True, dates={"published": True}, site={"breadcrumbs": True})
        self.page("photo.png", "\0not really")
        told = self.told_about()
        for step, page in (("build", ""), ("posts", "blog"), ("topics", ""), ("breadcrumbs", "blog/tea.md"),
                           ("copy", "photo.png"), ("sitemap", ""), ("feed", ""), ("llms", ""), ("robots", ""),
                           ("agent_files", ""), ("dates", "")):
            self.assertEqual(told.count((step, page)), 1, step)
        self.assertEqual(told[-1], ("build", ""))

    def test_images_that_are_made_smaller(self):
        self.settings(images={"sizes": [16]})
        self.page("a.md", "![x](/a.png) ![x](/a.png) ![x](/small.png)\n")
        for name, width in (("a.png", 64), ("small.png", 8)):
            Image.new("RGB", (width, 8)).save(self.root / "site/source" / name)
        self.assertEqual([page for step, page in self.told_about() if step == "resize"], ["a.png"])

    def test_what_is_left_out_is_not_told(self):
        self.FLAGS = ("--no-feed", "--read-only")
        steps = {step for step, _ in self.told_about()}
        self.assertEqual(steps & {"feed", "agent_files", "dates", "copy"}, set())
        self.assertIn("sitemap", steps)


class Told(Hooked):
    def setUp(self):
        super().setUp()
        self.told = []
        self.steps = Steps(listeners=[("*", self.told.append)])

    def messages(self, step):
        return [(event.page, event.message) for event in self.told if event.step == step]

    def preview(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        return Preview(lambda: self.read_config() | {"steps": self.steps}, temporary.name)

    def test_a_warning_of_a_build(self):
        self.page("tea.md", "One")
        self.page("tea.html", "Two")
        build(Settings(self.read_config() | {"steps": self.steps}))
        self.assertEqual(self.messages("warning"), [("", "tea.html and tea.md both become tea.html: tea.md is used")])
        build(self.read_config())
        self.assertEqual(len(self.messages("warning")), 1)

    def test_what_happens_in_the_preview(self):
        preview = self.preview()
        preview.show("blog/tea.html")
        preview.forget(["blog/tea.md", "ssss.yml"], "reload")
        self.assertEqual(self.messages("change"), [])
        preview.show("index.html")
        self.assertEqual(self.messages("show"), [("blog/tea.html", ""), ("index.html", "")])
        self.assertEqual(self.messages("change"), [("blog/tea.md", ""), ("ssss.yml", "")])
        self.assertEqual(self.messages("reload"), [("", "reload")])
        preview.show("index.html")
        self.assertEqual(len(self.messages("change")), 2)

    def test_a_warning_in_the_preview(self):
        self.settings(dates={"published": True})
        self.page("blog/tea.md", "Title: Tea\nTopics: Tea\n\nHi\n")
        self.page("blog/topics/Tea.md", "Mine\n")
        self.preview().show("index.html")
        self.assertIn("blog/topics/Tea.md is not the page of a topic", str(self.messages("warning")))

    def test_a_warning_in_the_preview_is_told_once_until_something_changes(self):
        self.page("blog/topics/Drinks.md", "Mine\n")
        preview = self.preview()
        for _ in range(2):
            self.told.clear()
            for name in ("index.html", "rss.xml", "blog/tea.html"):
                preview.show(name)
            self.assertEqual(len(self.messages("warning")), 1, self.messages("warning"))
            preview.forget()

    def test_a_warning_about_the_settings_is_told_once_until_something_changes(self):
        self.settings(foo=1)
        self.addCleanup(setattr, sys, "argv", sys.argv)
        sys.argv = ["ssss"]
        application, temporary = Application(self.steps), tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        preview = Preview(application.read_config_again, temporary.name)
        for _ in range(2):
            preview.show("index.html")
            preview.show("rss.xml")
            self.assertEqual(len(self.messages("warning")), 1, self.messages("warning"))
            self.told.clear()
            preview.forget()

    def test_a_warning_is_told_again_in_the_next_build(self):
        self.page("tea.md", "One")
        self.page("tea.html", "Two")
        for times in (1, 2):
            build(Settings(self.read_config() | {"steps": self.steps}))
            self.assertEqual(len(self.messages("warning")), times)

    def test_a_warning_reaches_the_terminal_of_a_program_that_has_not_chosen_where_to_log(self):
        self.page("tea.md", "One")
        self.page("tea.html", "Two")
        code = ("import sys; from ssss.configuration.application import Application; from ssss.generate.site import build; "
                "sys.argv = ['ssss']; build(Application())")
        result = subprocess.run([sys.executable, "-c", code], cwd=self.root, capture_output=True, text=True, check=True)
        self.assertIn("both become tea.html", result.stderr)

    def test_every_step_is_run(self):
        self.settings(agent_ready=True, dates={"published": True}, site={"breadcrumbs": True})
        self.page("blog/new.md", "New\n")
        self.page("tea.md", "One")
        self.page("tea.html", "Two")
        Image.new("RGB", (64, 8)).save(self.root / "site/source/photo.png")
        self.page("photo.md", "![x](/photo.png)\n")
        (self.root / "plugins").mkdir()
        (self.root / "plugins/more.py").write_text("def plugin(add, settings): add.files(lambda pages: {'a.txt': 'A'})\n")
        self.settings(plugins={"production": {"more": None}}, images={"sizes": [16]})
        self.addCleanup(setattr, sys, "argv", sys.argv)
        sys.argv = ["ssss"]
        build(Application(self.steps))
        preview = self.preview()
        preview.forget(["tea.md"], "reload")
        preview.show("tea.html")
        self.assertEqual({event.step for event in self.told}, {*CHANGED, *WATCHED})


class TheSettings(Hooked):
    def application(self, *hooks, flags=()):
        self.addCleanup(setattr, sys, "argv", sys.argv)
        sys.argv = ["ssss", *flags]
        return Application(Steps(hooks))

    def test_a_hook_changes_them_before_they_are_checked(self):
        config = self.application(("settings", lambda said, _: said | {"clean_urls": True, "site": {"title": "Chai"}}))
        self.assertEqual((config["env_globals"]["title"], config["route"].page_url("a.html")), ("Chai", "/a"))
        self.assertEqual(config.read_config_again()["env_globals"]["title"], "Chai")
        with self.assertRaisesRegex(ValueError, "encoding"):
            self.application(("settings", lambda said, _: said | {"encoding": "tea"}))

    def test_the_same_steps_are_used_in_the_build(self):
        build(self.application(("html", lambda html, page: html + "!")))
        self.assertIn("Hello :)</p>!", (self.root / "site/build/blog/tea.html").read_text(encoding="utf-8"))


class DatesFromHooks(Hooked):
    def built_with_date(self, key, value):
        return self.built_with(("meta", lambda meta, page: meta | ({key: value} if page == "blog/tea.md" else {})))

    def test_a_date_is_shown_but_not_written(self):
        self.settings(dates={"published": True, "updated": True})
        self.page("blog/tea.md", "Title: Tea\n\nHello\n")
        built = self.built_with_date("date", "2025-05-05")
        self.assertIn("[Tea|2025-05-05|", built["index.html"])
        self.assertEqual(self.source("blog/tea.md"), "Title: Tea\n\nHello\n")

    def test_a_date_that_is_taken_away_is_not_filled_in(self):
        self.settings(dates={"published": True})
        before = self.source("blog/tea.md")
        self.assertIn("[Tea||", self.built_with_date("date", "")["index.html"])
        self.assertEqual(self.source("blog/tea.md"), before)

    def test_dates_that_the_hook_leaves_are_filled_in_as_always(self):
        self.settings(dates={"published": True})
        self.page("blog/tea.md", "Title: Tea\n\nHello\n")
        self.built_with_date("title", "Chai")
        self.assertRegex(self.source("blog/tea.md"), re.compile(r"^Date: 20\d\d-.*\nTitle: Tea\n\nHello\n$"))


class DatesInTheSource(Hooked):
    COMMITTED = "Title: Tea\nDate: {}\n\nHello\n"

    def git(self, *arguments):
        someone = ["-c", "user.name=Someone", "-c", "user.email=someone@example.com", "-c", "commit.gpgsign=false"]
        subprocess.run(["git", *someone, *arguments], cwd=self.root, check=True, capture_output=True)

    def written(self, published, *hooks):
        shutil.rmtree(self.root / ".git", ignore_errors=True)
        self.settings(dates={"published": True, "updated": True})
        self.page("blog/tea.md", self.COMMITTED.format(published))
        self.git("init", "-q")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "Tea")
        self.page("blog/tea.md", self.COMMITTED.format(published).replace("Hello", "Hi"))
        built = self.built_with(*hooks)
        return re.sub(r"(Updated: 20)[\d: +-]+", r"\1..", self.source("blog/tea.md")), built

    def test_a_hook_never_decides_what_is_written(self):
        today = date.today().isoformat()
        for published in ("2026-01-02", today):
            for shown in ("2020-01-01", today, "", "yes"):
                with self.subTest(published=published, shown=shown):
                    expected, _ = self.written(published)
                    for hook in (("meta", lambda meta, page: meta | {"date": shown}),
                                 ("read", lambda text, page: re.sub("Date: .*", "Date: " + shown, text))):
                        self.assertEqual(self.written(published, hook)[0], expected, hook[0])

    def test_a_date_from_a_hook_is_shown_also_when_it_is_taken_away(self):
        for hook in (("meta", lambda meta, page: {key: meta[key] for key in meta if key != "date"}),
                     ("read", lambda text, page: re.sub("Date: .*\n", "", text)),
                     ("read", lambda text, page: re.sub("Date: .*", "Date: yes", text))):
            _, built = self.written("2026-01-02", hook)
            self.assertIn("[Tea||", built["index.html"], hook[0])

    def test_an_update_after_a_date_that_only_a_hook_knows(self):
        self.COMMITTED = "Title: Tea\n\nHello{}\n"
        written, built = self.written("", ("meta", lambda meta, page: meta | {"date": "2020-01-01"}))
        self.assertNotIn("Date:", written)
        self.assertIn("Updated: 20..", written)
        self.assertIn("[Tea|2020-01-01|", built["index.html"])


class HotReload(Hooked):
    FLAGS = ("--read-only",)

    def test_hooks_give_the_same_as_in_a_build_after_each_change(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        hooks = [("read", lambda text, page: text.replace("White", "# White")),
                 ("html", lambda html, page: html.replace("White", "Whiter")),
                 ("write", lambda text, name: text + name)]
        preview = Preview(lambda: self.read_config(hooks), temporary.name)
        for text in ("White\n", "White again\n", "# Blue\n"):
            self.page("blog/milk.md", text)
            built = self.built_with(*hooks)
            preview.forget()
            for name in random.sample(["index.html", "blog/milk.html", "rss.xml", "llms.txt"], 4):
                self.assertEqual(preview.show(name).decode("utf-8-sig"), built[name], text + name)
