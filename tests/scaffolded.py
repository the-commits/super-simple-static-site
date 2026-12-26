# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import shutil
import subprocess
import sys
import tempfile
import unittest
from functools import lru_cache
from pathlib import Path

import yaml


@lru_cache(maxsize=None)
def new_site(*flags):
    directory = tempfile.TemporaryDirectory()
    run_ssss(directory.name, *flags).check_returncode()
    return directory


def run_ssss(directory, *args):
    return subprocess.run([sys.executable, "-m", "ssss", *args], cwd=directory, capture_output=True, text=True)


class Scaffolded(unittest.TestCase):
    SCAFFOLD = ("--scaffold",)

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        shutil.copytree(new_site(*self.SCAFFOLD).name, self.root, dirs_exist_ok=True)
        self.settings(site={"url": "https://example.com", "title": "It's: \"mine\""}, dates={})

    def ssss(self, *args):
        return run_ssss(self.root, *args)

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
