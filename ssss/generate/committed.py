# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""What the pages said in git before they were changed.

An update is found by comparing a page with its last commit. Git is only read, never changed. Without git, or outside a
repository, nothing counts as changed, and the site is built anyway.
"""

import io
import os
import subprocess
from collections.abc import Iterator
from functools import cached_property
from uuid import uuid4

from ssss.common.md import without_byte_order_mark

A_FILE = b":100"
SET_BY_GIT_IN_HOOKS = ("GIT_DIR", "GIT_INDEX_FILE", "GIT_PREFIX")


class Committed:
    """Reads older versions of the pages in a source directory.

    Only regular files that were in git before the change, and still are there, count. A page that is new, removed or renamed
    has no older version here.
    """

    def __init__(self, directory, encoding, is_page):
        """Choose what to look at. Git isn't asked yet.

        Args:
            directory: The source directory. It can be anywhere in a repository.
            encoding: The encoding of the pages.
            is_page: A function that takes a source file and tells if it is a page. Other files are never read.
        """
        super().__init__()
        self.__directory = directory
        self.__encoding = encoding
        self.__is_page = is_page

    def before_change(self, name) -> str | None:
        """Find what a page said in the last commit, if it is changed since then.

        All changed pages are read from git the first time, and are remembered. So the answer stays the same, also when ssss
        writes in a page later in the build.

        Args:
            name: The source file.

        Returns:
            The text in the last commit. ``None`` if the page is the same as then, or if git doesn't know it.
        """
        return self.__changed.get(name)

    def before_last_commit(self) -> dict[str, str]:
        """Find what pages said before the last commit changed them.

        Returns:
            The older text by source file, for the pages that the last commit changed. Empty if it changed none, or if there is
            no commit before it.
        """
        return self.__pages_before("HEAD^", "HEAD")

    def last_moment(self) -> str:
        """Find when the last commit was made.

        It is the last commit of the whole repository, also if it didn't change the source directory.

        Returns:
            The date and time with a time zone, in ISO form. Empty if there is no commit.
        """
        return "".join(self.__git("rev-list", "-1", "--format=%cI", "HEAD", "--").decode().split()[-1:])

    @cached_property
    def __changed(self):
        """Read the committed text of every page that isn't as in the last commit.

        Returns:
            The text by source file. Changes that are staged count too.
        """
        return self.__pages_before("HEAD")

    def __pages_before(self, *commits) -> dict[str, str]:
        """Read what pages said in a commit, for those that were changed after it.

        The text is what git would write in the source directory, for example with other line endings than in the repository.
        Otherwise a page that nobody touched could look changed. All pages are asked for at once, since starting git for each
        would be slow.

        Args:
            *commits: The commit to read, and the one to compare it with. With only one, it is compared with the files on the
                disk.

        Returns:
            The text by source file. A file with a line break in its name is left out, since git is asked with one name on each
            line.
        """
        here = self.__git("rev-parse", "--show-prefix").rstrip(b"\n")
        blobs = {path: blob for path, blob in self.__changed_files(*commits)
                 if b"\n" not in path and self.__is_page(os.fsdecode(path[len(here):]))}
        if not blobs:
            return {}
        mark = uuid4().hex
        asked = b"".join(blob + b" " + path + b"\n" for path, blob in blobs.items())
        answer = self.__git("cat-file", "--filters", "--batch=" + mark + "%(rest)", asked=asked)
        found = {path: page[:-1] for path, _, page in (part.partition(b"\n") for part in answer.split(mark.encode())[1:])}
        return {os.fsdecode(path[len(here):]): self.__text(found[path.lstrip(b" \t")])
                for path in blobs if path.lstrip(b" \t") in found}

    def __changed_files(self, *commits) -> Iterator[tuple[bytes, bytes]]:
        """List the files in the source directory that are different.

        Args:
            *commits: The commits to compare, as in ``__pages_before``.

        Returns:
            The path of each file, counted from the top of the repository, and the id of its older content. Symbolic links are
            left out.
        """
        listed = self.__git("-c", "diff.relative=false", "diff", "--raw", "--no-abbrev", "--no-renames", "--diff-filter=M",
                            "-z", *commits, "--", ".").split(b"\0")
        return ((path, about.split()[2]) for about, path in zip(listed[::2], listed[1::2]) if about.startswith(A_FILE))

    def __text(self, page) -> str:
        """Make the text of a page from what git gives, in the same way as it is read from the disk.

        Args:
            page: The content, as bytes.

        Returns:
            The text, without a byte order mark and with one kind of line endings. Bytes that aren't right in the encoding
            become a mark for unknown letters, so that an old mistake doesn't stop the build.
        """
        return without_byte_order_mark(io.StringIO(page.decode(self.__encoding, "replace"), newline=None).read())

    def __git(self, *arguments, asked=None) -> bytes:
        """Run git in the source directory.

        Args:
            asked: What git gets to read, as bytes, or ``None``.
            *arguments: What git shall do.

        Returns:
            What git answers. Empty if it fails, isn't installed, or if the directory isn't in a repository.
        """
        try:
            return subprocess.run(["git", "--no-optional-locks", *arguments], cwd=self.__directory, check=True,
                                  capture_output=True, env=_environment(), input=asked).stdout
        except (OSError, subprocess.CalledProcessError):
            return b""


def _environment() -> dict:
    """Choose which environment variables git gets.

    When a build is started by a hook, git has set variables that lead to the repository of the hook. They are left out, so
    that the repository is found from the source directory. If ``GIT_WORK_TREE`` is set, someone keeps the repository in
    another place, and then they are kept.

    Returns:
        The variables by name.
    """
    left_out = () if "GIT_WORK_TREE" in os.environ else SET_BY_GIT_IN_HOOKS
    return {name: value for name, value in os.environ.items() if name not in left_out}
