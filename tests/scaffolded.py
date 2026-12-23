# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml


class Scaffolded(unittest.TestCase):
    """Builds a scaffolded site in a directory of its own."""

    SCAFFOLD = ("--scaffold",)

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.ssss(*self.SCAFFOLD)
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
