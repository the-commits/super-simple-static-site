# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import os
import tempfile
import time
import unittest
from pathlib import Path

from ssss.render.cache import FileCache, read_again


def ten_seconds_from_now():
    return time.time_ns() + 10 * 10 ** 9


class Remembering(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.page = Path(temporary.name) / "page.md"
        self.page.write_text("Tea", encoding="utf-8")
        self.times_read = 0

    def read(self):
        self.times_read += 1
        return {"said": [self.page.read_text(encoding="utf-8")]}

    def test_a_file_is_read_again_only_when_it_has_changed(self):
        cache = FileCache(ten_seconds_from_now)
        self.assertEqual([cache.of_file("page", self.page, self.read) for _ in range(3)], [{"said": ["Tea"]}] * 3)
        self.assertEqual(self.times_read, 1)
        self.page.write_text("Rust", encoding="utf-8")
        self.assertEqual(cache.of_file("page", self.page, self.read), {"said": ["Rust"]})
        self.assertEqual(self.times_read, 2)

    def test_another_file_with_the_same_time_and_size_is_a_change(self):
        cache = FileCache(ten_seconds_from_now)
        cache.of_file("page", self.page, self.read)
        times = self.page.stat()
        other = self.page.with_name("other.md")
        other.write_text("Mud", encoding="utf-8")
        os.utime(other, ns=(times.st_atime_ns, times.st_mtime_ns))
        other.replace(self.page)
        self.assertEqual(cache.of_file("page", self.page, self.read), {"said": ["Mud"]})

    def test_a_file_that_was_just_saved_is_not_trusted_yet(self):
        cache = FileCache()
        for _ in range(2):
            cache.of_file("page", self.page, self.read)
        self.assertEqual(self.times_read, 2)

    def test_each_kind_of_value_is_kept_by_itself(self):
        cache = FileCache(ten_seconds_from_now)
        self.assertEqual(cache.of_file("length", self.page, lambda: 3), 3)
        self.assertEqual(cache.of_file("page", self.page, self.read), {"said": ["Tea"]})

    def test_one_who_changes_a_value_changes_it_only_for_oneself(self):
        cache = FileCache(ten_seconds_from_now)
        for _ in range(2):
            cache.of_file("page", self.page, self.read)["said"].append("Milk")
        self.assertEqual(cache.of_file("page", self.page, self.read), {"said": ["Tea"]})

    def test_a_missing_file_is_the_error_of_the_one_who_reads(self):
        self.page.unlink()
        with self.assertRaisesRegex(FileNotFoundError, "page.md"):
            FileCache(ten_seconds_from_now).of_file("page", self.page, self.read)

    def test_without_a_cache_the_file_is_read_each_time(self):
        for _ in range(2):
            read_again("page", self.page, self.read)
        self.assertEqual(self.times_read, 2)
