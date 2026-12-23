# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).parent.parent
SCRIPT = ROOT / "scripts" / "lower-css"


class LowerCss(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.source = self.root / "new.css"
        self.target = self.root / "out" / "old.css"
        self.browsers = self.root / "browsers"
        self.source.write_text("/*! Banner */\n:root { color-scheme: light dark; color: light-dark(#fff, #000) }\n"
                               ".a { & .b { color: red } }\n@media (width >= 576px) { p { margin: 0 } }\n", encoding="utf-8")
        self.browsers.write_text("# The oldest ones\nfirefox 115\n\nsafari 15.6 # a phone\n", encoding="utf-8")

    def run_script(self, *extra):
        return subprocess.run(
            [sys.executable, str(SCRIPT), "--in", str(self.source), "--out", str(self.target),
             "--browsers-file", str(self.browsers), *extra],
            capture_output=True, text=True,
        )

    def test_rewrites_what_the_browsers_do_not_understand(self):
        result = self.run_script()
        self.assertEqual(result.returncode, 0, result.stderr)
        css = self.target.read_text(encoding="utf-8")
        for new in ("light-dark(", "&", "width>=", "width >="):
            self.assertNotIn(new, css)
        self.assertIn(".a .b{color:red}", css)
        self.assertIn("(min-width:576px)", css)

    def test_keeps_the_banner_and_tells_that_the_file_is_changed(self):
        self.run_script()
        css = self.target.read_text(encoding="utf-8")
        self.assertIn("/*! Banner */", css)
        self.assertTrue(css.startswith("/*! Rewritten for firefox 115, safari 15.6 */\n"), css[:80])

    def test_changes_nothing_for_browsers_that_understand_it(self):
        self.browsers.write_text("firefox 128\n", encoding="utf-8")
        self.run_script()
        self.assertIn("light-dark(", self.target.read_text(encoding="utf-8"))

    def test_works_in_pages_with_any_encoding(self):
        content = "/*! \u2728 */ li:before { content: \"\\200b\" } p:before { content: \"\u00e5a\" }"
        self.source.write_text(content, encoding="utf-8")
        self.run_script()
        css = self.target.read_text(encoding="utf-8")
        self.assertTrue(css.isascii(), css)
        self.assertIn('content:"\\200b "', css)
        self.assertIn('content:"\\e5 a"', css)

    def test_dry_run_writes_nothing(self):
        result = self.run_script("--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("would write", result.stdout)
        self.assertFalse(self.target.parent.exists())

    def test_reports_what_it_cannot_read(self):
        for path, content in ((self.source, "a { color: "), (self.browsers, "netscape 4\n"), (self.browsers, "# none\n")):
            before = path.read_text(encoding="utf-8")
            path.write_text(content + ("}}" if path == self.source else ""), encoding="utf-8")
            result = self.run_script()
            path.write_text(before, encoding="utf-8")
            self.assertEqual(result.returncode, 1, content)
            self.assertNotIn("Traceback", result.stderr)
            self.assertFalse(self.target.exists())
        self.source.unlink()
        self.assertEqual(self.run_script().returncode, 1)


class MaintainedBrowsers(unittest.TestCase):
    def test_the_scaffolds_stylesheet_works_in_all_of_them(self):
        css = (ROOT / "ssss" / "scaffold/shared/static/css/blades.min.css").read_text(encoding="utf-8")
        for new in ("light-dark(", "&", "width>=", "width<", ":dir("):
            self.assertFalse(new in css, new)
