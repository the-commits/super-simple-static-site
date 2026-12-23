# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import tempfile
import unittest
from pathlib import Path

from ssss.render.contract import Engine, Route, Rule, Specification, Value
from ssss.render.engine import JinjaEngine
from ssss.render.page import find_template
from ssss.render.route import BlogRoute
from ssss.render.rule import CopyRule, MarkdownRule, PlainRule
from ssss.render.site import Site
from ssss.render.specification import Binary, Matching, Visible
from ssss.render.value import CleanPageUrl, MarkdownUrl, Name, OutputName, PageUrl, Url

NAME_THAT_IS_NOT_UTF_8 = "caf\udce9.md"


class Held(Value):
    def __init__(self, held):
        super().__init__()
        self.__held = held

    def value(self):
        return self.__held


class OtherHeld(Held):
    pass


class Contract(unittest.TestCase):
    def test_interfaces_must_be_implemented_by_subclass(self):
        calls = (
            lambda: Value().value(),
            lambda: Specification().is_satisfied_by("index.md"),
            lambda: Rule().is_satisfied_by("index.md"),
            lambda: Rule().render(None, None),
            lambda: Rule().output("index.md"),
            lambda: Rule().meta("index.md", "utf-8"),
            lambda: Route().published("index.md"),
            lambda: Route().source("index.md"),
            lambda: Route().page_url("index.md"),
            lambda: Engine().names(),
            lambda: Engine().get("index.md"),
            lambda: Engine().parse("text"),
        )
        for call in calls:
            with self.assertRaises(NotImplementedError):
                call()

    def test_rule_is_a_specification(self):
        self.assertIsInstance(Rule(), Specification)

    def test_values_are_equal_by_type_and_what_they_hold(self):
        self.assertEqual(Held("a"), Held("a"))
        self.assertEqual(len({Held("a"), Held("a"), Held("b")}), 2)
        self.assertNotEqual(Held("a"), Held("b"))
        self.assertNotEqual(Held("a"), OtherHeld("a"))
        self.assertNotEqual(Held("a"), "a")

    def test_value_as_text(self):
        self.assertEqual(str(Held("a")), "a")


class Values(unittest.TestCase):
    def test_name_is_a_posix_path(self):
        self.assertEqual(Name(Path("blog") / "post.md").value(), "blog/post.md")
        self.assertEqual(Name("blog/post.md"), Name(Path("blog/post.md")))

    def test_output_name_has_the_output_extension(self):
        self.assertEqual(OutputName("blog/post.md").value(), "blog/post.html")
        self.assertEqual(OutputName("v1.2.md").value(), "v1.2.html")

    def test_url_is_the_rooted_output_name(self):
        self.assertEqual(Url("blog/post.md").value(), "/blog/post.html")
        self.assertEqual(Url("index.md").value(), "/index.html")

    def test_page_url_is_the_file_or_the_directory_of_an_index(self):
        for name, url in (("blog/post.md", "/blog/post.html"), ("blog/index.md", "/blog"), ("index.md", "/"),
                          ("reindex.md", "/reindex.html"), ("v1.2.md", "/v1.2.html")):
            self.assertEqual(PageUrl(name).value(), url)

    def test_clean_page_url_has_no_extension(self):
        for name, url in (("blog/post.md", "/blog/post"), ("blog/index.md", "/blog"), ("index.md", "/"),
                          ("reindex.md", "/reindex"), ("v1.2.md", "/v1.2")):
            self.assertEqual(CleanPageUrl(name).value(), url)

    def test_addresses_are_encoded(self):
        for name, address in (("blog/what?.md", "/blog/what%3F"), ("c#1.md", "/c%231"), ("100%.md", "/100%25"),
                              ("å b.md", "/%C3%A5%20b"), ('R&D "x".md', "/R%26D%20%22x%22"),
                              (NAME_THAT_IS_NOT_UTF_8, "/caf%E9")):
            self.assertEqual(Url(name).value(), address + ".html")
            self.assertEqual(PageUrl(name).value(), address + ".html")
            self.assertEqual(CleanPageUrl(name).value(), address)
            self.assertEqual(MarkdownUrl(name).value(), address + ".md")


class Specifications(unittest.TestCase):
    def test_visible_refuses_partial_and_hidden_parts(self):
        for name in ("_draft.md", ".secret.md", "_parts/part.md", "blog/_draft.md", "a/.b/page.md"):
            self.assertFalse(Visible().is_satisfied_by(name), name)
        for name in ("index.md", "blog/my_post.md", "static/css/blades.min.css"):
            self.assertTrue(Visible().is_satisfied_by(name), name)

    def test_matching_matches_from_the_start_of_the_name(self):
        self.assertTrue(Matching(r"blog/.*\.md").is_satisfied_by("blog/post.md"))
        self.assertTrue(Matching(r".*\.md").is_satisfied_by("post.md.txt"))
        self.assertFalse(Matching(r"post\.md").is_satisfied_by("blog/post.md"))


class SourceDirectory(unittest.TestCase):
    """A real source directory, removed after each test."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.source = self.root / "source"
        self.write("index.md", "# Home\n")

    def write(self, name, text):
        path = self.source / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


class Engines(SourceDirectory):
    def test_engine_without_source_has_no_names(self):
        self.assertEqual(JinjaEngine().names(), [])

    def test_names_are_sorted_and_relative_to_the_source(self):
        self.write("blog/post.md", "")
        self.write("_templates/base.html", "")
        self.assertEqual(JinjaEngine(str(self.source)).names(), ["_templates/base.html", "blog/post.md", "index.md"])

    def test_names_follow_links_only_when_asked(self):
        (self.root / "linked").mkdir()
        (self.root / "linked" / "page.md").write_text("")
        (self.source / "link").symlink_to(self.root / "linked")
        self.assertIn("link/page.md", JinjaEngine(str(self.source)).names())
        self.assertNotIn("link/page.md", JinjaEngine(str(self.source), followlinks=False).names())

    def test_get_knows_the_name_and_the_file(self):
        template = JinjaEngine(str(self.source)).get("index.md")
        self.assertEqual(template.name, "index.md")
        self.assertEqual(template.filename, str(self.source / "index.md"))
        self.assertEqual(template.render(), "# Home")

    def test_get_names_the_file_it_cannot_decode(self):
        (self.source / "image.png").write_bytes(b"\x89PNG\xff")
        with self.assertRaises(UnicodeError) as raised:
            JinjaEngine(str(self.source)).get("image.png")
        self.assertIn("Unable to decode image.png: ", str(raised.exception))

    def test_get_uses_the_encoding(self):
        (self.source / "latin.txt").write_bytes("å".encode("latin-1"))
        self.assertEqual(JinjaEngine(str(self.source), encoding="latin-1").get("latin.txt").render(), "å")

    def test_parse_uses_filters_and_variables(self):
        engine = JinjaEngine(filters={"loud": str.upper}, variables={"title": "home"})
        self.assertEqual(engine.parse("{{ title | loud }}").render(), "HOME")

    def test_parse_escapes_only_when_asked(self):
        self.assertEqual(JinjaEngine().parse("{{ '<a>' }}").render(), "<a>")
        self.assertEqual(JinjaEngine(autoescape=True).parse("{{ text }}").render(text="<a>"), "&lt;a&gt;")


class SiteDirectory(SourceDirectory):
    """A source directory with a default layout, and the site built from it."""

    def setUp(self):
        super().setUp()
        self.build = self.root / "build"
        self.write("_templates/default.j2", "Default {{ page_url }}: {{ content }}")

    def site(self, rules=(), encoding="utf-8", route=BlogRoute(), followlinks=True):
        config = {"searchpath": str(self.source), "outpath": str(self.build), "encoding": encoding, "rules": rules,
                  "env_globals": {"title": "Home"}, "route": route, "agent_ready": False}
        return Site(config, JinjaEngine(str(self.source), followlinks=followlinks, variables=config["env_globals"]))

    def built(self, name):
        return (self.build / name).read_text(encoding="utf-8")


class Rules(SiteDirectory):
    def render(self, rule, name):
        rule.render(self.site(), name)

    def test_markdown_rule_accepts_names_matching_its_pattern(self):
        rule = MarkdownRule(r".*\.md")
        self.assertIsInstance(rule, Rule)
        self.assertTrue(rule.is_satisfied_by("blog/post.md"))
        self.assertFalse(rule.is_satisfied_by("style.css"))

    def test_markdown_rule_puts_the_page_in_the_default_layout(self):
        self.write("blog/index.md", "# Blog\n")
        with self.assertLogs("ssss", "INFO") as logged:
            self.render(MarkdownRule(r".*\.md"), "blog/index.md")
        self.assertEqual(self.built("blog/index.html"), "Default /blog: <h1>Blog</h1>")
        self.assertIn("No template found for blog/index.md", logged.records[0].getMessage())

    def test_markdown_rule_prefers_the_layout_of_the_page_or_directory(self):
        self.write("blog/post.md", "# Post\n")
        self.write("_templates/__index.j2", "Index: {{ content }}")
        self.write("_templates/blog.j2", "Blog: {{ content }}")
        with self.assertNoLogs("ssss", "INFO"):
            self.render(MarkdownRule(r".*\.md"), "index.md")
            self.render(MarkdownRule(r".*\.md"), "blog/post.md")
        self.assertEqual(self.built("index.html"), "Index: <h1>Home</h1>")
        self.assertEqual(self.built("blog/post.html"), "Blog: <h1>Post</h1>")

    def test_markdown_rule_passes_its_pattern_to_listings(self):
        self.write("blog/a.md", "# A\n")
        self.write("blog/b.md", "# B\n")
        self.write("index.md", "{% for post in posts('blog') %}{{ post.title }}{% endfor %}\n")
        self.render(MarkdownRule(r"(index|blog/a)\.md"), "index.md")
        self.assertEqual(self.built("index.html"), "Default /: <p>A</p>")

    def test_markdown_rule_gives_site_variables_to_content_unless_frontmatter_has_them(self):
        self.write("a.md", "{{ title }}\n")
        self.write("b.md", "Title: Mine\n\n{{ title }}\n")
        for name in ("a.md", "b.md"):
            self.render(MarkdownRule(r".*\.md"), name)
        self.assertEqual(self.built("a.html"), "Default /a.html: <p>Home</p>")
        self.assertEqual(self.built("b.html"), "Default /b.html: <p>Mine</p>")

    def test_markdown_rule_accepts_any_frontmatter_key(self):
        self.write("_templates/default.j2", "{{ site }} {{ data }} {{ template }} {{ content }}")
        self.write("index.md", "Site: a\nData: b\nTemplate: c\nSelf: d\nContext: e\n\nText\n")
        self.render(MarkdownRule(r".*\.md"), "index.md")
        self.assertEqual(self.built("index.html"), "a b c <p>Text</p>")

    def test_plain_rule_renders_any_file_as_itself(self):
        self.write("static/style.css", "/* {{ title }} */\n")
        self.assertIsInstance(PlainRule(), Rule)
        self.assertTrue(PlainRule().is_satisfied_by("static/style.css"))
        self.render(PlainRule(), "static/style.css")
        self.assertEqual(self.built("static/style.css"), "/* Home */")


class Sites(SiteDirectory):
    def test_site_renders_visible_files_in_order_with_the_first_matching_rule(self):
        for name in ("style.css", "blog/post.md", "_draft.md", ".secret.md"):
            self.write(name, "")
        rendered = []

        class Recording(MarkdownRule):
            def render(self, site, name):
                rendered.append(name)

        self.site(rules=[Recording(r".*\.md"), MarkdownRule(r".*")]).render()
        self.assertEqual(rendered, ["blog/post.md", "index.md"])
        self.assertTrue((self.build / "style.html").exists())

    def test_site_renders_files_without_a_rule_as_themselves(self):
        self.write("style.css", "/* {{ title }} */")
        self.site().render()
        self.assertEqual(self.built("style.css"), "/* Home */")
        self.assertEqual(self.built("index.md"), "# Home")
        self.assertFalse((self.build / "_templates").exists())

    def test_site_logs_each_file_it_renders(self):
        with self.assertLogs("ssss.render.site", "INFO") as logs:
            self.site().render()
        self.assertEqual([record.getMessage() for record in logs.records], ["Rendering index.md..."])

    def test_site_writes_in_its_encoding(self):
        self.write("a/b/page.txt", "å")
        site = self.site(encoding="latin-1")
        site.write(Name("c/d/page.txt"), site.get_template("a/b/page.txt"), {})
        self.assertEqual((self.build / "c" / "d" / "page.txt").read_bytes(), "å".encode("latin-1"))


class Layouts(SiteDirectory):
    def layout(self, name):
        site = self.site()
        return find_template(site, site.get_template(name))

    def test_page_without_a_layout_gets_the_default(self):
        self.assertEqual(self.layout("index.md"), "_templates/default.j2")

    def test_page_gets_its_own_layout(self):
        self.write("_templates/__index.j2", "")
        self.assertEqual(self.layout("index.md"), "_templates/__index.j2")

    def test_page_in_a_directory_prefers_its_own_layout(self):
        self.write("_templates/blog.j2", "")
        self.write("_templates/blog/__index.j2", "")
        self.write("blog/index.md", "")
        self.write("blog/post.md", "")
        self.assertEqual(self.layout("blog/index.md"), "_templates/blog/__index.j2")
        self.assertEqual(self.layout("blog/post.md"), "_templates/blog.j2")

    def test_page_in_a_nested_directory_gets_its_own_layout(self):
        self.write("_templates/docs/guide/__start.j2", "")
        self.write("docs/guide/start.md", "")
        self.assertEqual(self.layout("docs/guide/start.md"), "_templates/docs/guide/__start.j2")

    def test_page_gets_the_layout_of_its_directory(self):
        self.write("_templates/blog.j2", "")
        self.write("blog/post.md", "")
        self.assertEqual(self.layout("blog/post.md"), "_templates/blog.j2")


class Routes(SiteDirectory):
    def test_blog_is_published_where_it_lies_by_default(self):
        self.assertIsInstance(BlogRoute(), Route)
        self.assertEqual(BlogRoute().url(), "/blog")
        self.assertEqual(BlogRoute().published("blog/post.md"), "blog/post.md")

    def test_blog_is_published_under_its_url_and_found_again(self):
        route = BlogRoute("/news/articles")
        for name, published in (("blog/post.md", "news/articles/post.md"), ("blog/2026/a.md", "news/articles/2026/a.md"),
                                ("blog.md", "blog.md"), ("docs/blog/a.md", "docs/blog/a.md"), ("index.md", "index.md")):
            self.assertEqual(route.published(name), published)
            self.assertEqual(route.source(published), name)

    def test_blog_url_is_normalised(self):
        for url in ("articles", "/articles", "/articles/", "//articles//"):
            self.assertEqual(BlogRoute(url).url(), "/articles", url)
        self.assertEqual(BlogRoute(2026).url(), "/2026")

    def test_blog_url_must_be_a_path_below_the_site_root(self):
        for url in ("/", "../blog", "/a/../b", "https://example.com/blog", "/blog?page=1", "/my blog"):
            with self.assertRaises(ValueError) as raised:
                BlogRoute(url)
            self.assertIn("blog_url must be a path like /blog: " + url, str(raised.exception))

    def test_page_urls_are_clean_only_when_asked(self):
        self.assertEqual(BlogRoute().page_url("blog/post.md"), "/blog/post.html")
        self.assertEqual(BlogRoute(clean_urls=True).page_url("blog/post.md"), "/blog/post")

    def test_rules_and_listings_use_the_route(self):
        self.write("blog/index.md", "{% for post in posts('blog') %}{{ post.url }} {{ post.page_url }}{% endfor %}\n")
        self.write("blog/post.md", "# Post\n")
        self.write("blog/style.css", "a {}")
        self.write("_templates/blog.j2", "Blog {{ page_url }}: {{ content }}")
        self.site(rules=[MarkdownRule(r".*\.md")], route=BlogRoute("/articles")).render()
        self.assertEqual(self.built("articles/index.html"), "Blog /articles: <p>/articles/post.html /articles/post.html</p>")
        self.assertEqual(self.built("articles/post.html"), "Blog /articles/post.html: <h1>Post</h1>")
        self.assertEqual(self.built("articles/style.css"), "a {}")
        self.assertFalse((self.build / "blog").exists())


class LinkedListing(SiteDirectory):
    def listed(self, followlinks):
        self.site(rules=[MarkdownRule(r".*\.md")], followlinks=followlinks).render()
        return self.built("index.html"), (self.build / "link" / "page.html").exists()

    def test_posts_lists_a_linked_directory_only_when_it_is_built(self):
        (self.root / "linked").mkdir()
        (self.root / "linked" / "page.md").write_text("# Linked\n", encoding="utf-8")
        (self.source / "link").symlink_to(self.root / "linked")
        self.write("index.md", "{% for post in posts('link') %}{{ post.url }}{% endfor %}\n")

        text, built = self.listed(followlinks=True)
        self.assertTrue(built)
        self.assertIn("/link/page.html", text)

        (self.build / "link" / "page.html").unlink()
        text, built = self.listed(followlinks=False)
        self.assertFalse(built)
        self.assertNotIn("/link/page.html", text)


class BinaryFiles(SiteDirectory):
    PNG = b"\x89PNG\r\n\x1a\n\x00\x00{{ not a template }}\n"

    def setUp(self):
        super().setUp()
        (self.source / "static").mkdir()
        (self.source / "static" / "icon.png").write_bytes(self.PNG)

    def test_binary_is_a_file_with_a_nul_byte(self):
        self.write("å.txt", "å\n")
        binary = Binary(str(self.source), "utf-8")
        self.assertTrue(binary.is_satisfied_by("static/icon.png"))
        self.assertFalse(binary.is_satisfied_by("å.txt"))

    def test_nothing_is_binary_when_the_encoding_writes_nul_bytes(self):
        (self.source / "wide.txt").write_bytes("text".encode("utf-16"))
        self.assertFalse(Binary(str(self.source), "utf-16").is_satisfied_by("wide.txt"))

    def test_copy_rule_copies_binary_files_unchanged(self):
        rule = CopyRule(str(self.source), "utf-8")
        self.assertIsInstance(rule, Rule)
        self.assertFalse(rule.is_satisfied_by("index.md"))
        rule.render(self.site(), "static/icon.png")
        self.assertEqual((self.build / "static" / "icon.png").read_bytes(), self.PNG)

    def test_site_copies_binary_files_to_where_they_are_published(self):
        (self.source / "blog").mkdir()
        (self.source / "blog" / "photo.jpg").write_bytes(self.PNG)
        self.site(route=BlogRoute("/articles")).render()
        self.assertEqual((self.build / "static" / "icon.png").read_bytes(), self.PNG)
        self.assertEqual((self.build / "articles" / "photo.jpg").read_bytes(), self.PNG)


if __name__ == "__main__":
    unittest.main()
