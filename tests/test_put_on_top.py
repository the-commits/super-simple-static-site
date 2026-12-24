# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).parent.parent / "scripts" / "put-on-top"
SOMEONE = {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_AUTHOR_NAME": "T", "GIT_AUTHOR_EMAIL": "t@example.com",
           "GIT_COMMITTER_NAME": "T", "GIT_COMMITTER_EMAIL": "t@example.com"}


class PutOnTop(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.work = Path(temporary.name) / "work"
        self.git("init", "-q", "--bare", "-b", "main", str(self.work.with_name("origin.git")), cwd=temporary.name)
        self.git("clone", "-q", str(self.work.with_name("origin.git")), str(self.work), cwd=temporary.name)
        self.commit("main", "start.txt")
        for branch in ("develop", "next"):
            self.git("push", "-q", "origin", "main:" + branch)

    def run_in(self, cwd, *command):
        return subprocess.run(command, cwd=cwd, env={**os.environ, **SOMEONE}, capture_output=True, text=True)

    def git(self, *arguments, cwd=None):
        result = self.run_in(cwd or self.work, "git", *arguments)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def commit(self, branch, file, text="text"):
        self.git("fetch", "-q")
        start = [] if branch == "main" and file == "start.txt" else ["origin/" + branch]
        self.git("checkout", "-q", "-B", branch, *start)
        (self.work / file).write_text(text, encoding="utf-8")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", file)
        self.git("push", "-q", "origin", "HEAD:" + branch)

    def put(self, *branches):
        self.git("fetch", "-q")
        return self.run_in(self.work, sys.executable, str(SCRIPT), "--base", "origin/main", *branches)

    def files(self, branch):
        self.git("fetch", "-q")
        return self.git("ls-tree", "--name-only", "origin/" + branch).split()

    def test_a_branch_gets_what_is_new_and_keeps_its_own(self):
        self.commit("develop", "own.txt")
        self.commit("main", "new.txt")
        result = self.put("develop", "next")
        self.assertEqual((result.returncode, result.stdout), (0, "develop\nnext\n"))
        self.assertEqual(self.files("develop"), ["new.txt", "own.txt", "start.txt"])
        self.assertEqual(self.files("next"), ["new.txt", "start.txt"])

    def test_a_branch_that_has_everything_is_left_alone(self):
        self.commit("develop", "own.txt")
        result = self.put("develop")
        self.assertEqual((result.returncode, result.stdout), (0, ""))

    def test_a_clash_is_told_and_the_others_are_still_moved(self):
        self.commit("develop", "same.txt", "ours")
        self.commit("main", "same.txt", "theirs")
        before = self.git("ls-remote", "origin", "develop")
        result = self.put("develop", "next")
        self.assertEqual((result.returncode, result.stdout), (1, "next\n"))
        self.assertIn("::error::Rebase develop on", result.stderr)
        self.assertEqual(self.git("ls-remote", "origin", "develop"), before)
