# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from scaffolded import Scaffolded, run_ssss

GALLERY = """
def plugin(add, settings):
    @add.function
    def gallery(folder):
        return folder + "!" * settings["columns"]
"""


class WithPlugins(Scaffolded):
    def plugin(self, name, code, category="production", settings=None, **switches):
        self.write("plugins/" + name + ".py", code)
        self.chosen = {**getattr(self, "chosen", {}), **switches}
        self.chosen[category] = (self.chosen.get(category) or {}) | {name: settings}
        self.settings(plugins=self.chosen)

    def adds(self, *lines, name="mine", **options):
        self.plugin(name, "def plugin(add, settings):\n" + "".join("    " + line + "\n" for line in lines), **options)

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def shown(self, text, *flags, name="tea.md"):
        self.page(name, text)
        return self.text(self.build(*flags), Path(name).with_suffix(".html").as_posix())

    def refused(self, *flags):
        kept = self.root / "site/build/kept.txt"
        kept.parent.mkdir(parents=True, exist_ok=True)
        kept.write_text("the last build")
        result = self.ssss(*flags)
        self.assertEqual((result.returncode, kept.exists(), result.stderr), (1, True, ""), result.stdout + result.stderr)
        return result.stdout


class Offered(WithPlugins):
    def test_a_function_gets_its_settings_and_works_everywhere(self):
        self.plugin("gallery", GALLERY, settings={"columns": 3})
        self.page("_templates/default.j2",
                  "{% import '_templates/macro.html' as m %}{{ m.show() }}|{{ content }}{{ gallery('b') }}")
        self.page("_templates/macro.html", "{% macro show() %}{{ gallery('a') }}{% endmacro %}")
        self.page("_templates/rss.xml.j2", "<rss>{{ gallery('<c>') }}</rss>")
        self.page("_templates/topics.md", "Title: T\n\n{{ gallery('t') }}\n")
        self.page("blog/tea.md", "Title: Tea\nDate: 2026-01-02\nTopics: Drinks\n\nHi\n")
        self.page("words.json", "{\"word\": \"{{ gallery('d') }}\"}")
        self.page("tea.md", "Title: Tea\n\n{{ gallery('e') }}\n")
        built = self.build()
        self.assertEqual(self.text(built, "tea.html"), "a!!!|<p>e!!!</p>b!!!")
        self.assertEqual(json.loads(built["words.json"]), {"word": "d!!!"})
        self.assertEqual(self.text(built, "rss.xml"), "<rss>&lt;c&gt;!!!</rss>")
        self.assertIn("t!!!", self.text(built, "blog/topics/index.html"))

    def test_a_filter(self):
        self.adds("@add.filter", "def loud(text, sign='!'): return text.upper() + sign")
        self.page("_templates/rss.xml.j2", "<rss>{{ 'x' | loud }}</rss>")
        self.page("_templates/default.j2", "{{ content }}{{ 'a' | loud('?') }}")
        self.assertEqual(self.shown("Hi {{ 'tea' | loud }}\n"), "<p>Hi TEA!</p>A?")
        self.assertEqual((self.root / "site/build/rss.xml").read_text(), "<rss>X!</rss>")

    def test_variables(self):
        self.settings(site={"kept": "mine"})
        self.adds("@add.variables", "def variables(site): return {'year': 2026, 'kept': 'no', 'twice': site['kept'] * 2,"
                  " 'author': 'Ann'}")
        text = "{{ year }} {{ site.year }} {{ kept }} {{ twice }}\n"
        self.assertIn("<p>2026 2026 mine minemine</p>", self.shown(text))

    def test_a_variable_wins_over_ssss_but_not_over_the_settings(self):
        self.write("ssss.yml", "site:\n  title: Mine\n")
        self.adds("@add.variables", "def variables(site): return {'title': 'No', 'language': 'sv', 'blog_url': '/notes'}")
        built = self.build()
        self.assertIn('lang="sv"', self.text(built, "index.html"))
        self.assertIn("<title>Mine", self.text(built, "index.html"))
        self.assertIn("notes/index.html", built)

    def test_markdown_extensions(self):
        self.adds("add.markdown('toc', permalink='link')", "add.markdown('admonition')")
        page = self.shown("Title: Other\n\n# Green *tea*\n\n!!! note\n    Hot\n\n## Milk\n")
        self.assertIn('class="admonition note"', page)
        self.assertRegex(page, r'<h1 id="green-tea">Green <em>tea</em><a [^>]*>link</a></h1>')
        self.assertEqual(page.count("<h1"), 1)

    def test_a_heading_with_an_id_is_the_title_of_a_page_without_one(self):
        self.adds("add.markdown('toc')")
        self.settings(site={"breadcrumbs": True}, agent_ready=True)
        self.page("blog/tea.md", "Date: 2026-01-02\n\n# Green tea\n\nHi\n")
        built = self.build()
        for name in ("blog/index.html", "blog/tea.html", "blog/tea.md", "rss.xml", "llms.txt"):
            self.assertIn("Green tea", self.text(built, name), name)

    def test_an_extension_can_be_an_object(self):
        self.plugin("mine", "from markdown.extensions.nl2br import Nl2BrExtension\n\n"
                            "def plugin(add, settings):\n    add.markdown(Nl2BrExtension())\n")
        self.assertRegex(self.shown("One\nTwo\n"), r"One<br ?/?>\nTwo")

    def test_files(self):
        self.adds("@add.files", "def files(pages):",
                  "    import json",
                  "    titles = [page['title'] for page in pages if page['url'] == '/tea.html']",
                  "    return {'data/pages.json': json.dumps(titles), 'dot.png': b'\\0\\xff'}")
        self.page("tea.md", "Title: Te\u00e5\n\nHi\n")
        built = self.build()
        self.assertEqual(json.loads(built["data/pages.json"]), ["Te\u00e5"])
        self.assertEqual(built["dot.png"], b"\0\xff")
        self.assertNotIn("data/pages", self.text(built, "sitemap.xml"))

    def test_a_file_that_the_site_has_is_kept(self):
        self.adds("@add.files", "def files(pages): return {'tea.html': 'no', 'rss.xml': 'no', 'new.txt': 'yes'}")
        self.page("tea.md", "Title: Tea\n\nMine\n")
        result = self.ssss()
        self.assertIn("plugin mine: tea.html is there already, and is kept", result.stdout + result.stderr)
        self.assertIn("Mine", (self.root / "site/build/tea.html").read_text())
        self.assertEqual((self.root / "site/build/new.txt").read_text(), "yes")

    def test_files_stay_in_the_output(self):
        for name in ("../out.txt", "/out.txt", "a/../../out.txt", "", ".", "a/", "a\\\\b", "C:/x", 5):
            with self.subTest(name=name):
                self.adds("@add.files", "def files(pages): return {" + ("5" if name == 5 else "'" + name + "'") + ": 'x'}")
                result = self.ssss()
                self.assertEqual(result.returncode, 1)
                self.assertIn("plugin mine", result.stdout)
                self.assertFalse((self.root / "site/out.txt").exists() or (self.root / "out.txt").exists())
        for given in ("{'a.txt': 5}", "['a.txt']", "None"):
            self.adds("@add.files", "def files(pages): return " + given)
            self.assertIn("plugin mine", self.ssss().stdout, given)

    def test_posts_and_the_source_can_be_used_from_python(self):
        (self.root / "site/source/blog/first-post.md").unlink()
        self.page("blog/tea.md", "Title: Green tea\nDate: 2026-01-02\nTopics: Drinks\n\nHi\n")
        self.adds("@add.function", "def titles(folder): return ', '.join(post['title'] for post in add.posts(folder))",
                  "@add.function", "def topics(): return ', '.join(topic['title'] for topic in add.all_topics())",
                  "@add.files", "def files(pages): return {'copy.txt': (add.source / 'blog/tea.md').read_text()[:16]}")
        self.assertIn("<p>Green tea and Drinks</p>", self.shown("{{ titles('blog') }} and {{ topics() }}\n"))
        self.assertEqual((self.root / "site/build/copy.txt").read_text(), "Title: Green tea")

    def test_posts_can_not_be_used_too_early(self):
        self.adds("add.posts('blog')")
        self.assertIn("add.posts can only be used when the pages are made", self.refused())


class Hooks(WithPlugins):
    HOOK = ("@add.hook('markdown')", "def smile(text, page): return text.replace(':)', 'SMILE') if page == 'tea.md' else text")
    EVENT = ("@add.event('*')", "def log(event): print('EVENT', event.step, event.page)")

    def test_a_hook_changes_the_page(self):
        self.adds(*self.HOOK, hooks=True)
        self.page("milk.md", "Milk :)\n")
        self.assertIn("Tea SMILE", self.shown("Tea :)\n"))
        self.assertIn("Milk :)", (self.root / "site/build/milk.html").read_text())

    def test_an_event_tells_about_the_steps(self):
        self.adds(*self.EVENT, "@add.files", "def files(pages): return {}", events=True)
        self.page("tea.md", "Tea\n")
        output = self.ssss().stdout
        self.assertIn("EVENT html tea.md", output)
        self.assertIn("EVENT files ", output)

    def test_both_are_off_until_they_are_turned_on(self):
        for lines, switch in ((self.HOOK, "hooks"), (self.EVENT, "events")):
            for chosen in ({}, {switch: False}):
                self.chosen = {}
                self.adds(*lines, **chosen)
                self.assertIn("write " + switch + ": yes under plugins in ssss.yml", self.refused())

    def test_the_settings_can_be_changed_before_they_are_checked(self):
        self.adds("@add.hook('settings')", "def change(said, page): return said | {'clean_urls': settings['clean']}",
                  settings={"clean": True}, hooks=True)
        self.assertIn('href="https://example.com/tea"', self.shown("Tea\n"))
        self.adds("@add.hook('settings')", "def change(said, page): return said | {'encoding': 'tea'}", hooks=True)
        self.assertIn("encoding is unknown", self.refused())

    def test_plugins_are_used_in_their_order(self):
        for name in ("second", "first"):
            self.adds("@add.hook('html')", "def end(html, page): return html + '" + name + "'", name=name, hooks=True)
        path = self.root / "ssss.yml"
        path.write_text("plugins:\n  hooks: yes\n  production:\n    second:\n    first:\n")
        self.assertIn("</p>secondfirst", self.shown("Tea\n"))

    def test_a_wrong_step_is_refused(self):
        for line, hint in (("@add.hook('marked')", "markdown"), ("@add.hook('sitemap')", "can't be changed"),
                           ("@add.event('marked')", "isn't a step"), ("@add.hook", "@add.hook(")):
            self.adds(line, "def change(*values): return values[0]", hooks=True, events=True)
            told = self.refused()
            self.assertIn("plugin mine (mine.py, line ", told, line)
            self.assertIn(hint, told, line)


class Nearest(WithPlugins):
    def test_the_nearest_wins(self):
        self.plugin("gallery", GALLERY, settings={"columns": 1})
        self.assertIn("<p>mine</p>", self.shown("Gallery: mine\n\n{{ gallery }}\n"))
        self.settings(site={"gallery": "of the site"})
        self.page("tea.md", "{{ gallery }}\n")
        result = self.ssss()
        self.assertIn("plugin gallery: gallery isn't used, since the settings have that name", result.stdout + result.stderr)
        self.assertIn("<p>of the site</p>", (self.root / "site/build/tea.html").read_text())

    def test_a_function_of_ssss_can_be_replaced_with_a_warning(self):
        self.page("_templates/default.j2", "{{ content }}{{ posts('x') }}")
        self.adds("@add.function", "def posts(folder): return 'mine ' + folder", "@add.filter", "def upper(text): return 'U'")
        self.page("tea.md", "{{ posts('y') }}{{ 'a' | upper }}\n")
        result = self.ssss()
        self.assertEqual((self.root / "site/build/tea.html").read_text(), "<p>mine yU</p>mine x")
        for name in ("posts", "upper"):
            self.assertIn("plugin mine: " + name + " replaces the one in ssss", result.stdout + result.stderr)

    def test_the_last_of_two_plugins_wins_with_a_warning(self):
        for name in ("a", "b"):
            self.adds("@add.function", "def tea(): return '" + name + "'", name=name)
        self.page("tea.md", "{{ tea() }}\n")
        result = self.ssss()
        self.assertIn("plugin b: tea replaces the one in plugin a", result.stdout + result.stderr)
        self.assertIn("<p>b</p>", (self.root / "site/build/tea.html").read_text())

    def test_what_belongs_to_ssss_can_not_be_taken(self):
        for name in ("content", "page_url", "breadcrumbs", "markdown_url", "site"):
            self.adds("@add.function", "def " + name + "(): return 1")
            self.assertIn(name + " always comes from ssss", self.refused())
        self.adds("@add.variables", "def variables(site): return {'site': 1}")
        self.assertIn("site always comes from ssss", self.refused())

    def test_a_page_that_says_how_many_posts_it_has_can_still_list_them(self):
        (self.root / "site/source/blog/first-post.md").unlink()
        self.page("blog/tea.md", "Title: Tea\nDate: 2026-01-02\n\nHi\n")
        text = "Posts: 5\n\n{% for post in posts('blog') %}{{ post.title }}{% endfor %}\n"
        self.assertIn("<p>Tea", self.shown(text))


class Categories(WithPlugins):
    def test_nothing_is_loaded_until_it_is_chosen(self):
        self.write("plugins/bad.py", "raise SystemExit(5)")
        self.build()
        for chosen in (None, {}, {"production": None, "dev": None, "hooks": None, "events": None}):
            self.settings(plugins=chosen)
            self.build()

    def test_a_dev_plugin_is_not_loaded_in_a_build(self):
        self.plugin("bad", "raise SystemExit(5)", category="dev")
        self.build()

    def test_mistakes_in_the_settings_are_refused(self):
        for chosen, told in (("gallery", "plugins must hold names and values"),
                             ({"production": ["gallery"]}, "production must hold names and values"),
                             ({"production": {"gallery": 3}}, "gallery must hold names and values"),
                             ({"hooks": "yes"}, "hooks must be yes or no, without quotes"),
                             ({"prodution": {}}, "prodution isn't known. Did you mean production?"),
                             ({"gallery": {}}, "gallery isn't known. Write it under production or dev"),
                             ({"production": {"tea": None}, "dev": {"tea": None}}, "tea is in both production and dev"),
                             ({"production": {"my-gallery": None}}, "Write my_gallery"),
                             ({"production": {"../x": None}}, "../x can't be the name of a plugin"),
                             ({"production": {5: None}}, "5 can't be the name of a plugin")):
            with self.subTest(told=told):
                self.settings(plugins=chosen)
                self.assertIn(told, self.refused())


class Finding(WithPlugins):
    def test_a_plugin_that_is_missing(self):
        self.settings(plugins={"production": {"gallery": None}})
        told = self.refused()
        self.assertIn("plugin gallery is missing", told)
        self.assertIn("plugins/gallery.py", told)
        self.assertIn("uvx --with ssss-gallery ssss", told)

    def test_mistakes_are_told_with_file_and_line(self):
        for code, told in (("def plugin(add, settings):\n    x = = 1\n", "plugin mine (mine.py, line 2): SyntaxError"),
                           ("\nimport not_there_at_all\n", "(mine.py, line 2): it needs the module not_there_at_all"),
                           ("x = 1\n", "plugin mine has no function called plugin"),
                           ("plugin = 1\n", "plugin mine has no function called plugin"),
                           ("def plugin():\n    pass\n", "plugin mine: TypeError"),
                           ("def plugin(add, settings):\n    settings['tea']\n", "(mine.py, line 2): KeyError: 'tea'"),
                           ("def plugin(add, settings):\n    add.markdown('nothing')\n", "plugin mine (mine.py, line 2)"),
                           ("def plugin(add, settings):\n    add.markdown('toc', tea=1)\n", "plugin mine (mine.py, line 2)"),
                           ("def plugin(add, settings):\n    add.function(5)\n", "plugin mine (mine.py, line 2)"),
                           ("def plugin(add, settings):\n    add.function(lambda: 1)\n", "a function needs a name"),
                           ("def plugin(add, settings):\n    add.functions\n", "plugin mine (mine.py, line 2)"),
                           ("def plugin(add, settings):\n    @add.variables\n    def v(site): return 5\n", "plugin mine")):
            with self.subTest(code=code):
                self.plugin("mine", code)
                self.assertIn(told, self.refused())

    def test_a_mistake_during_the_build_names_the_page_too(self):
        self.adds("@add.function", "def tea(): return {}['x']")
        self.page("tea.md", "Hi\n{{ tea() }}\n")
        self.assertIn("tea.md, line 2: plugin mine (mine.py, line 3): KeyError: 'x'", self.ssss().stdout)
        self.page("tea.md", "Hi\n")
        self.adds("@add.hook('html')", "def tea(html, page): return html.nothing", hooks=True)
        self.assertRegex(self.ssss().stdout, r"\S+\.md: plugin mine \(mine\.py, line 3\), in html: AttributeError")
        self.adds("@add.hook('html')", "def tea(html, page): pass", hooks=True)
        self.assertRegex(self.ssss().stdout, r"\S+\.md: plugin mine, in html: it gave NoneType instead of str")

    def test_a_plugin_can_be_a_directory_and_share_code(self):
        self.write("plugins/shared.py", "WORD = 'shared'\n")
        self.write("plugins/tea/words.py", "from ..shared import WORD\n")
        self.write("plugins/tea/__init__.py", "from .words import WORD\n\ndef plugin(add, settings):\n"
                                              "    @add.function\n    def word(): return WORD\n")
        self.settings(plugins={"production": {"tea": None}})
        self.assertIn("<p>shared</p>", self.shown("{{ word() }}\n"))
        self.assertEqual(list((self.root / "plugins").rglob("__pycache__")), [])

    def test_a_plugin_never_hides_a_module_of_python(self):
        self.adds("import calendar", "@add.function", "def month(): return calendar.month_name[1]", name="calendar")
        self.assertIn("<p>January</p>", self.shown("{{ month() }}\n"))

    def test_an_installed_package(self):
        with tempfile.TemporaryDirectory() as installed:
            Path(installed, "ssss_gallery.py").write_text(GALLERY)
            self.settings(plugins={"production": {"gallery": {"columns": 2}}})
            self.page("tea.md", "{{ gallery('a') }}\n")
            paths = [str(Path(__file__).parent.parent), installed]
            result = subprocess.run([sys.executable, "-m", "ssss"], cwd=self.root, capture_output=True, text=True,
                                    env=os.environ | {"PYTHONPATH": os.pathsep.join(paths)})
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn("<p>a!!</p>", (self.root / "site/build/tea.html").read_text())

    def test_plugins_are_beside_the_settings_and_are_no_source(self):
        self.plugin("gallery", GALLERY, settings={"columns": 1})
        elsewhere = self.root.parent / (self.root.name + "-elsewhere")
        elsewhere.mkdir()
        self.addCleanup(elsewhere.rmdir)
        self.settings(source=str(self.root), output=str(self.root / "public"))
        self.write("tea.md", "Title: Tea\n\n{{ gallery('a') }}\n")
        result = run_ssss(elsewhere, "--config", str(self.root / "ssss.yml"))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("<p>a!</p>", (self.root / "public/tea.html").read_text())
        self.assertFalse((self.root / "public/plugins").exists())

    def test_a_directory_called_plugins_is_published_when_no_plugin_is_used(self):
        self.write("site/source/plugins/list.md", "Hi\n")
        self.write("site/source/ssss.yml", "source: .\noutput: public\n")
        self.assertEqual(run_ssss(self.root / "site/source").returncode, 0)
        self.assertTrue((self.root / "site/source/public/plugins/list.html").exists())

    def test_the_output_is_never_the_directory_of_the_plugins(self):
        self.plugin("gallery", GALLERY)
        self.settings(output="plugins")
        self.assertIn("plugins is emptied before every build, but holds the plugins", self.ssss().stdout)
        self.assertTrue((self.root / "plugins/gallery.py").exists())


class TheGuide(WithPlugins):
    GUIDE = (Path(__file__).parent.parent / "docs/plugins.md").read_text(encoding="utf-8")
    CODE = dict(re.findall(r"`plugins/(\w+)\.py`[^`]*(?:`[^`\n]+`[^`]*)*?\n\n```python\n(.*?)```", GUIDE, re.DOTALL))

    def setUp(self):
        super().setUp()
        self.page("_templates/default.j2", "{{ content }}")
        self.page("_templates/blog.j2", "{{ content }}")

    def example(self, name, **options):
        self.plugin(name, self.CODE[name], **options)

    def test_every_example_is_tried_here(self):
        self.assertEqual(self.GUIDE.count("```python"), len(self.CODE))
        tried = re.findall(r"self\.example\(\"(\w+)\"", Path(__file__).read_text(encoding="utf-8"))
        self.assertEqual(sorted(self.CODE), sorted(set(tried)))

    def test_the_first_plugin(self):
        self.example("gallery", settings={"columns": 3})
        for name in ("b.jpg", "a.jpg"):
            self.page("photos/" + name, "\0")
        self.assertIn('<div style="columns: 3"><img src="/photos/a.jpg" alt=""><img src="/photos/b.jpg" alt=""></div>',
                      self.shown("{{ gallery(\"photos\") }}\n"))

    def test_reading_time_and_the_year(self):
        self.example("reading")
        self.example("year")
        self.page("_templates/default.j2", "{{ content | minutes }}")
        self.assertEqual(self.shown("word " * 450), "3")
        self.page("_templates/default.j2", "{{ content }}")
        self.assertRegex(self.shown("{{ year }} {{ site.year }}\n"), r"<p>(20\d\d) \1</p>")

    def test_links_from_headings(self):
        self.example("headings")
        page = self.shown("[TOC]\n\n## Green tea\n")
        self.assertIn('<a href="#green-tea">Green tea</a>', page)
        self.assertIn('<h2 id="green-tea">', page)

    def test_the_html_of_some_pages(self):
        self.example("spaces", hooks=True)
        self.settings(agent_ready=True)
        self.page("blog/tea.md", "Title: Tea\n\nIt is 5 kg\n")
        self.assertIn("5 kg", self.shown("It is 5 kg\n"))
        self.assertIn("5&nbsp;kg", (self.root / "site/build/blog/tea.html").read_text())
        self.assertIn("5 kg", (self.root / "site/build/blog/tea.md").read_text())

    def test_a_file_with_titles(self):
        self.example("titles")
        self.page("tea.md", "Title: Tea\n\nHi\n")
        self.assertIn({"title": "Tea", "url": "/tea.html"}, json.loads(self.build()["data/titles.json"]))

    def test_slow_pages(self):
        self.example("timing", category="dev", settings={"seconds": -1}, events=True)
        self.page("tea.md", "Hi\n")
        code = ("import sys; from ssss.configuration.application import Application; "
                "from ssss.serve.preview import Preview; sys.argv = ['ssss', '--serve']; "
                "Preview(Application().read_config_again, 'shown').show('tea.html')")
        result = subprocess.run([sys.executable, "-c", code], cwd=self.root, capture_output=True, text=True)
        self.assertRegex(result.stdout, r"tea\.html [\d.]+ s\n", result.stderr)

    def test_the_message_in_the_guide(self):
        self.example("gallery")
        shutil.rmtree(self.root / "site/source/blog")
        self.page("blog/tea.md", "Title: Tea\n\n{{ gallery('x') }}\n")
        self.assertIn(re.search(r"```text\n(.*?)\n```", self.GUIDE).group(1), self.ssss().stdout)
