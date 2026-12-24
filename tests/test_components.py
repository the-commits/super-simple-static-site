# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import re
import unittest
from pathlib import Path

from scaffolded import Scaffolded
from ssss.common.application.variables import read_shared_file
from ssss.render.heading import heading_apart

DOCUMENTS = Path(__file__).parent.parent / "docs"
COLORS = ("ink", "paper", "muted", "link", "border", "surface", "on-surface")
ACCENTS = ("accent-1", "accent-2", "accent-3", "accent-4")
SIZES = ("space-1", "space-7", "text-1", "text-4", "font-body", "font-display", "font-code")
READABLE = (("ink", "paper"), ("muted", "paper"), ("link", "paper"), ("on-surface", "surface"), ("on-accent", "accent-1"))
READABLE_CONTRAST = 4.5


def luminance(color) -> float:
    channels = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [channel / 12.92 if channel <= .04045 else ((channel + .055) / 1.055) ** 2.4 for channel in channels]
    return sum(share * channel for share, channel in zip((.2126, .7152, .0722), linear))


def contrast(one, other) -> float:
    darkest, lightest = sorted((luminance(one), luminance(other)))
    return (lightest + .05) / (darkest + .05)


class Stylesheet(Scaffolded):
    def css(self):
        return self.text(self.build(), "static/css/ssss.css")

    def themes(self, css):
        values = dict(re.findall(r"--([\w-]+): (#[0-9a-f]{6});", css))
        return [values | {name: values[theme + "-" + name] for name in COLORS} for theme in ("light", "dark")]

    def test_the_variables_exist(self):
        css = self.css()
        for name in COLORS + ACCENTS + SIZES + ("on-accent",):
            self.assertIn("--" + name + ": ", css)

    def test_a_chosen_dark_theme_is_the_same_as_the_systems(self):
        blocks = re.findall(r":where\((:root:not\(\[data-theme\]\)|\[data-theme=dark\])\) \{([^}]*)\}", self.css())
        self.assertEqual(len(blocks), 2)
        self.assertEqual(*[re.findall(r"--.*;", block) for _, block in blocks])
        self.assertIn("--ink: var(--dark-ink);", blocks[0][1])

    def test_text_is_readable(self):
        for theme in self.themes(self.css()):
            for text, background in READABLE:
                seen = contrast(theme[text], theme[background])
                self.assertGreaterEqual(seen, READABLE_CONTRAST, text + " on " + background)

    def test_every_variable_is_used(self):
        css = self.css()
        for name in set(re.findall(r"^\s*--(?!pico|space)([\w-]+):", css, re.M)):
            self.assertIn("var(--" + name + ")", css, name)

    def test_selectors_are_never_stronger_than_a_class(self):
        css = re.sub(r":where\([^{]*?\)(?= \{)", "", self.css())
        for selector in re.findall(r"^([^@{}\s][^{}]*) \{", css, re.M):
            for part in selector.split(","):
                names = re.findall(r"(?<!:)[.#\[:][\w=\[-]+", part)
                self.assertLessEqual(len(names), 1, part)
                self.assertNotIn("#", part)

    def test_blades_still_needs_the_correction_of_inline_code(self):
        self.assertIn("code, kbd, samp, var { display: inline; }", self.css())
        self.assertRegex(read_shared_file("static/css/blades.min.css"), r"code[^{}]*\{[^{}]*display:inline-block")


class Theme(Scaffolded):
    def test_it_is_yours_and_loaded_last(self):
        theme = self.root / "site/source/static/css/theme.css"
        self.assertIn("--light-link:", theme.read_text(encoding="utf-8"))
        links = re.findall(r'<link rel="stylesheet" href="/static/css/([^"]+)">', self.text(self.build(), "index.html"))
        self.assertEqual(links, ["blades.min.css", "ssss.css", "theme.css"])

    def test_a_deleted_theme_is_not_a_broken_link(self):
        (self.root / "site/source/static/css/theme.css").unlink()
        self.assertIn("static/css/theme.css", self.build())


class Parts(Scaffolded):
    def article(self, content, name="blog/post.html"):
        self.page(name.replace(".html", ".md"), content)
        return self.text(self.build(), name)

    def test_a_post_has_its_title_once_then_the_date(self):
        page = self.article("Title: Short\nDate: July 29, 2026\n\n# A *long* title\n\nText\n")
        self.assertEqual(re.findall("<h1>(.*?)</h1>", page), ["A <em>long</em> title"])
        self.assertRegex(page, r'(?s)</h1>\s*<p class="post-meta">\s*<time datetime="2026-07-29">July 29, 2026</time>')
        self.assertIn('<p class="back"><a href="/blog/">', page)

    def test_the_title_is_used_when_the_text_has_no_heading(self):
        self.assertIn("<h1>Q&amp;A</h1>", self.article("Title: Q&A\nDate: 2026-07-29\n\nText\n"))
        self.assertIn("<h1>Q&amp;A</h1>", self.article("Title: Q&A\n\nText\n", "page.html"))

    def test_a_heading_after_other_text_stays_there(self):
        page = self.article("Title: T\n\nFirst\n\n# Then\n", "page.html")
        self.assertEqual(re.findall("<h1>(.*?)</h1>", page), ["Then"])
        self.assertLess(page.index("First"), page.index("Then"))

    def test_a_page_without_a_title_gets_no_empty_heading(self):
        self.assertNotIn("<h1", self.article("Text\n", "page.html"))

    def test_a_title_of_your_own_is_used_everywhere(self):
        self.page("_templates/title.html", '<h1 class="mine">{{ title | e }}</h1>')
        built = self.build()
        for name in ("blog/index.html", "blog/first-post.html"):
            self.assertEqual(self.text(built, name).count("<h1"), 1)
            self.assertIn('<h1 class="mine">', self.text(built, name))

    def test_tags_of_your_own_in_every_head(self):
        self.page("_templates/head.html", '<link rel="preload" href="/f">')
        built = self.build()
        for name in ("index.html", "blog/first-post.html"):
            self.assertRegex(self.text(built, name), r'(?s)theme.css">\s*<link rel="preload" href="/f">\s*</head>')

    def test_the_footer_names_the_author_and_the_feed(self):
        self.settings(site={"author": "A & B"})
        self.assertRegex(self.text(self.build(), "index.html"), r'(?s)<footer.*A &amp; B.*href="/rss.xml".*</footer>')
        self.assertNotRegex(self.text(self.build("--no-feed"), "index.html"), r'(?s)<footer.*rss.xml.*</footer>')
        self.settings(site={"author": None})
        self.assertNotIn("<footer", self.text(self.build("--no-feed"), "index.html"))

    def test_the_list_of_posts_can_be_styled(self):
        self.assertRegex(self.text(self.build(), "blog/index.html"), r'(?s)<div class="post-list">.*first-post.html')


class Headings(unittest.TestCase):
    def apart(self, content, **page):
        found = heading_apart(page | {"content": content})
        return found["page_heading"], found["content_without_heading"]

    def test_the_first_heading_is_taken_out(self):
        self.assertEqual(self.apart("<h1>A</h1>\n<p>b</p>"), ("A", "<p>b</p>"))
        self.assertEqual(self.apart("<H1>A</H1><p>b</p>", title="T"), ("A", "<p>b</p>"))

    def test_comments_may_come_first(self):
        self.assertEqual(self.apart("<!-- a -->\n<!-- b -->\n<h1>A</h1>\n<p>b</p>"), ("A", "<!-- a -->\n<!-- b -->\n<p>b</p>"))
        self.assertEqual(self.apart("<!-- <h1>Old</h1> --><p>b</p>", title="T"), ("T", "<!-- <h1>Old</h1> --><p>b</p>"))

    def test_a_heading_with_attributes_or_after_text_stays(self):
        for content in ('<h1 id="top" title="a > b">A</h1><p>b</p>', "<p>b</p><h1>A</h1>"):
            self.assertEqual(self.apart(content, title="T"), ("", content))

    def test_the_title_is_used_when_there_is_none(self):
        self.assertEqual(self.apart("<p>b</p>", title="A & B"), ("A &amp; B", "<p>b</p>"))
        self.assertEqual(self.apart("<p>b</p>"), ("", "<p>b</p>"))


class Layouts(Scaffolded):
    def test_names_of_your_own_come_first(self):
        self.settings(site={"posts": "12 posts", "page_heading": "Mine"})
        self.page("_templates/default.j2", "[{{ posts }}|{{ page_heading }}]")
        self.page("front.md", "Posts: 3\nPage_heading: Front\n\n# A\n")
        built = self.build()
        self.assertEqual(self.text(built, "index.html"), "[12 posts|Mine]")
        self.assertEqual(self.text(built, "front.html"), "[3|Front]")

    def test_only_the_blogs_first_page_is_a_list(self):
        self.page("blog/about.md", "Title: About\n\nSee [this](/x).\n")
        built = self.build()
        about = self.text(built, "blog/about.html")
        self.assertNotIn("post-list", about)
        self.assertNotIn("post-meta", about)
        self.assertIn("Back to blog", about)
        self.assertIn("post-list", self.text(built, "blog/index.html"))
        self.assertNotIn("Back to blog", self.text(built, "blog/index.html"))

    def test_text_is_escaped_and_authors_are_joined(self):
        self.settings(site={"author": ["Ann", "B & C"]})
        self.page("blog/d.md", "Title: D\nDate: Spring & <Summer>\n\nText\n")
        page = self.text(self.build(), "blog/d.html")
        self.assertIn("<span>Spring &amp; &lt;Summer&gt;</span>", page)
        self.assertIn("<span>Ann, B &amp; C</span>", page)

    def test_the_documented_heading_is_never_empty(self):
        documented = re.search(r".*shout.*", (DOCUMENTS / "templates.md").read_text(encoding="utf-8")).group()
        self.page("_templates/title.html", documented)
        self.page("late.md", "Text\n\n# Late\n")
        built = self.build()
        self.assertNotIn("shout", self.text(built, "late.html"))
        self.assertIn('<h1 class="shout">', self.text(built, "index.html"))

    def test_smaller_headings_are_not_larger(self):
        self.assertIn("h4, h5, h6 { --pico-font-size: var(--text-1); }", self.text(self.build(), "static/css/ssss.css"))

    def test_layouts_can_list_posts(self):
        self.page("_templates/__index.j2", "{% for post in posts('blog') %}{{ post.title }} {{ post.url }}{% endfor %}")
        self.assertEqual(self.text(self.build(), "index.html"), "Hello, World! /blog/first-post.html")

    def test_front_matter_of_the_same_name_comes_first(self):
        self.page("_templates/default.j2", "{{ posts }}")
        self.page("page.md", "Posts: mine\n\nText\n")
        self.assertEqual(self.text(self.build(), "page.html"), "mine")

    def test_a_setting_of_the_same_name_comes_first(self):
        self.settings(site={"posts": "mine"})
        self.page("_templates/default.j2", "{{ posts }}")
        self.assertEqual(self.text(self.build(), "index.html"), "mine")

    def test_places_in_the_base_can_be_filled(self):
        self.page("_templates/__index.j2", '{% extends "_templates/base.html" %}'
                                           '{% block main_class %}container wide{% endblock %}'
                                           '{% block head_end %}<link rel="preload" href="/f">{% endblock %}'
                                           '{% block footer %}mine{% endblock %}')
        page = self.text(self.build(), "index.html")
        self.assertIn('<main class="container wide">', page)
        self.assertRegex(page, r'(?s)theme.css">\s*<link rel="preload" href="/f">\s*</head>')
        self.assertRegex(page, r"</main>\s*mine\s*</body>")


if __name__ == "__main__":
    unittest.main()
