# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import re
import unittest
import xml.etree.ElementTree as ElementTree
from urllib.parse import unquote, urlsplit

from scaffolded import Scaffolded

SITE = "https://example.com"


class OneAddress(Scaffolded):
    def setUp(self):
        super().setUp()
        self.settings(site={"breadcrumbs": True})
        self.page("blog/tagged.md", "Title: Tagged\nDate: 2026-05-01\nTopics: Rust\n\nText\n")
        self.page("docs/index.md", "Title: Docs\n\nText\n")
        self.page("docs/deep/page.md", "Title: Page\n\nText\n")

    def canonical(self, built):
        return {name: re.search(r'rel="canonical" href="([^"]+)"', self.text(built, name)).group(1)
                for name in built if name.endswith(".html")}

    def locations(self, built):
        return {element.text for element in ElementTree.fromstring(built["sitemap.xml"]).iter() if element.tag.endswith("loc")}

    def links(self, built):
        pages = {name: self.text(built, name) for name in built if name.endswith(".html")}
        return {(name, link) for name, page in pages.items() for link in re.findall(r'<a [^>]*href="(/[^"]*)"', page)}

    def assert_one_address(self, built):
        canonical = self.canonical(built)
        addresses = set(canonical.values())
        self.assertEqual(len(addresses), len(canonical))
        self.assertEqual(self.locations(built), addresses)
        self.assertIn(SITE + "/docs/", addresses)
        for name, address in canonical.items():
            page = self.text(built, name)
            self.assertIn('property="og:url" content="' + address + '"', page)
            for item in re.findall(r'"item": "([^"]+)"', page):
                self.assertIn(item, addresses)
        self.assertLessEqual({SITE + link for _, link in self.links(built) if not link.endswith(".xml")}, addresses)
        links = re.findall(r"\]\((" + SITE + r"[^)]*)\)", self.text(built, "llms.txt"))
        self.assertEqual(set(links), addresses)
        feed = ElementTree.fromstring(built["rss.xml"])
        self.assertLessEqual({item.findtext("link") for item in feed.iter("item")}, addresses)

    def test_everything_names_a_page_the_same_way(self):
        built = self.build()
        self.assert_one_address(built)
        self.assertEqual(self.canonical(built)["blog/index.html"], SITE + "/blog/")
        self.assertEqual(self.canonical(built)["index.html"], SITE + "/")

    def test_also_with_other_settings(self):
        self.settings(site={"blog_url": "/news/all"}, clean_urls=True)
        built = self.build()
        self.assert_one_address(built)
        self.assertEqual(self.canonical(built)["news/all/index.html"], SITE + "/news/all/")
        self.assertEqual(self.canonical(built)["news/all/tagged.html"], SITE + "/news/all/tagged")

    def test_the_blog_is_a_list_whatever_it_is_called(self):
        for url in ("/bl\u00f6gg", "news//all/", "/a.b", "~me"):
            for clean in (False, True):
                with self.subTest(url=url, clean=clean):
                    self.settings(site={"blog_url": url}, clean_urls=clean)
                    built = self.build()
                    lists = {name for name in built if name.endswith(".html") and "post-list" in self.text(built, name)}
                    self.assertEqual({name.split("/", 1)[1].removeprefix("all/") for name in lists},
                                     {"index.html", "topics/index.html", "topics/rust.html"})

    def test_no_link_is_redirected(self):
        built = self.build()
        for name, link in self.links(built):
            path = unquote(urlsplit(link).path).lstrip("/")
            self.assertIn(path + "index.html" if path == "" or path.endswith("/") else path, built, name + " -> " + link)

    def test_feed_readers_know_the_items_they_have_seen(self):
        guids = {item.findtext("guid") for item in ElementTree.fromstring(self.build()["rss.xml"]).iter("item")}
        self.assertIn(SITE + "/blog/index.html", guids)
        self.assertIn(SITE + "/blog/tagged.html", guids)

    def test_blog_url_is_as_written_in_templates_of_your_own(self):
        self.page("_templates/blog.j2", "{{ blog_url }}/x {{ page_url }}")
        self.assertEqual(self.text(self.build(), "blog/index.html"), "/blog/x /blog/")


if __name__ == "__main__":
    unittest.main()
