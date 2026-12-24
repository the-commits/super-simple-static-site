# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import json
import re
from datetime import date
from html import unescape
from urllib.parse import unquote

from scaffolded import Scaffolded

HOME = ("It's: \"mine\"", "/")
BLOG = ("Blog", "/blog/")
POST = "blog/first-post.html"


class Breadcrumbs(Scaffolded):
    def trail(self, built, name):
        found = re.findall('<nav aria-label="breadcrumb">(.*?)</nav>', self.text(built, name), re.DOTALL)
        self.assertLessEqual(len(found), 1)
        items = re.findall("<li>(.*?)</li>", found[0], re.DOTALL) if found else []
        return [self.crumb(item) for item in items]

    def crumb(self, item):
        link = re.fullmatch('<a href="(.*?)">(.*?)</a>', item)
        if link:
            return unescape(link.group(2)), link.group(1)
        return unescape(re.fullmatch('<span aria-current="page">(.*?)</span>', item).group(1)), None

    def described(self, built, name):
        found = re.findall('<script type="application/ld\\+json">(.*?)</script>', self.text(built, name), re.DOTALL)
        return [json.loads(text) for text in found]


class Off(Breadcrumbs):
    def test_are_off_until_someone_turns_them_on(self):
        self.assertIn("breadcrumbs: false", (self.root / "ssss.yml").read_text(encoding="utf-8"))
        built = self.build()
        for name in ("index.html", "blog/index.html", POST):
            self.assertEqual((self.trail(built, name), self.described(built, name)), ([], []))
            self.assertNotIn("breadcrumb", self.text(built, name).lower())

    def test_a_page_can_turn_them_on(self):
        self.page("about.md", "Title: About\nBreadcrumbs: yes\n\n# About\n")
        built = self.build()
        self.assertEqual(self.trail(built, "about.html"), [HOME, ("About", None)])
        self.assertEqual(self.trail(built, POST), [])


class On(Breadcrumbs):
    def setUp(self):
        super().setUp()
        self.settings(site={"breadcrumbs": True})

    def test_lead_from_the_front_page_to_the_page(self):
        built = self.build()
        self.assertEqual(self.trail(built, "index.html"), [])
        self.assertEqual(self.trail(built, "blog/index.html"), [HOME, ("Blog", None)])
        self.assertEqual(self.trail(built, POST), [HOME, BLOG, ("Hello, World!", None)])

    def test_a_page_can_turn_them_off(self):
        for number, word in enumerate(("no", "No", "false", "off")):
            self.page("off" + str(number) + ".md", "Title: Off\nBreadcrumbs: " + word + "\n\n# Off\n")
        self.page("empty.md", "Title: Empty\nBreadcrumbs:\n\n# Empty\n")
        built = self.build()
        for number in range(4):
            self.assertEqual(self.trail(built, "off" + str(number) + ".html"), [])
            self.assertEqual(self.described(built, "off" + str(number) + ".html"), [])
        self.assertEqual(self.trail(built, "empty.html"), [HOME, ("Empty", None)])

    def test_refuse_anything_but_yes_and_no(self):
        for word in ("nope", "[1", "2"):
            self.page("docs/wrong.md", "Breadcrumbs: " + word + "\n\n# Wrong\n")
            result = self.ssss()
            self.assertEqual(result.returncode, 1)
            self.assertIn("breadcrumbs must be yes or no in docs/wrong.md: " + word, result.stdout + result.stderr)
        self.page("docs/wrong.md", "# Right\n")
        self.settings(site={"breadcrumbs": "sometimes"})
        result = self.ssss()
        self.assertEqual(result.returncode, 1)
        self.assertIn("breadcrumbs must be yes or no in the site's settings: sometimes", result.stdout + result.stderr)

    def test_skip_directories_without_a_page_of_their_own(self):
        self.page("docs/index.md", "# The docs\n")
        self.page("docs/empty/_index.md", "# Draft\n")
        self.page("docs/empty/user-guide/index.md", "Title: Guide\n\n# Guide\n")
        self.page("docs/empty/user-guide/first-steps.md", "# First\n")
        self.page("docs/empty/user-guide/index/deep.md", "# Deep\n")
        built = self.build()
        docs, guide = ("The docs", "/docs/"), ("Guide", "/docs/empty/user-guide/")
        self.assertEqual(self.trail(built, "docs/index.html"), [HOME, ("The docs", None)])
        self.assertEqual(self.trail(built, "docs/empty/user-guide/index.html"), [HOME, docs, ("Guide", None)])
        self.assertEqual(self.trail(built, "docs/empty/user-guide/first-steps.html"),
                         [HOME, docs, guide, ("First", None)])
        self.assertEqual(self.trail(built, "docs/empty/user-guide/index/deep.html"), [HOME, docs, guide, ("Deep", None)])

    def test_call_a_page_without_a_title_what_its_heading_says(self):
        self.page("docs/index.md", "# All *documents*\n")
        self.page("docs/a-file.md", "Date: 2026-01-01\n\n# My real heading\n\nText\n")
        self.page("docs/no-heading.md", "Text\n")
        self.page("docs/with-jinja.md", "# {{ site.title }}\n")
        built, docs = self.build(), ("All documents", "/docs/")
        self.assertEqual(self.trail(built, "docs/a-file.html"), [HOME, docs, ("My real heading", None)])
        self.assertEqual(self.described(built, "docs/a-file.html")[0]["itemListElement"][-1]["name"], "My real heading")
        self.assertEqual(self.trail(built, "docs/no-heading.html"), [HOME, docs, ("No Heading", None)])
        self.assertEqual(self.trail(built, "docs/with-jinja.html"), [HOME, docs, ("With Jinja", None)])

    def test_call_a_topic_without_a_title_what_its_address_says(self):
        self.page("_templates/topic.md", "# Posts\n")
        self.page("blog/a.md", "Title: A\nTopics: The web\n\nText\n")
        self.assertEqual(self.trail(self.build(), "blog/topics/the-web.html")[-1], ("The Web", None))

    def test_know_an_index_that_is_not_markdown(self):
        self.page("old-pages/index.html", "Title: not front matter\n\n<h1>Old</h1>")
        self.page("old-pages/page.md", "# Page\n")
        self.assertEqual(self.trail(self.build(), "old-pages/page.html"),
                         [HOME, ("Old Pages", "/old-pages/"), ("Page", None)])

    def test_leave_out_an_index_that_is_not_built_as_a_page(self):
        self.settings(data=r"(blog/.*|docs/page)\.md")
        self.page("docs/index.md", "# Not a page\n")
        self.page("docs/page.md", "# Page\n")
        self.assertEqual(self.trail(self.build(), "docs/page.html"), [HOME, ("Page", None)])

    def test_follow_the_address_of_the_blog(self):
        self.settings(site={"blog_url": "/news/articles"})
        self.page("news/index.md", "Title: News\n\n# News\n")
        self.assertEqual(self.trail(self.build(), "news/articles/first-post.html"),
                         [HOME, ("News", "/news/"), ("Blog", "/news/articles/"), ("Hello, World!", None)])

    def test_lead_to_pages_whatever_they_are_called(self):
        self.page("what? #1/index.md", 'Title: <b>"Q" & A</b>\n\n# Q\n')
        self.page("what? #1/å.md", "Title: One\n    Two\n\n# Å\n")
        built = self.build()
        trail = self.trail(built, "what? #1/å.html")
        self.assertEqual(trail, [HOME, ('<b>"Q" & A</b>', "/what%3F%20%231/"), ("One Two", None)])
        self.assertIn(unquote(trail[1][1]).lstrip("/") + "index.html", built)
        self.assertEqual([item["name"] for item in self.described(built, "what? #1/å.html")[0]["itemListElement"]],
                         [title for title, url in trail])

    def test_escape_titles(self):
        self.page("about.md", "Title: </script><script>alert('1 & 2')</script>\n\n# About\n")
        built = self.build()
        self.assertIn("<span aria-current=\"page\">&lt;/script&gt;&lt;script&gt;alert(&#39;1 &amp; 2&#39;)&lt;/script&gt;<",
                      self.text(built, "about.html"))
        self.assertEqual(self.described(built, "about.html")[0]["itemListElement"][1]["name"],
                         "</script><script>alert('1 & 2')</script>")

    def test_are_left_out_of_pages_that_are_not_markdown(self):
        self.page("404.html", '{% extends "_templates/base.html" %}{% block content %}<h1>Gone</h1>{% endblock %}')
        built = self.build()
        self.assertIn("<h1>Gone</h1>", self.text(built, "404.html"))
        self.assertEqual(self.trail(built, "404.html"), [])
        self.assertEqual(self.described(built, "404.html"), [])

    def test_always_have_a_text(self):
        for title, text in ((2026, "2026"), (date(2026, 12, 23), "2026-12-23"), ("", "/"), (None, "/")):
            self.settings(site={"title": title})
            built = self.build()
            self.assertEqual(self.trail(built, "blog/index.html"), [(text, "/"), ("Blog", None)])
            self.assertEqual(self.described(built, "blog/index.html")[0]["itemListElement"][0]["name"], text)

    def test_use_the_encoding_of_the_site(self):
        self.settings(encoding="latin-1")
        source = self.root / "site/source/docs"
        source.mkdir()
        (source / "index.md").write_bytes("Title: Åäö\n\n# Docs\n".encode("latin-1"))
        (source / "日本-page.md").write_bytes(b"Text\n")
        page = self.build()["docs/日本-page.html"].decode("latin-1")
        self.assertIn('<a href="/docs/">Åäö</a>', page)
        self.assertIn('<span aria-current="page">?? Page</span>', page)

    def test_tell_search_engines_the_same(self):
        self.settings(site={"url": "https://example.com/sub/"})
        built = self.build()
        self.assertEqual(self.described(built, "index.html"), [])
        self.assertEqual(self.described(built, POST), [{
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": HOME[0], "item": "https://example.com/sub/"},
                {"@type": "ListItem", "position": 2, "name": "Blog", "item": "https://example.com/sub/blog/"},
                {"@type": "ListItem", "position": 3, "name": "Hello, World!",
                 "item": "https://example.com/sub/blog/first-post.html"},
            ],
        }])

    def test_use_the_same_addresses_as_the_pages(self):
        self.settings(clean_urls=True)
        self.assertEqual(self.described(self.build(), POST)[0]["itemListElement"][-1]["item"],
                         "https://example.com/blog/first-post")

    def test_have_a_template_and_a_place_that_can_be_changed(self):
        self.page("_templates/breadcrumbs.html", "<p>{% for crumb in breadcrumbs %}/{{ crumb.title | e }}{% endfor %}</p>")
        self.page("_templates/blog.j2", '{% extends "_templates/base.html" %}{% block breadcrumbs %}{% endblock %}'
                  '{% block content %}{{ content }}{% include "_templates/breadcrumbs.html" %}{% endblock %}')
        self.page("about.md", "# About\n")
        built = self.build()
        self.assertRegex(self.text(built, "about.html"), "(?s)<p>/It&#39;s: &#34;mine&#34;/About</p>.*<h1>")
        self.assertRegex(self.text(built, POST), "(?s)<h1>.*<p>/It&#39;s: &#34;mine&#34;/Blog/Hello, World!</p>")
        self.assertEqual(self.text(built, POST).count("<p>/It"), 1)


class WithoutTags(Breadcrumbs):
    SCAFFOLD = ("--scaffold", "--no-seo")

    def test_are_shown_but_not_described(self):
        self.settings(site={"breadcrumbs": True})
        built = self.build()
        self.assertEqual(self.trail(built, POST), [HOME, BLOG, ("Hello, World!", None)])
        self.assertEqual(self.described(built, POST), [])
        self.assertNotIn("{%", self.text(built, POST))
