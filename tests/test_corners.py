# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import re
from pathlib import Path

from scaffolded import Scaffolded
from ssss.common.application.variables import read_shared_file
from ssss.configuration.checks import SETTINGS

DOCUMENTS = Path(__file__).parent.parent / "docs"
FIRST_POST = "blog/first-post.html"


class Refusing(Scaffolded):
    def refused(self, reason):
        result = self.ssss()
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn(reason, result.stdout)


class Headings(Scaffolded):
    def test_a_heading_names_the_page_also_with_a_layout_of_your_own(self):
        self.page("foo-page.md", "# About us\n")
        self.page("other.html", '<h1 class="big">\n  Two\n  lines\n</h1>')
        self.page("_templates/title.html", re.search(r".*shout.*", (DOCUMENTS / "templates.md").read_text()).group())
        built = self.build()
        self.assertIn('<h1 class="shout">About us</h1>', self.text(built, "foo-page.html"))
        self.assertIn("[About us](https://example.com/foo-page.html)", self.text(built, "llms.txt"))
        self.assertIn("[Two lines](https://example.com/other.html)", self.text(built, "llms.txt"))

    def test_the_name_of_the_site_in_a_layout_is_not_the_name_of_the_page(self):
        self.page("_templates/default.j2", '<h1 class="logo">My site</h1>{{ content }}')
        self.page("about.md", "# About us\n")
        self.assertIn("[About us](https://example.com/about.html)", self.text(self.build(), "llms.txt"))


class Places(Scaffolded):
    def test_neither_the_output_nor_the_settings_are_built_as_pages(self):
        self.settings(source=".", output="build")
        self.page("../../index.md", "# Home\n")
        self.page("../../builds/page.md", "# Page\n")
        for _ in range(2):
            self.assertEqual(self.ssss().returncode, 0)
            built = {path.relative_to(self.root / "build").as_posix() for path in (self.root / "build").rglob("*")}
            self.assertIn("index.html", built)
            self.assertIn("builds/page.html", built)
            self.assertEqual({name for name in built if name.startswith("build/") or name.endswith(".yml")}, set())

    def test_a_site_in_a_subdirectory_is_warned_about(self):
        for url, warns in (("https://example.com", False), ("https://example.com/", False), ("https://example.com/me", True)):
            with self.subTest(url=url):
                self.settings(site={"url": url})
                self.assertEqual("root of its host" in self.ssss().stderr, warns)


class YesAndNo(Scaffolded):
    def test_one_in_quotes_is_warned_about(self):
        self.settings(followlinks="no", clean_urls="yes", site={"seo": "no"})
        said = self.ssss().stderr
        for warning in ("followlinks: 'no' is text, and counts as yes", "clean_urls: 'yes' is text, and counts as no",
                        "seo: 'no' is text, and counts as yes"):
            self.assertIn(warning + ". Write yes or no without quotes", said)
        self.assertNotIn("agent_ready", said)

    def test_the_warning_tells_what_is_built(self):
        self.page("../elsewhere/linked.md", "# Linked\n")
        (self.root / "site/source/linked").symlink_to(self.root / "site/elsewhere")
        self.settings(followlinks="no", clean_urls="yes", site={"seo": "no"})
        built = self.build()
        self.assertIn("linked/linked.html", built)
        self.assertIn("/linked/linked.html</loc>", self.text(built, "sitemap.xml"))
        self.assertIn('rel="canonical"', self.text(built, "index.html"))

    def test_one_without_quotes_is_not_warned_about(self):
        self.settings(followlinks=False, clean_urls=True, agent_ready=None, site={"seo": False})
        self.assertNotIn("quotes", self.ssss().stderr)


class UnknownSettings(Scaffolded):
    def warnings_with(self, **settings):
        before = (self.root / "ssss.yml").read_bytes()
        self.settings(**settings)
        result = self.ssss()
        (self.root / "ssss.yml").write_bytes(before)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return [line for line in result.stderr.splitlines() if "isn't a setting" in line]

    def test_a_name_that_is_almost_right_is_told_with_the_right_one(self):
        for wrong, right in (("folowlinks", "followlinks"), ("Clean_Urls", "clean_urls"), ("clean-urls", "clean_urls")):
            self.assertEqual(self.warnings_with(**{wrong: True}),
                             [wrong + " isn't a setting, so it does nothing. Did you mean " + right + "?"])

    def test_a_name_that_belongs_under_site_is_told_so(self):
        for name in ("title", "image_width", "icon", "content_signal"):
            self.assertEqual(self.warnings_with(**{name: "Tea"}),
                             [name + " isn't a setting, so it does nothing. Did you mean " + name + " under site?"])

    def test_any_other_name_is_told_without_a_guess(self):
        for name in ("no_feed", "no_seo", "site_url", "sitemap", "base_url", "destination", "filters"):
            self.assertEqual(self.warnings_with(**{name: True}), [name + " isn't a setting, so it does nothing"])

    def test_a_name_that_is_no_text_never_stops_the_build(self):
        (self.root / "ssss.yml").write_text("no: 1\n2026: x\n? 0x" + "f" * 5000 + "\n: 1\n", encoding="utf-8")
        self.assertEqual(self.ssss().returncode, 0)

    def test_a_part_that_is_used_in_other_places_is_fine(self):
        text = "x-common: &x\n  title: Tea\nsite:\n  <<: *x\n  url: https://example.com\n"
        (self.root / "ssss.yml").write_text(text, encoding="utf-8")
        self.assertNotIn("isn't a setting", self.ssss().stderr)
        self.assertIn("<title>Tea</title>", self.text(self.build(), "index.html"))

    def test_names_of_your_own_under_site_are_fine(self):
        self.assertEqual(self.warnings_with(site={"favourite": "Tea", "folowlinks": True}), [])

    def test_every_setting_in_the_documentation_is_known(self):
        table = (DOCUMENTS / "settings.md").read_text(encoding="utf-8").partition("## `site`")[0]
        self.assertEqual(sorted(re.findall(r"^\| `(\w+)` \|", table, re.MULTILINE)), sorted(SETTINGS))


class Topics(Scaffolded):
    def test_a_page_that_almost_has_the_name_of_a_topic_is_warned_about(self):
        self.page("blog/tagged.md", "Topics: Rust, Go\n\nText\n")
        self.page("blog/topics/Rust.md", "# Mine\n")
        self.page("blog/topics/go.md", "# Mine\n")
        self.assertRegex(self.ssss().stderr, r"blog/topics/Rust\.md .* blog/topics/rust\.md")
        self.assertNotIn("go.md is", self.ssss().stderr)


class Texts(Refusing):
    def test_a_description_on_two_lines_is_one_text(self):
        self.page("blog/long.md", "Description: First\n    second\n\n[{{ description }}]\n")
        self.page("list.md", '{% for post in posts("blog") %}[{{ post.description }}]{% endfor %}')
        built = self.build()
        self.assertIn("[First second]", self.text(built, "blog/long.html"))
        self.assertIn("[First second]", self.text(built, "list.html"))

    def test_a_link_in_a_post_does_not_move_the_post(self):
        self.page("blog/link.md", "Url: https://other.example/article\n\n[{{ url }}]\n")
        page = self.text(self.build(), "blog/link.html")
        self.assertIn('<link rel="canonical" href="https://example.com/blog/link.html">', page)
        self.assertIn('<meta property="og:url" content="https://example.com/blog/link.html">', page)
        self.assertEqual(page.count("other.example"), 1)

    def test_a_word_called_site_does_not_move_the_page(self):
        self.page("h.md", "Site: mine\n\nText\n")
        self.assertIn('<link rel="canonical" href="https://example.com/h.html">', self.text(self.build(), "h.html"))

    def test_a_blank_locale_is_the_usual_one(self):
        self.settings(site={"locale": None})
        self.page("blank.md", "Locale:\n\nText\n")
        built = self.build()
        for name in ("index.html", "blank.html"):
            self.assertIn('<meta property="og:locale" content="en_US">', self.text(built, name))

    def test_a_language_that_yaml_does_not_read_as_text(self):
        self.settings(site={"language": False})
        self.refused('language must be text. Norwegian needs quotes: "no"')
        self.settings(site={"language": "no"})
        self.assertIn('<html lang="no">', self.text(self.build(), "index.html"))

    def test_llms_txt_keeps_its_form(self):
        self.settings(site={"title": "My\nsite", "author": ["Anna", "Bo"], "description": "One\n\n# two"})
        self.page("odd.md", "Title: a] and [b\n\nText\n")
        text = self.text(self.build(), "llms.txt")
        self.assertIn("# My site\n\n> One # two\n", text)
        self.assertIn("- Author: Anna, Bo\n", text)
        self.assertIn(r"- [a\] and \[b](https://example.com/odd.html)", text)

    def test_settings_that_are_left_out_are_not_made_up(self):
        (self.root / "ssss.yml").write_text("site:\n  title: Mine\n  url: https://example.com\n", encoding="utf-8")
        built = self.build("--agent-ready")
        for name, content in built.items():
            for made_up in (b"Site Description", b"developer"):
                self.assertNotIn(made_up, content, name)
        self.assertIn("# Mine\n\n## Site\n\n- URL: https://example.com\n\n## Pages\n", self.text(built, "llms.txt"))

    def test_code_is_not_cut_off_on_paper(self):
        self.assertRegex(read_shared_file("static/css/ssss.css"), r"@media print \{\s*pre, pre code \{[^}]*pre-wrap")
