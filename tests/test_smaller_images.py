# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import os
import re
import struct
import tempfile
import time
import unittest
from contextlib import contextmanager
from functools import partial
from io import BytesIO
from pathlib import Path
from zlib import crc32

from PIL import Image, ImageChops, ImageCms, ImageOps, ImageStat
from PIL.PngImagePlugin import PngInfo
from scaffolded import Scaffolded

from ssss.common.fs.kept import SECONDS_UNUSED, KeptFiles, directory_for_kept_files
from ssss.common.io import ending_of_smaller, image_size, smaller_image

ORIENTATION = 0x0112


def noise(size=(640, 480), mode="RGB"):
    return Image.effect_noise(size, 90).convert(mode)


def refuse(*_):
    raise OSError


@contextmanager
def patched(module, name, value):
    before = getattr(module, name)
    setattr(module, name, value)
    try:
        yield
    finally:
        setattr(module, name, before)


def saved(image, kind="JPEG", **options):
    file = BytesIO()
    image.save(file, kind, **options)
    return file.getvalue()


def opened(content):
    return Image.open(BytesIO(content))


class SmallerImage(unittest.TestCase):
    def test_every_kind_keeps_its_format_and_colours(self):
        colours = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
        for kind, mode in (("JPEG", "RGB"), ("JPEG", "L"), ("JPEG", "CMYK"), ("PNG", "RGB"), ("PNG", "RGBA"), ("PNG", "LA"),
                           ("PNG", "P"), ("WEBP", "RGB")):
            with self.subTest(kind=kind, mode=mode):
                small = opened(smaller_image(saved(noise(mode=mode), kind, icc_profile=colours), 320))
                self.assertEqual((small.format, small.mode, small.size), (kind, mode, (320, 240)))
                self.assertEqual(small.info["icc_profile"], colours)

    def test_what_is_transparent_stays_so(self):
        for mode, kind, options in (("P", "PNG", {"transparency": 0}), ("RGB", "PNG", {"transparency": (0, 0, 0)}),
                                    ("RGBA", "PNG", {}), ("RGBA", "WEBP", {})):
            small = opened(smaller_image(saved(Image.new(mode, (64, 48)), kind, **options), 32))
            self.assertEqual(small.convert("RGBA").getpixel((5, 5))[3], 0)

    def test_grey_stays_grey_when_one_shade_is_transparent(self):
        self.assertEqual(opened(smaller_image(saved(noise(mode="L"), "PNG", transparency=0), 320)).mode, "LA")

    def test_two_colours_become_a_palette(self):
        self.assertEqual(opened(smaller_image(saved(Image.new("1", (64, 48), 1), "PNG"), 32)).mode, "P")

    def test_a_turned_photo_is_turned_for_good_and_forgets_the_place(self):
        about = Image.Exif()
        about[ORIENTATION], about[0x010f] = 6, "Camera"
        content = saved(noise(), exif=about)
        small = smaller_image(content, 240)
        self.assertEqual((image_size_of(content), image_size_of(small)), ((480, 640), (240, 320)))
        self.assertEqual((dict(opened(small).getexif()), b"Camera" in small), ({}, False))

    def test_what_a_camera_or_a_program_wrote_wrongly_does_no_harm(self):
        for name, kind, value in ((0x0100, 2, b"wide\0"), (0x011a, 2, b"72 dpi\0"), (0x0100, 5, bytes(8))):
            entries = struct.pack("<HHIHH", ORIENTATION, 3, 1, 6, 0) + struct.pack("<HHII", name, kind, len(value), 38)
            about = b"Exif\0\0II" + struct.pack("<HIH", 42, 8, 2) + entries + bytes(4) + value
            photo = saved(noise())
            photo = photo[:2] + b"\xff\xe1" + struct.pack(">H", len(about) + 2) + about + photo[2:]
            self.assertEqual(opened(smaller_image(photo, 240)).size, (240, 320))

    def test_a_copy_is_only_turned_when_browsers_turn_the_photo(self):
        about = b'<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf tiff:Orientation="6"/></x:xmpmeta>'
        for kind in ("JPEG", "WEBP"):
            self.assertEqual(opened(smaller_image(saved(noise(), kind, xmp=about), 320)).size, (320, 240))
        text = PngInfo()
        text.add_itxt("XML:com.adobe.xmp", about.decode())
        self.assertEqual(opened(smaller_image(saved(noise(), "PNG", pnginfo=text), 320)).size, (320, 240))

    def test_every_way_to_turn_a_photo(self):
        photo = Image.new("RGB", (640, 480))
        photo.paste((255, 255, 255), (0, 0, 320, 240))
        for turned in range(1, 9):
            about = Image.Exif()
            about[ORIENTATION] = turned
            content = saved(photo, exif=about)
            right = ImageOps.exif_transpose(opened(content))
            small = opened(smaller_image(content, right.width // 2))
            self.assertEqual(small.size, (right.width // 2, right.height // 2))
            difference = ImageStat.Stat(ImageChops.difference(small, right.resize(small.size))).mean
            self.assertLess(max(difference), 3, turned)

    def test_no_words_are_kept(self):
        text = PngInfo()
        text.add_text("Comment", "at home")
        for content in (saved(noise(), comment=b"at home"), saved(noise(), "PNG", pnginfo=text),
                        saved(noise(), "WEBP", xmp=b"at home")):
            self.assertEqual((b"at home" in content, b"at home" in smaller_image(content, 320)), (True, False))

    def test_a_png_says_how_its_colours_are_meant(self):
        said = PngInfo()
        chunks = {b"gAMA": struct.pack(">I", 100000), b"cICP": bytes([9, 16, 0, 1]), b"cHRM": struct.pack(">8I", *range(1, 9))}
        for name, content in chunks.items():
            said.add(name, content)
        small = smaller_image(saved(noise(), "PNG", pnginfo=said), 320)
        for name, content in chunks.items():
            self.assertIn(name + content, small)

    def test_colours_that_browsers_do_not_read_are_left_out(self):
        content = saved(noise(), "PNG")
        end = content.index(b"IEND") - 4
        late = struct.pack(">I", 4) + b"gAMA" + struct.pack(">I", 100000)
        content = content[:end] + late + struct.pack(">I", crc32(late[4:])) + content[end:]
        self.assertNotIn(b"gAMA", smaller_image(content, 320))

    def test_a_photo_with_more_pictures_after_it(self):
        photo = saved(noise(), "MPO", save_all=True, append_images=[noise((64, 48))])
        self.assertEqual((ending_of_smaller(photo), opened(smaller_image(photo, 320)).size), (".jpg", (320, 240)))

    def test_what_is_left_alone(self):
        frames = {"save_all": True, "append_images": [noise(), noise()]}
        grey = saved(Image.new("I;16", (64, 48)), "PNG")
        for content in (saved(noise(), "PNG", **frames), saved(noise(), "WEBP", **frames), grey):
            self.assertIsNone(smaller_image(content, 32))
        self.assertEqual([ending_of_smaller(content) for content in (saved(noise(), "GIF"), b"<svg/>", b"")], ["", "", ""])

    def test_broken_images_are_told(self):
        photo = saved(noise())
        for content in (photo[:len(photo) // 2], photo[:20], b"\x89PNG", b"RIFF"):
            with self.assertRaises(ValueError):
                smaller_image(content, 32)
        huge = bytearray(saved(noise(), "PNG"))
        huge[16:24] = struct.pack(">II", 40000, 40000)
        huge[29:33] = struct.pack(">I", crc32(huge[12:29]))
        with self.assertRaisesRegex(ValueError, "^it can't be read as an image$"):
            smaller_image(b"\x89PNG", 32)
        with self.assertRaisesRegex(ValueError, "too many pixels"):
            smaller_image(bytes(huge), 32)


def image_size_of(content):
    with tempfile.TemporaryDirectory() as directory:
        file = Path(directory, "a")
        file.write_bytes(content)
        return image_size(file)


class Kept(unittest.TestCase):
    def setUp(self):
        self.directory = directory_for_kept_files() / "images"
        self.kept = partial(KeptFiles, pattern="[a-z]+")
        self.made = []

    def make(self, content=b"new"):
        self.made.append(content)
        return content

    def test_a_file_is_made_once(self):
        for _ in range(3):
            self.assertEqual(self.kept(self.directory).get("a", self.make), b"new")
        self.assertEqual((self.made, os.listdir(self.directory)), ([b"new"], ["a"]))

    def test_an_empty_file_is_made_again_and_nothing_is_not_kept(self):
        kept = self.kept(self.directory)
        self.assertIsNone(kept.get("a", lambda: None))
        self.assertFalse(self.directory.exists())
        self.directory.mkdir(parents=True)
        (self.directory / "a").touch()
        self.assertEqual((kept.get("a", self.make), (self.directory / "a").read_bytes()), (b"new", b"new"))

    def test_what_nobody_uses_is_removed(self):
        long_ago = time.time() - SECONDS_UNUSED - 9
        kept = self.kept(self.directory)
        for name in ("used", "unused", "holiday.jpg", "unfinished-notes", "unfinished-a.ssss"):
            kept.get(name, self.make)
            os.utime(self.directory / name, (long_ago, long_ago))
        (self.directory / "directory").mkdir()
        self.kept(self.directory).get("used", self.make)
        self.kept(self.directory).get("another", self.make)
        self.assertEqual(sorted(os.listdir(self.directory)), ["another", "directory", "holiday.jpg",
                         "unfinished-notes", "used"])

    def test_a_file_that_can_only_be_read_is_used(self):
        self.kept(self.directory).get("a", self.make)
        with patched(os, "utime", refuse):
            self.assertEqual(self.kept(self.directory).get("a", self.make), b"new")
        self.assertEqual(self.made, [b"new"])

    def test_nothing_is_left_of_a_file_that_could_not_be_saved(self):
        with patched(os, "replace", refuse):
            self.assertEqual(self.kept(self.directory).get("a", self.make), b"new")
        self.assertEqual(os.listdir(self.directory), [])

    def test_a_place_that_can_not_be_used(self):
        self.directory.parent.mkdir(parents=True)
        self.directory.touch()
        for directory in (self.directory, Path("~/.cache")):
            self.assertEqual([self.kept(directory).get("a", self.make) for _ in range(2)], [b"new", b"new"])
        self.assertEqual((len(self.made), Path("~").exists()), (4, False))


class Sizes(Scaffolded):
    def setUp(self):
        super().setUp()
        self.settings(images={"sizes": [320, 160, 160, 9000]})
        self.page("_templates/default.j2", "{{ content }}")
        self.page("_templates/blog.j2", "{{ content }}")
        self.image("a.jpg", saved(noise()))

    def image(self, name, content):
        file = self.root / "site/source" / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(content)

    def shown(self, text, name="tea.md"):
        self.page(name, text)
        built = self.build()
        return re.findall("<img[^>]*>", self.text(built, str(Path(name).with_suffix(".html")))), built

    def copies(self, built):
        return {name: opened(content).size for name, content in built.items() if name.startswith("resized/")}

    def test_browsers_can_choose_a_smaller_copy(self):
        (image,), built = self.shown("![One](/a.jpg)\n")
        small, large = sorted(self.copies(built), key=lambda name: len(built[name]))
        self.assertEqual((self.copies(built)[small], self.copies(built)[large]), ((160, 120), (320, 240)))
        choices = "/" + small + " 160w, /" + large + " 320w, /a.jpg 640w"
        self.assertEqual(image, '<img alt="One" data-full-size="" height="480" sizes="(max-width: 640px) 100vw, 640px" '
                         'src="/a.jpg" srcset="' + choices + '" width="640" />')

    def test_addresses_that_are_counted_from_the_page(self):
        self.settings(clean_urls=True)
        self.image("blog/x/b, c.jpg", saved(noise()))
        images, built = self.shown("![x](<b, c.jpg>) ![x](/a.jpg)\n", "blog/x/tea.md")
        name = min(self.copies(built))
        self.assertIn('srcset="../../resized/', images[0])
        self.assertIn(', b%2C%20c.jpg 640w"', images[0])
        self.assertIn('srcset="/resized/', images[1])
        self.assertIn('srcset="resized/', self.shown("![x](a.jpg)\n")[0][0])
        self.assertRegex(name, r"^resized/[0-9a-f]{20}-\d+\.jpg$")

    def test_a_size_that_someone_has_chosen(self):
        (self.root / "plugins").mkdir()
        (self.root / "plugins/mine.py").write_text("def plugin(add, settings): add.markdown('attr_list')\n")
        self.settings(plugins={"production": {"mine": None}})
        images, _ = self.shown("![x](/a.jpg){width=200} ![x](/a.jpg){width=50%} ![x](/a.jpg){srcset='b.jpg 2x'}\n")
        self.assertEqual([re.findall('sizes="([^"]*)"', image) for image in images],
                         [["(max-width: 200px) 100vw, 200px"], ["(max-width: 640px) 100vw, 640px"], []])

    def test_images_without_copies(self):
        self.image("small.png", saved(noise((160, 120)), "PNG"))
        self.image("moves.gif", saved(noise(), "GIF"))
        images, built = self.shown("![x](/small.png) ![x](/moves.gif) ![x](https://example.com/a.jpg) ![x](/missing.jpg)\n")
        self.assertEqual((["srcset" in image for image in images], self.copies(built)), ([False] * 4, {}))

    def test_a_copy_that_is_larger_than_the_image_is_left_out(self):
        self.image("dots.png", saved(Image.effect_noise((8, 8), 90).convert("1").resize((640, 480)), "PNG"))
        images, built = self.shown("![x](/dots.png)\n")
        self.assertEqual((" 320w" in images[0], self.copies(built)), (False, {}))

    def test_a_broken_image_is_told_and_the_rest_is_built(self):
        self.image("broken.jpg", saved(noise())[:9000])
        self.page("tea.md", "![x](/broken.jpg)\n\n![x](/broken.jpg)\n")
        result = self.ssss()
        told = (result.stdout + result.stderr).count("broken.jpg has no smaller copies: ")
        self.assertEqual((result.returncode, told), (0, 1))
        self.assertTrue((self.root / "site/build/broken.jpg").is_file())

    def test_the_next_build_is_the_same_and_uses_the_same_copies(self):
        _, first = self.shown("![x](/a.jpg)\n")
        kept = sorted((directory_for_kept_files() / "images").iterdir())
        files = [file.stat().st_ino for file in kept]
        self.assertEqual(self.build(), first)
        self.assertEqual([file.stat().st_ino for file in kept], files)
        self.assertEqual([file.name for file in kept], sorted(Path(name).name for name in self.copies(first)))

    def test_lazy_and_the_usual_sizes(self):
        self.image("large.jpg", saved(noise((1700, 100))))
        self.settings(images={"sizes": True, "lazy": True})
        images, _ = self.shown("![x](/a.jpg) ![x](/large.jpg)\n")
        self.assertEqual(re.findall(r" (\d+)w", images[1]), ["480", "960", "1600", "1700"])
        self.assertIn('loading="lazy"', images[1])

    def test_nothing_is_done_when_it_is_off(self):
        for sizes in (None, False, []):
            self.settings(images={"sizes": sizes})
            images, built = self.shown("![One](/a.jpg)\n")
            self.assertEqual((images, self.copies(built)), (['<img alt="One" src="/a.jpg" />'], {}))

    def test_a_file_in_the_way_is_told_before_the_last_build_is_removed(self):
        self.page("resized", "Mine")
        result = self.ssss()
        self.assertEqual((result.returncode, "resized is a file" in result.stdout), (1, True))
        self.assertTrue((self.root / "site/build/index.html").is_file())
        self.settings(images={"lazy": True})
        self.assertEqual(self.build()["resized"], b"Mine")

    def test_mistakes_are_refused(self):
        for sizes in ("yes", 480, [0], [480, "960"], [True], [1.5], {"a": 1}):
            self.settings(images={"sizes": sizes})
            result = self.ssss()
            self.assertEqual(result.returncode, 1, sizes)
            self.assertIn("images: sizes must be yes, no, or widths", result.stdout)
            self.assertTrue((self.root / "site/build/index.html").is_file())

    def test_it_says_how_to_install_what_is_missing(self):
        (self.root / "sitecustomize.py").write_text("import sys\nsys.modules['PIL'] = None\n")
        before = os.environ.get("PYTHONPATH")
        self.addCleanup(lambda: os.environ.update(PYTHONPATH=before) if before else os.environ.pop("PYTHONPATH"))
        os.environ["PYTHONPATH"] = os.pathsep.join([str(self.root), *filter(None, [before])])
        result = self.ssss()
        self.assertEqual((result.returncode, "images: sizes needs Pillow. Install ssss[images]" in result.stdout), (1, True))
        self.settings(images={"lazy": True})
        self.assertIn('width="640"', self.shown("![x](/a.jpg)\n")[0][0])
