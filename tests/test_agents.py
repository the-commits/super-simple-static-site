# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import hashlib
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

SKILLS = ".well-known/agent-skills/"
SKILL = SKILLS + "read-site/SKILL.md"
CATALOG = ".well-known/ai-catalog.json"
SIGNALS = {"search": True, "ai-input": True, "ai-train": False}


class AgentReady(unittest.TestCase):
    """Builds a scaffolded site in a directory of its own."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.ssss("--scaffold")
        self.settings(site={"url": "https://example.com", "title": "It's: \"mine\""})

    def ssss(self, *args):
        return subprocess.run([sys.executable, "-m", "ssss", *args], cwd=self.root, capture_output=True, text=True)

    def settings(self, site=None, **top):
        path = self.root / "ssss.yml"
        settings = yaml.safe_load(path.read_text(encoding="utf-8")) | top
        settings["site"] |= site or {}
        path.write_text(yaml.safe_dump(settings), encoding="utf-8")

    def page(self, name, content):
        path = self.root / "site/source" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    def build(self, *args):
        result = self.ssss(*args)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        output = self.root / "site/build"
        return {path.relative_to(output).as_posix(): path.read_bytes() for path in output.rglob("*") if path.is_file()}

    def text(self, built, name):
        return built[name].decode("utf-8")


class Off(AgentReady):
    def test_is_off_until_someone_turns_it_on(self):
        self.settings(site={"content_signal": SIGNALS})
        built = self.build()
        self.assertEqual([name for name in built if name.endswith(".md") or name.startswith(".")], [])
        self.assertEqual(self.text(built, "robots.txt"),
                         "User-agent: *\nAllow: /\n\nSitemap: https://example.com/sitemap.xml")
        for name, content in built.items():
            for trace in (b"text/markdown", b"ai-catalog", b"Content-Signal", b"Agentmap", b".md)"):
                self.assertNotIn(trace, content, name)

    def test_a_setting_that_says_no_changes_nothing(self):
        expected = self.build()
        self.settings(agent_ready=False)
        self.assertEqual(self.build(), expected)

    def test_a_new_site_does_not_turn_it_on(self):
        self.assertNotIn("agent", (self.root / "ssss.yml").read_text(encoding="utf-8"))

    def test_turning_it_off_again_removes_everything(self):
        expected = self.build()
        self.assertNotEqual(self.build("--agent-ready"), expected)
        self.assertEqual(self.build(), expected)


class On(AgentReady):
    def test_the_flag_and_the_setting_do_the_same(self):
        by_flag = self.build("--agent-ready")
        self.settings(agent_ready=True)
        self.assertEqual(self.build(), by_flag)

    def test_only_adds_to_the_site(self):
        off, on = self.build(), self.build("--agent-ready")
        self.assertEqual(set(off) - set(on), set())
        self.assertEqual(sorted(set(on) - set(off)), sorted(
            [CATALOG, SKILLS + "index.json", SKILL, "blog/first-post.md", "blog/index.md", "index.md"]))

    def test_tells_that_it_is_beta(self):
        self.assertIn("beta", self.ssss("--agent-ready").stderr)
        self.assertNotIn("beta", self.ssss().stderr)
        self.assertRegex(self.ssss("--help").stdout, r"--agent-ready\s+\(beta\)")

    def test_every_page_has_a_markdown_copy(self):
        self.page("blog/_draft.md", "# Secret\n")
        self.page("blog/odd.md", "Title: Odd: \"one\"\nDescription: First\n    second\nDate: July 9, 2026\n\n"
                                 "# {{ site.title }}\n\n{% raw %}{{ kept }}{% endraw %}\n\nKey: value\n")
        built = self.build("--agent-ready")
        self.assertNotIn("blog/_draft.md", built)
        self.assertNotIn(b"Secret", b"".join(built.values()))
        _, matter, body = self.text(built, "blog/odd.md").split("---\n", 2)
        self.assertEqual(yaml.safe_load(matter), {"title": "Odd: \"one\"", "description": "First second",
                                                  "date": "2026-07-09", "url": "https://example.com/blog/odd.html"})
        self.assertEqual(body, "\n# It's: \"mine\"\n\n{{ kept }}\n\nKey: value\n")
        self.assertIn("- [Hello, World\\!](/blog/first-post.html)", self.text(built, "blog/index.md"))

    def test_front_matter_never_ends_up_in_the_body(self):
        self.page("tab.md",
                  "Title: Foo\nDescription: First\n\tsecond\nDate: 2026-01-02\nNote: internal\n\n# Body\n\n\tcode\n")
        self.page("yaml.md", "---\nTitle: Foo\nUrl: https://elsewhere.example\nNote: internal\n---\n# Body\n")
        built = self.build("--agent-ready")
        for name, expected in (("tab.md", "\n# Body\n\n\tcode\n"), ("yaml.md", "\n# Body\n")):
            _, matter, body = self.text(built, name).split("---\n", 2)
            self.assertNotIn("internal", matter)
            self.assertIn("url: https://example.com/" + name.replace(".md", ".html") + "\n", matter)
            self.assertEqual(body, expected)

    def test_a_file_of_the_site_is_never_replaced_by_a_copy(self):
        self.settings(data=r".*\.txt|(blog/)?index\.md|blog/.*\.md")
        self.page("notes.txt", "# The page\n")
        self.page("notes.md", "Written by hand")
        built = self.build("--agent-ready")
        self.assertEqual(built["notes.md"], b"Written by hand")
        self.assertNotIn("text/markdown", self.text(built, "notes.html"))
        self.assertIn("https://example.com/notes.html", self.text(built, "llms.txt"))

    def test_pages_without_seo_tags_link_to_the_copies_too(self):
        (self.root / "site/source/_templates/base.html").unlink()
        self.ssss("--scaffold", "--no-seo")
        page = self.text(self.build("--agent-ready"), "index.html")
        self.assertNotIn("og:title", page)
        self.assertIn('type="text/markdown" href="https://example.com/index.md"', page)

    def test_a_page_without_front_matter_uses_the_site(self):
        self.page("plain.md", "# Plain\n")
        _, matter, body = self.text(self.build("--agent-ready"), "plain.md").split("---\n", 2)
        self.assertEqual(yaml.safe_load(matter), {"title": "It's: \"mine\"", "description": "Site Description",
                                                  "url": "https://example.com/plain.html"})
        self.assertEqual(body, "\n# Plain\n")

    def test_pages_and_llms_txt_link_to_the_copies(self):
        self.settings(site={"blog_url": "/articles"})
        self.page("extra.html", "<h1>Not from Markdown</h1>")
        built = self.build("--agent-ready")
        linked = re.findall(r'<link rel="alternate" type="text/markdown" href="https://example.com/([^"]*)">',
                            "".join(self.text(built, name) for name in sorted(built) if name.endswith(".html")))
        self.assertEqual(linked, ["articles/first-post.md", "articles/index.md", "index.md"])
        self.assertIn('<link rel="ai-catalog" href="https://example.com/' + CATALOG + '">', self.text(built, "index.html"))
        links = re.findall(r"\]\(https://example.com/([^)]*)\)", self.text(built, "llms.txt"))
        self.assertEqual(sorted(links), ["articles/first-post.md", "articles/index.md", "extra.html", "index.md"])
        for name in links + linked:
            self.assertIn(name, built)

    def test_links_to_names_with_spaces_and_letters_are_encoded(self):
        self.page("två ord.md", "Title: 2026\n\n# Två ord\n")
        self.settings(site={"title": 2026})
        built = self.build("--agent-ready")
        self.assertIn("två ord.md", built)
        for name in ("llms.txt", "två ord.html"):
            self.assertIn("https://example.com/tv%C3%A5%20ord.md", self.text(built, name), name)
        self.assertIn("url: https://example.com/tv%C3%A5%20ord.html\n", self.text(built, "två ord.md"))

    def test_the_skill_index_matches_the_skill(self):
        built = self.build("--agent-ready")
        index = json.loads(built[SKILLS + "index.json"])
        self.assertEqual(index["$schema"], "https://schemas.agentskills.io/discovery/0.2.0/schema.json")
        [skill] = index["skills"]
        _, matter, body = self.text(built, SKILL).split("---\n", 2)
        self.assertEqual(yaml.safe_load(matter), {"name": skill["name"], "description": skill["description"]})
        self.assertEqual((skill["name"], skill["type"], skill["url"]),
                         ("read-site", "skill-md", "https://example.com/" + SKILL))
        self.assertEqual(skill["digest"], "sha256:" + hashlib.sha256(built[SKILL]).hexdigest())
        for file in ("llms.txt", "sitemap.xml", "rss.xml"):
            self.assertIn("https://example.com/" + file, body)

    def test_the_skill_only_mentions_files_the_site_has(self):
        skill = self.text(self.build("--agent-ready", "--no-llm", "--no-feed", "--no-sitemap"), SKILL)
        for file in ("llms.txt", "sitemap.xml", "rss.xml"):
            self.assertNotIn(file, skill)

    def test_the_skill_has_a_start_page_only_when_the_site_has(self):
        self.assertIn("https://example.com/index.md", self.text(self.build("--agent-ready"), SKILL))
        (self.root / "site/source/index.md").unlink()
        self.page("index.html", "<h1>Hello</h1>")
        self.assertNotIn("index.md", self.text(self.build("--agent-ready"), SKILL))

    def test_a_title_with_a_line_break_stays_on_one_line(self):
        self.settings(site={"title": "My\nsite"})
        self.assertIn("# Read My site\n", self.text(self.build("--agent-ready"), SKILL))

    def test_the_catalog_points_to_the_skill(self):
        built = self.build("--agent-ready")
        catalog = json.loads(built[CATALOG])
        [entry] = catalog["entries"]
        self.assertEqual(entry["identifier"], "urn:air:example.com:read-site:skill")
        self.assertEqual((entry["type"], entry["url"]), ("application/agent-skills+md", "https://example.com/" + SKILL))
        self.assertEqual(catalog["host"], {"displayName": "It's: \"mine\"", "identifier": "example.com"})

    def test_an_address_that_ends_with_a_slash_works_too(self):
        expected = self.build("--agent-ready")
        self.settings(site={"url": "https://example.com/"})
        built = self.build("--agent-ready")
        for name in (CATALOG, SKILL, "index.md", "index.html", "robots.txt", "llms.txt"):
            self.assertEqual(built[name], expected[name], name)

    def test_needs_the_address_of_the_site(self):
        expected = self.build()
        for wrong in ("example.com", "", None, "ftp://example.com", "https://", "http://[::1"):
            self.settings(site={"url": wrong})
            result = self.ssss("--agent-ready")
            self.assertEqual((result.returncode, "Traceback" in result.stderr), (1, False), wrong)
            self.assertIn("full address", result.stdout)
            self.assertTrue((self.root / "site/build/index.html").exists(), "the old build is kept")
        self.settings(site={"url": "https://example.com"})
        self.assertEqual(self.build(), expected)


class Signals(AgentReady):
    def robots(self):
        return self.text(self.build("--agent-ready"), "robots.txt")

    def test_are_never_guessed(self):
        robots = self.robots()
        self.assertNotIn("Content-Signal", robots)
        self.assertIn("Agentmap: https://example.com/" + CATALOG, robots)

    def test_say_what_the_owner_chose(self):
        self.settings(site={"content_signal": SIGNALS})
        self.assertIn("User-agent: *\nContent-Signal: search=yes, ai-input=yes, ai-train=no\nAllow: /\n", self.robots())

    def test_refuse_what_they_do_not_know(self):
        for wrong in ({"ai-everything": True}, {"search": "maybe"}, "yes"):
            self.settings(site={"content_signal": wrong})
            result = self.ssss("--agent-ready")
            self.assertEqual(result.returncode, 1, wrong)
            self.assertIn("content_signal", result.stdout)
