# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import re
import unittest
import xml.etree.ElementTree as ElementTree
from urllib.parse import unquote

from scaffolded import Scaffolded
from ssss.render import BlogRoute, JinjaEngine, MarkdownRule, Site


class WithTopics(Scaffolded):
    def post(self, name, topics, date="2026-07-29", title=None):
        lines = ("Title: " + (title or name), "Date: " + date, "Topics: " + topics, "", "Text", "")
        self.page("blog/" + name + ".md", "\n".join(lines))

    def links(self, page):
        return re.findall(r'<a (?:class="topic" rel="tag" )?href="([^"]+)">([^<]+)</a>', page)

    def refused(self, *reasons):
        result = self.ssss()
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertEqual(len(result.stdout.strip().splitlines()), 1, result.stdout)
        for reason in reasons:
            self.assertIn(reason, result.stdout)


class TopicPages(WithTopics):
    def test_nothing_is_built_without_topics(self):
        self.post("blank", "")
        self.post("commas", " , ,")
        built = self.build()
        self.assertEqual([name for name in built if "topics" in name], [])
        self.assertNotIn("topic", self.text(built, "blog/index.html"))
        self.assertNotIn("topic", self.text(built, "blog/blank.html"))

    def test_each_topic_lists_its_posts_newest_first(self):
        self.post("old", "Rust, The web", "2026-01-01")
        self.post("new", "rust", "2026-05-01")
        self.post("other", "The web\n    Go", "2026-03-01")
        built = self.build()
        rust = self.text(built, "blog/topics/rust.html")
        self.assertEqual([link for link in self.links(rust) if "/blog/" in link[0]],
                         [("/blog/new.html", "new"), ("/blog/old.html", "old")])
        self.assertIn("<h1>rust</h1>", rust)
        self.assertIn("&mdash; 2026-05-01", rust)
        self.assertIn('<div class="post-list">', rust)
        self.assertIn("/blog/other.html", self.text(built, "blog/topics/the-web.html"))
        self.assertIn("/blog/other.html", self.text(built, "blog/topics/go.html"))

    def test_the_index_counts_them_by_name(self):
        self.post("one", "b, A")
        self.post("two", "B")
        index = self.text(self.build(), "blog/topics/index.html")
        self.assertIn("<h1>Topics</h1>", index)
        self.assertRegex(index, r'(?s)<a href="/blog/topics/a.html">A</a> &mdash; 1'
                                r'.*<a href="/blog/topics/b.html">[bB]</a> &mdash; 2')

    def test_one_spelling_from_the_newest_post(self):
        self.post("old", "RUST", "2026-01-01")
        self.post("new", "Rust, rust", "2026-05-01")
        built = self.build()
        self.assertEqual(self.links(self.text(built, "blog/old.html"))[0], ("/blog/topics/rust.html", "Rust"))
        self.assertEqual(self.text(built, "blog/new.html").count('class="topic"'), 1)

    def test_every_name_has_a_working_address(self):
        names = ("C++", "C#", "C", "Åäö", "A/B testing", "Node.js", ".NET", "50% off?", "<b>", "Q&A", "_x_", "a: b", "\u732b")
        self.post("names", ", ".join(names))
        built = self.build("--agent-ready")
        links = [link for link in self.links(self.text(built, "blog/names.html")) if "/topics/" in link[0]]
        self.assertEqual(len(links), len(names))
        for url, _ in links:
            self.assertIn(unquote(url).lstrip("/"), built)
        self.assertIn("<h1>C#</h1>", self.text(built, "blog/topics/c#.html"))
        self.assertIn("<h1>_x_</h1>", self.text(built, "blog/topics/x_.html"))
        self.assertIn("<h1>&lt;b&gt;</h1>", self.text(built, "blog/topics/-b-.html"))

    def test_two_topics_with_the_same_address_are_refused(self):
        self.post("one", "A/B, A B")
        self.refused("A/B", "A B", "the same address")

    def test_spaces_do_not_make_another_topic(self):
        self.post("one", "Open source")
        self.post("two", "open  source")
        self.assertRegex(self.text(self.build(), "blog/topics/index.html"), "(?i)open source</a> &mdash; 2")

    def test_a_very_long_topic(self):
        self.post("one", "\u732b" * 300)
        url = self.links(self.text(self.build(), "blog/one.html"))[0][0]
        self.assertTrue((self.root / "site/build" / unquote(url).lstrip("/")).is_file())

    def test_a_post_without_a_date_shows_its_topics(self):
        self.page("blog/undated.md", "Title: Undated\nTopics: Rust\n\nText\n")
        page = self.text(self.build(), "blog/undated.html")
        self.assertIn('class="topic"', page)
        self.assertNotIn("<time", page)

    def test_a_topic_cannot_take_the_place_of_the_list(self):
        self.post("one", "Index")
        self.refused("Index", "the same address")

    def test_addresses_follow_the_settings(self):
        self.settings(site={"blog_url": "/news", "breadcrumbs": True}, clean_urls=True)
        self.post("one", "Rust")
        built = self.build()
        page = self.text(built, "news/topics/rust.html")
        self.assertIn('<link rel="canonical" href="https://example.com/news/topics/rust">', page)
        self.assertIn('class="topic" rel="tag" href="/news/topics/rust"', self.text(built, "news/one.html"))
        self.assertRegex(page, r'(?s)href="/news/">Blog</a>.*href="/news/topics/">Topics</a>.*aria-current="page">Rust<')
        self.assertIn('href="/news/topics/"', self.text(built, "news/index.html"))


class OwnPages(WithTopics):
    def test_a_page_of_your_own_replaces_a_generated_one(self):
        self.post("one", "Rust")
        self.page("blog/topics/rust.md", "Title: All about Rust\n\n# Mine\n\n{% for post in posts('blog', topic='RUST') %}"
                                         "{{ post.url }}{% endfor %}\n")
        self.page("blog/topics/index.html", "{{ title }} by hand")
        built = self.build()
        self.assertIn("<h1>Mine</h1>", self.text(built, "blog/topics/rust.html"))
        self.assertIn("/blog/one.html", self.text(built, "blog/topics/rust.html"))
        self.assertIn("by hand", self.text(built, "blog/topics/index.html"))

    def test_the_texts_can_be_changed(self):
        self.post("one", "Rust")
        self.page("_templates/topics.md", "Title: Ämnen\n\n# Ämnen\n\n"
                                          "{% for topic in all_topics() %}{{ topic.title }}{% endfor %}\n")
        self.page("_templates/blog/topics.j2", "own {{ content }}")
        built = self.build()
        self.assertIn("own <h1>Ämnen</h1>\n<p>Rust</p>", self.text(built, "blog/topics/index.html"))
        self.assertTrue(self.text(built, "blog/topics/rust.html").startswith("own"))

    def test_an_old_default_layout_works(self):
        self.post("one", "Rust")
        self.page("_templates/default.j2", "old {{ title }} {{ content }}")
        self.assertRegex(self.text(self.build(), "blog/topics/rust.html"), r"(?s)^old Rust <h1>Rust</h1>.*/blog/one.html")

    def test_your_own_front_matter_is_left_alone(self):
        self.post("one", "Rust, Go")
        self.page("_templates/blog.j2", "{{ topics }}|{% for topic in page_topics %}"
                                        "{{ topic.title }}={{ topic.count }} {% endfor %}")
        self.assertEqual(self.text(self.build(), "blog/one.html"), "Rust, Go|Rust=1 Go=1 ")

    def test_your_own_settings_and_front_matter_come_first(self):
        self.settings(site={"page_topics": "mine", "all_topics": "/archive"})
        self.post("one", "Rust")
        self.assertIn("/blog/one.html", self.text(self.build(), "blog/index.html"))
        self.page("_templates/default.j2", "{{ page_topics }}")
        self.page("about.md", "Page_topics: Front\n\nText\n")
        built = self.build()
        self.assertEqual((self.text(built, "index.html"), self.text(built, "about.html")), ("mine", "Front"))

    def test_pages_that_are_not_markdown_can_list_posts(self):
        self.post("one", "Rust")
        self.page("_templates/footer.html", "{% for post in posts('blog') %}{{ post.url }} {% endfor %}"
                                            "{{ all_topics() | length }}")
        self.page("404.html", '{% extends "_templates/base.html" %}{% block content %}<h1>Not found</h1>{% endblock %}')
        self.assertIn("/blog/one.html 1", self.text(self.build(), "404.html"))

    def test_changing_a_post_in_a_layout_changes_only_that_list(self):
        self.page("_templates/__a.j2", "{% for post in posts('blog') %}{% set _ = post.update(title='x') %}{% endfor %}")
        self.page("a.md", "Text\n")
        self.assertIn("Hello, World!</a>", self.text(self.build(), "blog/index.html"))

    def test_posts_are_read_once(self):
        source = self.root / "site/source"
        site = Site({"searchpath": str(source), "outpath": str(self.root), "encoding": "utf-8", "env_globals": {},
                     "route": BlogRoute(), "agent_ready": False, "settings_file": "ssss.yml",
                     "older_dates_file": "ssss.dates.yml",
                     "rules": [MarkdownRule(r".*\.md")]}, JinjaEngine(str(source)))
        self.assertEqual(len(site.blog.posts("blog")), 1)
        (source / "blog/first-post.md").unlink()
        self.assertEqual(len(site.blog.posts("blog", topic="none")) + len(site.blog.posts("blog")), 1)

    def test_topics_are_for_posts(self):
        self.page("about.md", "Title: About\nTopics: Rust\n\nText\n")
        built = self.build()
        self.assertNotIn("blog/topics/rust.html", built)
        self.page("_templates/default.j2", "{{ page_topics | length }}")
        self.post("one", "Rust")
        self.assertEqual(self.text(self.build(), "about.html"), "0")


class OtherFiles(WithTopics):
    def test_feed_has_categories_but_no_topic_pages(self):
        self.post("one", "Q&A, The web")
        items = {item.findtext("link"): [category.text for category in item.iter("category")]
                 for item in ElementTree.fromstring(self.build()["rss.xml"]).iter("item")}
        self.assertEqual(items["https://example.com/blog/one.html"], ["Q&A", "The web"])
        self.assertEqual(items["https://example.com/blog/first-post.html"], [])
        self.assertEqual([link for link in items if "topics" in link], [])

    def test_a_topic_is_spelled_the_same_in_the_feed(self):
        self.post("a", "rust, The Web", date="2026-01-01")
        self.post("b", "RUST", date="2026-01-02")
        self.post("c", "Rust", date="2026-01-03")
        self.page("other.md", "Title: Other\nDate: 2026-01-04\nTopics: rust, Other\n\nText\n")
        categories = re.findall("<category>(.*?)</category>", self.text(self.build(), "rss.xml"))
        self.assertEqual(sorted(categories), ["Other", "Rust", "Rust", "Rust", "Rust", "The Web"])

    def test_sitemap_and_llms_have_the_pages(self):
        self.post("one", "Rust")
        built = self.build()
        for name in ("sitemap.xml", "llms.txt"):
            self.assertIn("https://example.com/blog/topics/rust.html", self.text(built, name))
        self.assertIn("[Rust](", self.text(built, "llms.txt"))

    def test_agents_get_a_copy(self):
        self.post("one", "Rust")
        built = self.build("--agent-ready")
        copy = self.text(built, "blog/topics/rust.md")
        self.assertIn("url: https://example.com/blog/topics/rust.html", copy)
        self.assertIn("- [one](/blog/one.html)", copy)
        self.assertEqual(copy.count("title:") + copy.count("Title:"), 1)
        self.assertIn('type="text/markdown" href="https://example.com/blog/topics/rust.md"',
                      self.text(built, "blog/topics/rust.html"))

    def test_a_site_in_another_encoding(self):
        self.settings(encoding="utf-16")
        for path in (self.root / "site/source").rglob("*.*"):
            path.write_text(path.read_text(encoding="utf-8"), encoding="utf-16")
        (self.root / "site/source/blog/one.md").write_text("Title: One\nTopics: Åäö\n\nText\n", encoding="utf-16")
        page = self.build()["blog/topics/åäö.html"].decode("utf-16")
        self.assertIn("<h1>Åäö</h1>", page)
        self.assertNotIn("\ufeff", page)


if __name__ == "__main__":
    unittest.main()
