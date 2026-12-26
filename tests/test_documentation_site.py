# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import doctest
import re
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from website import docstrings, documents, links  # noqa: E402
from website.docstrings import as_markdown  # noqa: E402
from website.documents import page_of  # noqa: E402
from website.links import broken_links, in_directory, with_anchors  # noqa: E402
from website.reference import reference_of  # noqa: E402

REPOSITORY = "https://github.com/someone/thing"
DOCSTRING = """Find a file named ``x``.

It *may* be missing.

Args:
    path: Where to look. ``None`` is
        the current directory.
    *names: What it can be called.

Returns:
    The file, or None.

Raises:
    OSError: If it can't be read.

Example:
    >>> find("/")
    'x'
"""
MODULE = '''"""Finds files.

In two ways.
"""


def find(path, *names) -> str:
    """Find one."""


def _hidden():
    """Not shown."""


class Finder(dict):
    """Finds many."""

    def __init__(self, path):
        """Take a path.

        Args:
            path: Where to look.
        """

    def all(self):
        """Find all."""

    @property
    def count(self) -> int:
        """How many were found."""

    @staticmethod
    def pick(selfish, last=1):
        """Pick one."""

    async def later(self):
        """Find one later."""
'''


class Docstrings(unittest.TestCase):
    def test_each_part_gets_its_form(self):
        self.assertEqual(as_markdown(DOCSTRING), """Find a file named `x`.

It *may* be missing.

| Argument | What it is |
|---|---|
| `path` | Where to look. `None` is the current directory. |
| `*names` | What it can be called. |

**Returns:** The file, or None.

| Raises | When |
|---|---|
| `OSError` | If it can't be read. |

```python
>>> find("/")
'x'
```""")

    def test_a_line_between_columns_is_kept(self):
        self.assertIn(r"| `a` | One \| two. |", as_markdown("Do it.\n\nArgs:\n    a: One | two."))

    def test_the_name_of_an_error_can_have_dots(self):
        text = as_markdown("Do it.\n\nRaises:\n    a.b.Lost: If one.\n    OSError: If two.\n    c.Wrong:\n        If three.")
        for row in ("| `a.b.Lost` | If one. |", "| `OSError` | If two. |", "| `c.Wrong` | If three. |"):
            self.assertIn(row, text)

    def test_nothing_disappears_from_a_table(self):
        for lines in ("Only words.", "a: One.\n    b, c: Two."):
            self.assertRaisesRegex(ValueError, "Only words|b, c", as_markdown, "Do it.\n\nArgs:\n    " + lines)

    def test_the_examples_of_the_scripts_are_true(self):
        for module in (docstrings, documents, links):
            self.assertEqual(doctest.testmod(module).failed, 0)

    def test_no_section_is_forgotten(self):
        code = "\n".join(path.read_text(encoding="utf-8") for path in (ROOT / "ssss").rglob("*.py"))
        for section in set(re.findall(r"^ *([A-Z][a-z]+):$", code, re.MULTILINE)):
            self.assertNotIn(section + ":\n", as_markdown("Do it.\n\n" + section + ":\n    a: One."))

    def test_one_line_is_enough(self):
        self.assertEqual(as_markdown("Do it."), "Do it.")


class Reference(unittest.TestCase):
    def test_what_is_public_is_shown_with_its_source(self):
        text = reference_of("ssss.find", MODULE, REPOSITORY + "/find.py")
        for expected in ("Title: ssss.find\nDescription: Finds files.\n", "In two ways.", "## `find`",
                         "def find(path, *names) -> str", "class Finder(dict)\n\nFinder(path)", "### `all`",
                         REPOSITORY + "/find.py#L7", "| `path` | Where to look. |"):
            self.assertIn(expected, text)
        self.assertNotIn("hidden", text)

    def test_what_is_decorated_is_shown_as_it_is_used(self):
        text = reference_of("ssss.find", MODULE, REPOSITORY)
        for expected in ("@property\ndef count() -> int", "@staticmethod\ndef pick(selfish, last=1)", "async def later()"):
            self.assertIn(expected, text)

    def test_the_description_is_plain_text(self):
        self.assertIn("\nDescription: Finds x.\n", reference_of("find", '"""Finds ``x``."""', REPOSITORY))


class Documents(unittest.TestCase):
    def test_links_between_documents_lead_to_pages(self):
        text = page_of("badge\n# The name\n\nFirst sentence. Second.\n\n[a](dates.md#x) [b](../CONTRIBUTING.md) "
                       "[c](" + REPOSITORY + "/blob/main/docs/topics.md) {{ code }}\n", REPOSITORY)
        for expected in ("Title: The name\nDescription: First sentence\n", "[a](/docs/dates.html#x)", "[c](/docs/topics.html)",
                         "[b](" + REPOSITORY + "/blob/main/CONTRIBUTING.md)", "{{ '{{' }} code }}"):
            self.assertIn(expected, text)
        self.assertNotIn("badge", text)

    def test_code_is_shown_as_it_is_written(self):
        text = page_of("# A {{ b }}\n\nUse {{ c }} now. Two.\n\n```\n[a](a.md)\n```\n\n`[b](../b)` [`c`](c.md)\n", REPOSITORY)
        self.assertIn("Title: A {{ b }}\nDescription: Use {{ c }} now\n", text)
        self.assertIn("[a](a.md)\n```\n\n`[b](../b)` [`c`](/docs/c.html)", text)

    def test_a_document_needs_a_heading(self):
        self.assertRaisesRegex(ValueError, "heading", page_of, "Text", REPOSITORY)


class Links(unittest.TestCase):
    def test_headings_get_anchors_as_on_github(self):
        self.assertEqual(with_anchors("<h2>A <code>b</code>!</h2><h2>A b</h2>"),
                         '<h2 id="a-b">A <code>b</code>!</h2><h2 id="a-b-1">A b</h2>')

    def test_no_two_headings_have_the_same_anchor(self):
        ids = re.findall('id="(.*?)"', with_anchors("<h2>A</h2><h2>A</h2><h2>A 1</h2><h2>A</h2>"))
        self.assertEqual(ids, ["a", "a-1", "a-1-1", "a-2"])

    def test_the_site_can_be_in_a_directory(self):
        self.assertEqual(in_directory('<a href="/a">/b</a><img src="//x.se/c">', "/thing"),
                         '<a href="/thing/a">/b</a><img src="//x.se/c">')

    def test_broken_links_are_found(self):
        with tempfile.TemporaryDirectory() as root:
            Path(root, "index.html").write_text('<a href="/t/">1</a><a href="/t/b.html#x">2</a><a href="/t/b.html#y">3</a>'
                                                '<a href="/t/c.html">4</a><a href="/other">5</a><a href="https://y.se">6</a>')
            Path(root, "b.html").write_text('<h2 id="x">X</h2>')
            self.assertEqual(broken_links(root, "https://x.se/t"),
                             ["index.html: /t/b.html#y", "index.html: /t/c.html", "index.html: /other"])


class Address(unittest.TestCase):
    def test_pypi_leads_to_the_site(self):
        project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["tool"]["poetry"]
        site = yaml.safe_load((ROOT / "website/ssss.yml").read_text(encoding="utf-8"))["site"]
        self.assertEqual((project["documentation"], project["repository"]), (site["url"], site["repository"]))


class WholeSite(unittest.TestCase):
    def build(self, *arguments):
        script = str(ROOT / "scripts/build-project-site")
        return subprocess.run([sys.executable, script, *arguments], capture_output=True, text=True)

    def test_it_is_built_twice_from_the_repository(self):
        with tempfile.TemporaryDirectory() as root:
            out = Path(root, "site")
            for _ in range(2):
                result = self.build("--out", str(out))
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            built = {path.relative_to(out).as_posix() for path in out.rglob("*.html")}
            documents = {"docs/" + path.stem + ".html" for path in (ROOT / "docs").glob("*.md")}
            self.assertLessEqual({"index.html", "docs/index.html", "reference/index.html", "reference/ssss.render.route.html"}
                                 | documents, built)
            start = (out / "index.html").read_text(encoding="utf-8")
            self.assertIn("Super Simple Static Site", start)
            self.assertNotIn("rss.xml", start)
            self.assertFalse((out / "rss.xml").exists())
            for page in ("docs/index.html", "docs/pages.html"):
                text = (out / page).read_text(encoding="utf-8")
                links = [name for name in documents if '/' + name + '"' in text.split("<main")[1]]
                self.assertEqual(sorted(links), sorted(documents), page)
            text = (out / "reference/ssss.render.route.html").read_text(encoding="utf-8")
            menu = text.split("<aside>")[1].split("</aside>")[0]
            modules = {path.name for path in (out / "reference").glob("ssss*.html")}
            self.assertEqual(sorted(re.findall(r'href="[^"]*/reference/([^"]+)"', menu)), sorted(modules))
            self.assertEqual(re.findall(r"<strong>(.*?)</strong>", menu),
                             ["ssss", "ssss.common", "ssss.common.application", "ssss.common.fs", "ssss.common.io",
                              "ssss.common.md", "ssss.configuration", "ssss.generate", "ssss.plugins", "ssss.render",
                              "ssss.serve"])
            self.assertIn('ssss.render.route.html" aria-current="page">route</a>', menu)
            self.assertNotIn("<aside>", (out / "reference/index.html").read_text(encoding="utf-8"))

    def test_a_mistake_is_told(self):
        with tempfile.TemporaryDirectory() as root:
            result = self.build("--project", root, "--out", root + "/site")
        self.assertEqual(result.returncode, 1)
        self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
