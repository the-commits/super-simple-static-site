# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import subprocess
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

SCRIPTS = Path(__file__).parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))

from large.check import contents, problems  # noqa: E402
from large.content import write_content  # noqa: E402
from large.png import grey_png  # noqa: E402


class LargeSite(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def script(self, *arguments):
        return subprocess.run([sys.executable, str(SCRIPTS / "build-large-site"), *arguments], capture_output=True, text=True)

    def built(self, posts=2):
        (self.root / "blog").mkdir(exist_ok=True)
        (self.root / "a.png").write_bytes(b"")
        names = ["post-" + str(number) + ".html" for number in range(posts)]
        for name in names:
            (self.root / "blog" / name).write_text('<img alt="" src="/a.png">', encoding="utf-8")
        for name in ("sitemap.xml", "rss.xml", "llms.txt", "blog/index.html"):
            (self.root / name).write_text("\n".join(names), encoding="utf-8")

    def test_an_image_is_grey_and_has_its_size(self):
        image = grey_png(3, 2, shade=60)
        self.assertEqual(image[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual((int.from_bytes(image[16:20], "big"), int.from_bytes(image[20:24], "big")), (3, 2))
        start = image.index(b"IDAT") + 4
        self.assertEqual(zlib.decompress(image[start:image.index(b"IEND") - 8]), (b"\0" + b"\x3c" * 3) * 2)

    def test_every_post_has_different_images(self):
        (self.root / "blog").mkdir()
        write_content(self.root, posts=4, images=3)
        images = sorted(path.name for path in (self.root / "static/images").iterdir())
        self.assertEqual(images, ["grey-320x200.png", "grey-640x400.png", "grey-960x600.png"])
        posts = [path.read_text(encoding="utf-8") for path in sorted((self.root / "blog").iterdir())]
        self.assertEqual([sum("](/static/images/" + image in post for image in images) for post in posts], [3] * 4)
        self.assertEqual(sum("\nDate: " in post for post in posts), 2)

    def test_what_is_right_has_no_problems(self):
        self.built()
        self.assertEqual(problems(self.root, posts=2, images=1), [])

    def test_what_is_missing_is_told(self):
        self.built()
        (self.root / "rss.xml").write_text("post-1.html", encoding="utf-8")
        (self.root / "a.png").unlink()
        found = "\n".join(problems(self.root, posts=3, images=1))
        for told in ("3 posts became 2 pages", "post-0.html links to 1 images", "rss.xml lacks 1 posts, such as post-0.html"):
            self.assertIn(told, found)

    def test_the_contents_are_compared_by_name(self):
        self.built(posts=1)
        self.assertEqual(contents(self.root)["blog/post-0.html"], b'<img alt="" src="/a.png">')

    def test_the_script_builds_a_site(self):
        result = self.script("--posts", "6")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertRegex(result.stdout, r"^6 posts with 3 images: \d+\.\d s \d+\.\d s \d+ MB\n$")

    def test_a_path_is_counted_from_where_the_script_is_run(self):
        (self.root / "other/ssss").mkdir(parents=True)
        (self.root / "empty/ssss").mkdir(parents=True)
        (self.root / "other/ssss/__init__.py").write_text("", encoding="utf-8")
        (self.root / "other/ssss/__main__.py").write_text("raise SystemExit('the other one')", encoding="utf-8")
        for project, code, told in (("other", 1, "the other one"), ("empty", 2, "has no ssss")):
            result = subprocess.run([sys.executable, str(SCRIPTS / "build-large-site"), "--posts", "1", "--project", project],
                                    capture_output=True, text=True, cwd=self.root)
            self.assertEqual(result.returncode, code, result.stdout)
            self.assertIn(told, result.stderr)

    def test_the_script_fails_when_it_takes_too_much(self):
        result = self.script("--posts", "2", "--max-seconds", "0", "--max-megabytes", "1")
        self.assertEqual(result.returncode, 1)
        self.assertIn("more than 0.0 s", result.stderr)
        self.assertIn("more than 1.0 MB", result.stderr)
