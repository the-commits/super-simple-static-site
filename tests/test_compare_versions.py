# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT / "scripts"))

from compare.builds import differences, unexpected  # noqa: E402
from compare.sites import SITES, move_to_an_earlier_day  # noqa: E402


class CompareVersions(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def script(self, *arguments):
        return subprocess.run([sys.executable, str(PROJECT / "scripts/compare-versions"), *arguments],
                              capture_output=True, text=True)

    def changed_copy(self, file, old, new):
        copy = self.root / "changed"
        shutil.copytree(PROJECT / "ssss", copy / "ssss")
        text = (copy / file).read_text(encoding="utf-8")
        self.assertIn(old, text)
        (copy / file).write_text(text.replace(old, new), encoding="utf-8")
        return str(copy)

    def test_a_version_is_the_same_as_itself(self):
        result = self.script("--before", str(PROJECT), "--sites", *SITES)
        self.assertEqual((result.returncode, result.stderr), (0, ""), result.stdout)
        self.assertIn(str(len(SITES)) + " sites are the same", result.stdout)

    def test_a_difference_is_shown_until_it_is_intended(self):
        after = self.changed_copy("ssss/scaffold/shared/_templates/llms.txt.j2", "# ", "## ")
        arguments = ("--before", str(PROJECT), "--after", after, "--sites", "plain")
        result = self.script(*arguments)
        self.assertEqual(result.returncode, 1)
        self.assertIn("plain/llms.txt", result.stderr)
        self.assertIn("## Tea & more", result.stderr)
        intended = self.root / "intended.txt"
        intended.write_text("*/llms.txt  a smaller heading\nplain/gone.html  nothing\n", encoding="utf-8")
        result = self.script(*arguments, "--intended", str(intended))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("No difference is like plain/gone.html any more", result.stdout)

    def test_a_version_that_cannot_build_is_named(self):
        start = "def build(config):"
        after = self.changed_copy("ssss/generate/site.py", start, start + "\n    raise ValueError('no luck')")
        result = self.script("--before", str(PROJECT), "--after", after, "--sites", "plain")
        self.assertEqual(result.returncode, 1)
        self.assertIn("no luck", result.stderr)

    def test_a_tag_is_a_version_too(self):
        result = self.script("--before", "no-such-tag", "--sites", "plain")
        self.assertEqual(result.returncode, 1)
        self.assertIn("no-such-tag", result.stderr)


class Differences(unittest.TestCase):
    def test_files_that_are_new_gone_or_changed(self):
        found = differences({"a": b"1\n", "b": b"\xff", "c": b"same"}, {"b": b"\xfe", "c": b"same", "d": b""})
        self.assertEqual(list(found), ["a", "b", "d"])
        self.assertEqual((found["a"], found["d"]), ("is gone", "is new"))
        self.assertIn("-\\xff", found["b"])

    def test_the_minute_of_the_build_is_no_difference(self):
        self.assertEqual(differences({"a": b"2026-12-24 10:00"}, {"a": b"2026-12-24 10:01"}), {})
        self.assertEqual(list(differences({"a": b"2025-12-24 10:00"}, {"a": b"2025-12-24 10:01"})), ["a"])

    def test_only_what_is_not_intended_is_left(self):
        found = {"plain/a.html": "is new", "plain/b.html": "is new"}
        self.assertEqual(unexpected(found, {"*/a.html": "why", "x": "why"}), ({"plain/b.html": "is new"}, ["x"]))


class EarlierDays(unittest.TestCase):
    def test_what_ssss_wrote_today_was_written_long_ago(self):
        with tempfile.TemporaryDirectory() as directory:
            file = Path(directory, "ssss.dates.yml")
            file.write_text("published: 2026-12-24 10:00+01:00\nown: 2020-01-01 10:00\n", encoding="utf-8")
            move_to_an_earlier_day(Path(directory))
            self.assertEqual(file.read_text(encoding="utf-8"), "published: 2025-03-04 05:06+01:00\nown: 2020-01-01 10:00\n")


if __name__ == "__main__":
    unittest.main()
