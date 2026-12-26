# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import subprocess
import sys
import unittest

import yaml
from jinja2 import Environment, nodes
from jinja2.meta import find_undeclared_variables

from scaffolded import Scaffolded
from ssss.common.application.variables import read_shared_file, shared_files
from ssss.common.io import html_charset
from ssss.render import ALWAYS_FROM_SSSS, FUNCTIONS_OF_SSSS, VALUES_IN_TEMPLATES
from ssss.render.engine import FILTERS

STYLESHEET = "static/css/blades.min.css"


class NewSite(Scaffolded):
    def test_scaffold_writes_only_what_is_yours(self):
        source = self.root / "site/source"
        files = {path.relative_to(source).as_posix() for path in source.rglob("*") if path.is_file()}
        self.assertEqual(files, {"index.md", "blog/index.md", "blog/first-post.md", "static/css/theme.css"})

    def test_pages_have_the_shared_layouts_and_stylesheet(self):
        built = self.build()
        for name in ("index.html", "blog/index.html", "blog/first-post.html"):
            self.assertIn('href="/' + STYLESHEET + '"', self.text(built, name))
        self.assertIn("Back to blog", self.text(built, "blog/first-post.html"))
        self.assertIn("Blades CSS", self.text(built, STYLESHEET))

    def test_no_layouts_are_needed(self):
        (self.root / "site/source/_templates").rmdir()
        self.assertIn("index.html", self.build())


class FilesOfYourOwn(Scaffolded):
    def test_one_replaced_part_is_used_by_the_shared_layouts(self):
        self.settings(site={"breadcrumbs": True})
        self.page("_templates/breadcrumbs.html", "<p>my trail</p>")
        page = self.text(self.build(), "blog/first-post.html")
        self.assertIn("<p>my trail</p>", page)
        self.assertIn("Back to blog", page)

    def test_a_layout_of_your_own_can_extend_a_shared_one(self):
        self.page("_templates/__index.j2", '{% extends "_templates/base.html" %}{% block content %}mine{% endblock %}')
        page = self.text(self.build(), "index.html")
        self.assertIn("mine", page)
        self.assertIn('href="/' + STYLESHEET + '"', page)

    def test_a_default_layout_of_your_own_is_for_every_page_as_before(self):
        self.page("_templates/default.j2", "own {{ title }}")
        self.assertEqual(self.text(self.build(), "blog/first-post.html"), "own Hello, World!")

    def test_a_stylesheet_of_your_own_replaces_the_shared_one(self):
        self.page(STYLESHEET, "p { color: red }")
        self.assertEqual(self.text(self.build(), STYLESHEET), "p { color: red }")

    def test_a_stylesheet_that_no_page_links_to_is_not_built(self):
        self.page("_templates/default.j2", "{{ content }}")
        self.assertNotIn(STYLESHEET, self.build())

    def test_a_stylesheet_is_built_in_every_encoding(self):
        self.settings(encoding="utf-16")
        for name in ("index.md", "blog/index.md", "blog/first-post.md", "static/css/theme.css"):
            path = self.root / "site/source" / name
            path.write_text(path.read_text(encoding="utf-8"), encoding="utf-16")
        self.assertIn("Blades CSS", self.build()[STYLESHEET].decode("utf-16"))

    def test_a_file_can_extend_the_one_it_replaces(self):
        self.page("_templates/base.html", '{% extends "ssss/_templates/base.html" %}{% block title %}mine{% endblock %}')
        self.page("_templates/blog.j2", '{% extends "ssss/_templates/blog.j2" %}')
        page = self.text(self.build(), "blog/first-post.html")
        self.assertIn("<title>mine</title>", page)
        self.assertIn("Back to blog", page)

    def test_the_stylesheets_are_a_block(self):
        links = '{% block stylesheets %}<link rel="stylesheet" href="/static/css/theme.css">{% endblock %}'
        self.page("_templates/base.html", '{% extends "ssss/_templates/base.html" %}' + links)
        built = self.build()
        self.assertEqual(self.text(built, "index.html").count('rel="stylesheet"'), 1)
        self.assertEqual([name for name in built if name.endswith(".css")], ["static/css/theme.css"])

    def test_a_stylesheet_is_built_for_every_kind_of_link(self):
        for link in ('<link href="static/css/blades.min.css?v=1">', "<link href='../static/css/blades.min.css'>",
                     "<link href=/repo/static/css/blades.min.css>", "<style>@import url(/static/css/blades.min.css)</style>",
                     '<link href="/static/css/site.css">'):
            with self.subTest(link=link):
                self.page("_templates/default.j2", link)
                self.page("static/css/site.css", '@import "blades.min.css";' if "site.css" in link else "")
                self.assertIn(STYLESHEET, self.build())

    def test_a_stylesheet_is_not_built_for_text_or_another_file(self):
        self.page("_templates/default.j2", '<code>/static/css/blades.min.css</code>'
                                           '<link href="/css/blades.min.css">{{ content }}')
        self.page("index.md", '`<link href="/static/css/blades.min.css">`\n')
        self.page("css/site.css", '@import "blades.min.css";')
        self.assertNotIn(STYLESHEET, self.build())

    def test_a_page_cannot_include_shared_files(self):
        self.page("index.md", '{% include "_templates/default.j2" %}')
        self.assertIn("only layouts can include", self.ssss().stdout)


class NamesForPlugins(unittest.TestCase):
    ALWAYS_GIVEN_WHEN_RENDERED = set()

    def test_a_new_name_in_a_template_never_takes_one_from_a_plugin(self):
        environment = Environment()
        environment.filters.update(FILTERS)
        known = {*ALWAYS_FROM_SSSS, *VALUES_IN_TEMPLATES, *FUNCTIONS_OF_SSSS, *self.ALWAYS_GIVEN_WHEN_RENDERED}
        read = set()
        for name in shared_files():
            if name.startswith("_templates/"):
                template = environment.parse(read_shared_file(name))
                set_here = {target.name for assign in template.find_all(nodes.Assign) for target in assign.find_all(nodes.Name)
                            if target.ctx == "store"}
                read |= find_undeclared_variables(template)
                self.assertEqual(find_undeclared_variables(template) - known - set_here, set(), name + " reads a new name. A "
                                 "plugin may have a function called that. Read it from site, or give it in every rendering")
        self.assertLessEqual({*VALUES_IN_TEMPLATES}, read | {"blog_url", "email"})


class Charset(Scaffolded):
    def test_pages_name_their_encoding_as_browsers_do(self):
        for encoding, charset in (("utf8", "utf-8"), ("utf-8-sig", "utf-8"), ("latin-1", "iso8859-1"), ("cp1252", "cp1252"),
                                  ("euc-kr", "euc-kr"), ("cp949", "euc-kr"), ("euc-jp", "euc-jp"), ("cp932", "shift-jis"),
                                  ("shift_jis", "shift-jis"), ("big5hkscs", "big5"), ("iso-2022-jp", "iso-2022-jp"),
                                  ("mac-roman", "macintosh"), ("mac-cyrillic", "x-mac-cyrillic")):
            self.assertEqual(html_charset(encoding), charset)

    def test_the_page_can_be_read(self):
        self.settings(encoding="euc-kr")
        (self.root / "site/source/index.md").write_text("# \ud55c\uad6d\uc5b4\n", encoding="euc-kr")
        page = self.build()["index.html"].decode("euc-kr")
        self.assertIn('<meta charset="euc-kr">', page)
        self.assertIn("\ud55c\uad6d\uc5b4", page)


class WithoutSeo(Scaffolded):
    SCAFFOLD = ("--scaffold", "--no-seo")
    TAGS = ('property="og:title"', 'name="twitter:card"', 'rel="canonical"', 'name="llm-content"')

    def test_it_is_a_setting(self):
        self.assertIs(yaml.safe_load((self.root / "ssss.yml").read_text(encoding="utf-8"))["site"]["seo"], False)
        page = self.text(self.build(), "index.html")
        for tag in self.TAGS:
            self.assertNotIn(tag, page)
        self.assertIn('<meta name="description"', page)
        self.assertIn('type="application/rss+xml"', page)

    def test_it_can_be_turned_on(self):
        for value in (True, None):
            self.settings(site={"seo": value})
            page = self.text(self.build(), "index.html")
            for tag in self.TAGS:
                self.assertIn(tag, page)

    def test_the_flag_is_enough(self):
        self.settings(site={"seo": True})
        self.assertNotIn(self.TAGS[0], self.text(self.build("--no-seo"), "index.html"))


class Customize(Scaffolded):
    def customize(self, *name, answer=""):
        command = [sys.executable, "-m", "ssss", "--customize", *name]
        return subprocess.run(command, cwd=self.root, capture_output=True, text=True, input=answer)

    def test_copies_one_file_and_builds_nothing(self):
        before = self.build()
        (self.root / "site/build/index.html").unlink()
        for name, path in (("blog.j2", "_templates/blog.j2"), ("_templates/base.html", "_templates/base.html"),
                           (STYLESHEET, STYLESHEET)):
            result = self.customize(name)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("site/source/" + path, result.stdout)
            self.assertTrue((self.root / "site/source" / path).is_file())
        self.assertFalse((self.root / "site/build/index.html").exists())
        self.assertEqual({name: content.strip() for name, content in self.build().items()},
                         {name: content.strip() for name, content in before.items()})

    def test_asks_before_it_replaces_yours(self):
        self.page("_templates/blog.j2", "mine")
        path = self.root / "site/source/_templates/blog.j2"
        self.customize("blog.j2")
        self.assertEqual(path.read_text(encoding="utf-8"), "mine")
        self.customize("blog.j2", answer="y\n")
        self.assertIn("extends", path.read_text(encoding="utf-8"))

    def test_lists_the_files(self):
        result = self.customize()
        self.assertEqual(result.returncode, 0)
        for name in ("base.html", "blog.j2", "breadcrumbs.html", "default.j2", "rss.xml.j2", STYLESHEET):
            self.assertIn(name + "\n", result.stdout)

    def test_listing_the_files_writes_nothing(self):
        self.settings(source="empty")
        (self.root / "empty").mkdir()
        self.assertEqual(self.customize().returncode, 0)
        self.assertEqual(list((self.root / "empty").iterdir()), [])

    def test_a_new_site_is_also_built(self):
        self.settings(source="other", output="built")
        result = self.ssss("--scaffold", "--customize", "blog.j2", "-c", str(self.root / "new.yml"))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue((self.root / "site/build/index.html").is_file())
        self.assertTrue((self.root / "site/source/_templates/blog.j2").is_file())

    def test_unknown_file(self):
        for name in ("nothing.j2", "../../ssss.yml", "_templates"):
            result = self.customize(name)
            self.assertEqual(result.returncode, 1)
            self.assertIn("has no file " + name, result.stdout)
            self.assertIn("blog.j2", result.stdout)

    def test_tells_what_a_default_layout_does(self):
        self.assertIn("also of the blog", self.customize("default.j2").stdout)


if __name__ == "__main__":
    unittest.main()
