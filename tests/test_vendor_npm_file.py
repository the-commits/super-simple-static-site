# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import base64
import hashlib
import io
import json
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).parent.parent / "scripts" / "vendor-npm-file"
STYLESHEET = "body { color: red }\n".encode("utf-8")


class VendorNpmFile(unittest.TestCase):
    """Runs the script against a registry of plain files, without network."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.target = self.root / "out" / "site.css"
        self.publish()

    def publish(self, integrity=None):
        archive = self.root / "css-1.2.3.tgz"
        with tarfile.open(archive, "w:gz") as package:
            entry = tarfile.TarInfo("package/css/site.css")
            entry.size = len(STYLESHEET)
            package.addfile(entry, io.BytesIO(STYLESHEET))
        digest = base64.b64encode(hashlib.sha512(archive.read_bytes()).digest()).decode("ascii")
        metadata = self.root / "@acme" / "css" / "1.2.3"
        metadata.parent.mkdir(parents=True, exist_ok=True)
        metadata.write_text(json.dumps({
            "dist": {"tarball": archive.as_uri(), "integrity": integrity or "sha512-" + digest},
        }), encoding="utf-8")

    def run_script(self, *extra, file="css/site.css", version="1.2.3"):
        return subprocess.run(
            [sys.executable, str(SCRIPT), "--package", "@acme/css", "--version", version, "--file", file,
             "--to", str(self.target), "--registry", self.root.as_uri(), *extra],
            capture_output=True, text=True,
        )

    def test_writes_the_file_unchanged(self):
        result = self.run_script()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.target.read_bytes(), STYLESHEET)

    def test_dry_run_writes_nothing(self):
        result = self.run_script("--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("would write", result.stdout)
        self.assertFalse(self.target.parent.exists())

    def test_refuses_a_package_with_the_wrong_checksum(self):
        self.publish(integrity="sha512-" + base64.b64encode(b"0" * 64).decode("ascii"))
        result = self.run_script()
        self.assertEqual(result.returncode, 1)
        self.assertIn("checksum", result.stderr)
        self.assertFalse(self.target.exists())

    def test_refuses_a_package_without_a_sha512_checksum(self):
        self.publish(integrity="sha1-AAAA")
        result = self.run_script()
        self.assertEqual(result.returncode, 1)
        self.assertIn("sha512", result.stderr)

    def test_reports_a_file_the_package_does_not_have(self):
        result = self.run_script(file="css/other.css")
        self.assertEqual(result.returncode, 1)
        self.assertIn("css/other.css", result.stderr)
        self.assertFalse(self.target.exists())

    def test_reports_a_version_the_registry_does_not_have(self):
        result = self.run_script(version="9.9.9")
        self.assertEqual(result.returncode, 1)
        self.assertIn("9.9.9", result.stderr)
        self.assertNotIn("Traceback", result.stderr)
