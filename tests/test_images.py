# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import re
import struct
import tempfile
import unittest
from pathlib import Path

from scaffolded import Scaffolded
from ssss.common.io import image_size


def png(width, height):
    return b"\x89PNG\r\n\x1a\n" + struct.pack(">I4sII", 13, b"IHDR", width, height) + b"\x08\x02\0\0\0" + bytes(4)


def segment(marker, content):
    return bytes([0xff, marker]) + struct.pack(">H", len(content) + 2) + content


def exif(orientation, order="<", names=(0x0100, 0x0112)):
    entries = b"".join(struct.pack(order + "HHIHH", name, 3, 1, orientation, 0) for name in names)
    return b"Exif\0\0" + (b"II" if order == "<" else b"MM") + struct.pack(order + "HIH", 42, 8, len(names)) + entries


def jpeg(width, height, *before, start=0xc0):
    return b"\xff\xd8" + b"".join(before) + segment(start, struct.pack(">BHHB", 8, height, width, 3)) + b"\xff\xd9"


def webp(kind, content):
    return b"RIFF" + bytes(4) + b"WEBP" + kind + bytes(4) + content


class SizeOfAnImage(unittest.TestCase):
    def size(self, content):
        with tempfile.TemporaryDirectory() as directory:
            file = Path(directory, "a")
            file.write_bytes(content)
            return image_size(file)

    def test_the_kinds_that_browsers_show(self):
        long = segment(0xe2, b"x" * 60000)
        for name, content in {
            "png": png(640, 480),
            "gif": b"GIF89a" + struct.pack("<HH", 640, 480) + bytes(9),
            "jpeg": jpeg(640, 480, segment(0xe0, b"JFIF\0"), long, long),
            "progressive jpeg": jpeg(640, 480, segment(0xc4, b"table"), b"\xff\xff", start=0xc2)
            .replace(b"\xff\xff\xff", b"\xff\xff"),
            "webp with loss": webp(b"VP8 ", bytes(6) + struct.pack("<HH", 640, 480 | 0x4000)),
            "webp without loss": webp(b"VP8L", b"\x2f" + struct.pack("<I", 639 | 479 << 14) + bytes(5)),
            "webp with more": webp(b"VP8X", bytes(4) + (639).to_bytes(3, "little") + (479).to_bytes(3, "little")),
        }.items():
            with self.subTest(name=name):
                self.assertEqual(self.size(content), (640, 480))

    def test_a_photo_that_is_turned_when_it_is_shown(self):
        for order in "<>":
            for orientation, size in ((1, (640, 480)), (3, (640, 480)), (6, (480, 640)), (8, (480, 640))):
                self.assertEqual(self.size(jpeg(640, 480, segment(0xe1, exif(orientation, order)))), size)
        for odd in (b"Exif\0\0", b"Exif\0\0II*\0", b"http://ns.adobe.com/", exif(6)[:20], exif(6, names=(0x0100,))):
            self.assertEqual(self.size(jpeg(640, 480, segment(0xe1, odd))), (640, 480))

    def test_what_nobody_can_say_the_size_of(self):
        turned = webp(b"VP8X", b"\x08" + bytes(9))
        for content in (b"", b"text", b"<svg/>", png(640, 480)[:20], png(0, 5), b"\xff\xd8", b"\xff\xd8\xff",
                        b"\xff\xd8\xff\xda\0\2", b"\xff\xd8\xff\xe0\0\0", jpeg(640, 480)[:8], b"GIF89a",
                        webp(b"VP8 ", b""), webp(b"VP8L", b""), webp(b"VP8X", b""), webp(b"ALPH", bytes(20)),
                        b"\xff\xd8junk", turned):
            self.assertIsNone(self.size(content), content)


class Lazy(Scaffolded):
    def setUp(self):
        super().setUp()
        self.settings(images={"lazy": True})
        self.page("_templates/default.j2", "{{ content }}")
        self.page("_templates/blog.j2", "{{ content }}")
        self.image("a.png", 640, 480)

    def image(self, name, width, height):
        file = self.root / "site/source" / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(png(width, height))

    def images(self, text, name="tea.md"):
        self.page(name, text)
        return re.findall("<img[^>]*>", self.text(self.build(), str(Path(name).with_suffix(".html"))))

    def test_all_but_the_first_wait_until_they_are_needed(self):
        lazy = ' loading="lazy"'
        self.assertEqual(self.images("![One](/a.png)\n\n- ![Two](a.png \"T\")\n\n[![Three](/a.png?x=1#y)](/)\n"), [
            '<img alt="One" decoding="async" height="480" src="/a.png" width="640" />',
            '<img alt="Two" decoding="async" height="480"' + lazy + ' src="a.png" title="T" width="640" />',
            '<img alt="Three" decoding="async" height="480"' + lazy + ' src="/a.png?x=1#y" width="640" />'])

    def test_what_people_have_written_as_html_is_left_alone(self):
        html = '<img src="/a.png" alt="Own">'
        self.assertEqual(self.images(html + "\n\nText " + html + "\n\n![M](/a.png)\n")[:2], [html, html])

    def test_the_size_is_only_told_when_it_is_known(self):
        self.page("draw.svg", "<svg/>")
        for address in ("https://example.com/a.png", "//example.com/a.png", "missing.png", "draw.svg", "http://[", "data:x",
                        "../../a.md"):
            with self.subTest(address=address):
                told = self.images("![One](" + address + ")\n")[0]
                self.assertIn('decoding="async"', told)
                self.assertNotIn("width", told)

    def test_images_are_found_from_where_the_page_is_published(self):
        self.settings(images={"lazy": True}, clean_urls=True, site={"blog_url": "/notes"})
        self.image("blog/b c.png", 30, 20)
        self.page("blog/tea.md", "Title: Tea\n\n![x](b%20c.png) ![x](/notes/b%20c.png) ![x](../a.png) ![x](/blog/b%20c.png)\n")
        told = re.findall("<img[^>]*>", self.text(self.build(), "notes/tea.html"))
        self.assertEqual([re.findall(r'(?:width|height)="(\d+)"', image) for image in told],
                         [["20", "30"], ["20", "30"], ["480", "640"], []])

    def test_a_list_of_posts_without_titles_can_have_images(self):
        self.page("blog/tea.md", "Date: 2026-01-02\n\n# Tea\n\n![x](/a.png)\n")
        self.page("blog/milk.md", "Date: 2026-01-02\nTopics: Milk\n\n# Milk\n\n![x](/a.png)\n")
        built = self.build()
        for name in ("blog/tea.html", "blog/milk.html"):
            self.assertIn('width="640"', self.text(built, name))

    def test_what_an_extension_says_wins(self):
        self.write_plugin("def plugin(add, settings): add.markdown('attr_list')\n")
        told = self.images("![1](/a.png)\n\n![2](/a.png){loading=eager width=50 decoding=sync}\n")[1]
        self.assertEqual((told.count("loading"), told.count("decoding"), "height" in told), (1, 1, False))

    def write_plugin(self, code):
        (self.root / "plugins").mkdir()
        (self.root / "plugins/mine.py").write_text(code)
        self.settings(plugins={"production": {"mine": None}}, images={"lazy": True})

    def test_nothing_is_changed_without_the_setting(self):
        for images in (None, {}, {"lazy": False}):
            self.settings(images=images)
            self.assertEqual(self.images("![One](/a.png)\n"), ['<img alt="One" src="/a.png" />'])

    def test_large_images_stay_inside_the_page(self):
        (self.root / "site/source/_templates/default.j2").unlink()
        self.page("tea.md", "![One](/a.png)\n")
        rule = "img[decoding][width][height] { max-width: 100%; height: auto; }"
        self.assertIn(rule, self.text(self.build(), "static/css/ssss.css"))
        self.settings(images={"lazy": False})
        self.assertNotIn("img[", self.text(self.build(), "static/css/ssss.css"))

    def test_mistakes_in_the_settings_are_refused(self):
        for images, told in ((True, "images must hold names and values"), ({"lazy": "yes"}, "images: lazy must be yes or no"),
                             ({"lasy": True}, "images: lasy isn't known. Choose lazy"), (["lazy"], "images must hold")):
            self.settings(images=images)
            result = self.ssss()
            self.assertEqual((result.returncode, told in result.stdout), (1, True), result.stdout)
            self.assertTrue((self.root / "site/build/index.html").is_file())
