# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import subprocess
import sys
import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import urlopen

SCRIPTS = Path(__file__).parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))

from browsers.chromium import chromium_version  # noqa: E402
from browsers.colors import theme_colors  # noqa: E402
from browsers.look import problems  # noqa: E402
from browsers.serve import pages, serve  # noqa: E402

LIGHT = ("rgb(255, 255, 255)", "rgb(55, 60, 68)", "rgb(1, 114, 173)")
DARK = ("rgb(19, 23, 31)", "rgb(194, 199, 208)", "rgb(1, 170, 255)")
COLORS = {"light": LIGHT, "dark": DARK}
CSS = "a{--pico-background-color:light-dark(#fff,#13171f);--pico-color:light-dark(#373c44,#c2c7d0);" \
      "--pico-primary:light-dark(#0172ad,#01aaff)}"


class ThemeColors(unittest.TestCase):
    def test_reads_new_and_rewritten_stylesheets(self):
        old = CSS.replace("light-dark(#fff,#13171f)", "var(--lightningcss-light,#fff)var(--lightningcss-dark,#13171f)")
        old = old.replace("light-dark(#373c44,#c2c7d0)", "var(--lightningcss-light,#373c44)var(--lightningcss-dark,#c2c7d0)")
        old = old.replace("light-dark(#0172ad,#01aaff)", "var(--lightningcss-light,#0172ad)var(--lightningcss-dark,#01aaff)")
        self.assertEqual(theme_colors(CSS), COLORS)
        self.assertEqual(theme_colors(old), COLORS)

    def test_the_last_theme_of_a_site_decides(self):
        variables = "--light-paper: {}; --light-ink: #373c44; --light-link: #0172ad; " \
                    "--dark-paper: #13171f; --dark-ink: #c2c7d0; --dark-link: #01aaff;"
        self.assertEqual(theme_colors("a{color:red}" + variables.format("#ffffff")), COLORS)
        black = variables.format("#ffffff") + variables.format("#000")
        self.assertEqual(theme_colors(CSS + black)["light"][0], "rgb(0, 0, 0)")

    def test_colors_can_be_written_in_capitals(self):
        names = ("light-paper", "light-ink", "light-link", "dark-paper", "dark-ink", "dark-link")
        css = "".join("--" + name + ": #21140E;" for name in names)
        self.assertEqual(theme_colors(css)["dark"], ("rgb(33, 20, 14)",) * 3)
        with self.assertRaisesRegex(ValueError, "--dark-link is white"):
            theme_colors(css + "--dark-link: white}")

    def test_refuses_a_stylesheet_without_them(self):
        with self.assertRaises(ValueError):
            theme_colors("a{color:red}")
        with self.assertRaisesRegex(ValueError, "no --light-ink"):
            theme_colors("a{--light-paper: #fff}")


class ChromiumVersion(unittest.TestCase):
    def test_reads_the_engine_from_the_program(self):
        with tempfile.TemporaryDirectory() as directory:
            program = Path(directory) / "opera"
            program.write_bytes(b"\x00\xffOPR/142.0.1\x00 Chrome/159.0.8154.108 \x00")
            self.assertEqual(chromium_version(program), "159")
            program.write_bytes(b"\x00nothing")
            with self.assertRaises(ValueError):
                chromium_version(program)


class Problems(unittest.TestCase):
    look = {"light": LIGHT, "dark": DARK, "system": DARK[0], "padding": "20px", "width": "1200px", "heading": "Hi",
            "window": 1280, "content": 1280}

    def found(self, dark_system=True, **changes):
        return problems(self.look | changes, COLORS, dark_system)

    def test_none_when_everything_is_as_expected(self):
        self.assertEqual(self.found(), [])

    def test_tells_what_is_wrong(self):
        self.assertIn("dark theme", self.found(dark=LIGHT)[0])
        self.assertIn("system", self.found(system=LIGHT[0])[0])
        self.assertIn("space", self.found(padding="0px")[0])
        self.assertIn("width", self.found(width="none")[0])
        self.assertIn("heading", self.found(heading="")[0])

    def test_a_phone_needs_no_largest_width_but_everything_must_fit(self):
        self.assertEqual(self.found(width="none", window=400, content=400), [])
        self.assertIn("sideways", self.found(width="none", window=400, content=700)[0])

    def test_a_page_without_main_is_a_problem_of_that_page(self):
        self.assertEqual(self.found(padding=None, width=None), ["the page has no main element"])

    def test_expects_light_when_the_system_is_not_dark(self):
        self.assertEqual(self.found(dark_system=False, system=LIGHT[0]), [])

    def test_checks_the_link_color_of_pages_with_links(self):
        self.assertEqual(self.found(light=[*LIGHT[:2], None]), [])
        self.assertIn("light theme", self.found(light=[*LIGHT[:2], DARK[2]])[0])

    def test_accepts_colors_in_lists_as_browsers_give_them(self):
        self.assertEqual(self.found(light=list(LIGHT)), [])


class BuiltSite(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        (self.root / "blog").mkdir()
        for name in ("index.html", "blog/index.html", "blog/post.html"):
            (self.root / name).write_text("<h1>Hello there</h1>", encoding="utf-8")


class Serve(BuiltSite):
    def test_lists_the_pages(self):
        self.assertEqual(pages(self.root), ["/", "/blog/", "/blog/post.html"])
        for name in ("reindex.html", "c#å.html"):
            (self.root / name).write_text("<h1>Hello there</h1>", encoding="utf-8")
        self.assertEqual(pages(self.root), ["/", "/blog/", "/blog/post.html", "/c%23%C3%A5.html", "/reindex.html"])

    def test_directories_named_like_pages_are_not_pages(self):
        (self.root / "old.html").mkdir()
        (self.root / "old.html" / "page.html").write_text("<h1>Hello there</h1>", encoding="utf-8")
        self.assertEqual(pages(self.root), ["/", "/blog/", "/blog/post.html", "/old.html/page.html"])

    def test_serves_files_and_remembers_what_was_missing(self):
        with serve(self.root) as site:
            self.assertIn(b"Hello", urlopen(site.url + "/blog/").read())
            for path in ("/gone.css", "/favicon.ico"):
                with self.assertRaises(HTTPError):
                    urlopen(site.url + path)
            self.assertEqual(site.missing, ["/gone.css"])


class CheckBrowser(BuiltSite):
    def run_script(self, *args):
        return subprocess.run([sys.executable, str(SCRIPTS / "check-browser"), *args], capture_output=True, text=True)

    def lynx(self, text):
        binary = self.root / "lynx"
        binary.write_text("#!/bin/sh\necho '" + text + "'\n", encoding="utf-8")
        binary.chmod(0o755)
        return self.run_script("--dir", str(self.root), "--browser", "lynx", "--binary", str(binary))

    def test_a_text_browser_must_show_the_heading(self):
        result = self.lynx("Hello there")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("3 pages", result.stdout)
        result = self.lynx("Something else")
        self.assertEqual(result.returncode, 1)
        self.assertIn("heading", result.stdout)

    def test_reads_headings_the_way_they_are_shown(self):
        (self.root / "c#.html").write_text('<h1 id="a"><a href="#">Tom</a> &amp;\n  J\u00e5n</h1>', encoding="utf-8")
        result = self.lynx("Hello there\n   Tom &\n   J\u00e5n")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("/c%23.html: the heading is not shown", self.lynx("Hello there, Tom").stdout)

    def test_reports_what_it_cannot_use(self):
        self.assertEqual(self.run_script("--dir", str(self.root), "--browser", "netscape").returncode, 2)
        self.assertEqual(self.run_script("--dir", str(self.root / "none"), "--browser", "lynx").returncode, 1)
        result = self.run_script("--dir", str(self.root), "--browser", "lynx", "--binary", "/does/not/exist")
        self.assertEqual(result.returncode, 1)
        self.assertNotIn("Traceback", result.stderr)

    @unittest.skipUnless(find_spec("selenium"), "needs poetry install --with browsers")
    def test_keeps_the_log_of_a_browser_that_does_not_start(self):
        log, styles = self.root / "logs/browser.log", self.root / "styles.css"
        styles.write_text(CSS, encoding="utf-8")
        result = self.run_script("--dir", str(self.root), "--browser", "chrome", "--driver", sys.executable,
                                 "--stylesheet", str(styles), "--log", str(log))
        self.assertEqual(result.returncode, 1)
        self.assertNotIn("Traceback", result.stderr)
        self.assertIn("chrome: ", result.stderr)
        self.assertTrue(log.exists())

    @unittest.skipUnless(find_spec("selenium"), "needs poetry install --with browsers")
    def test_a_driver_that_never_answers_is_told_without_a_traceback(self):
        from browsers.webdriver import readable
        from selenium.common.exceptions import WebDriverException
        from urllib3.exceptions import ReadTimeoutError
        for error in (ReadTimeoutError(None, "/session", "Read timed out."),
                      WebDriverException("no such window")):
            with self.assertRaisesRegex(ValueError, "timed out|no such window"):
                with readable():
                    raise error

    def test_opera_is_never_another_browser(self):
        result = self.run_script("--dir", str(self.root), "--browser", "opera", "--dry-run")
        self.assertEqual(result.returncode, 2, result.stdout)
        self.assertIn("--binary", result.stderr)
        result = self.run_script("--dir", str(self.root), "--browser", "opera", "--binary", "/opt/opera", "--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_dry_run_only_tells_the_plan(self):
        result = self.run_script("--dir", str(self.root), "--browser", "safari", "--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("would open 3 pages in safari", result.stdout)
