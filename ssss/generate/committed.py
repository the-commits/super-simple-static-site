# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""What the pages said in git before they were changed.

An update is found by comparing a page with its last commit. Git is only read, never changed. Without git, or outside a
repository, nothing counts as changed, and the site is built anyway.
"""

import io
import os
import subprocess
from collections import Counter
from collections.abc import Iterator
from functools import cached_property
from pathlib import Path
from uuid import uuid4

from ssss.common.md import meta_of, parse_date, parse_moment, without_byte_order_mark
from ssss.render import Visible

OLD, NEW = 0, 1
A_FILE = b"100"
ONE_COMMIT = "this clone has only the last commit. Get two, for example with fetch-depth: 2 in actions/checkout"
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
        self.__trouble = ""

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

        A page that the commit gave another name counts as changed, if it can be recognised by its ``Date``.

        Returns:
            The older text by source file as it is called now, for the pages that the last commit changed. Empty if it changed
            none, or if there is no commit before it.
        """
        commits = "HEAD^", "HEAD"
        removed = _only_visible(self.__pages("D", OLD, *commits))
        added = _only_visible(self.__pages("A", NEW, *commits)) if removed else {}
        return _before_new_name(removed, added) | self.__pages("M", OLD, *commits)

    def last_moment(self) -> str:
        """Find when the last commit was made.

        It is the last commit of the whole repository, also if it didn't change the source directory.

        Returns:
            The date and time with a time zone, in ISO form. Empty if there is no commit.
        """
        return "".join(self.__git("rev-list", "-1", "--format=%cI", "HEAD", "--").decode().split()[-1:])

    def why_unknown(self, names) -> str:
        """Tell why nobody can say if the last commit changed some pages.

        Ask it last, since it also tells if git couldn't answer an earlier question. Symbolic links count as missing, and so
        do files behind them or in another repository, and names with a line break, since a change in them isn't seen.

        Args:
            names: The source files of the pages.

        Returns:
            The reason, such as what git said when it failed. Empty if git has all the pages and could compare them, if there
            is no commit before the last one, or if there are no pages.
        """
        if not names:
            return ""
        listed, trouble = _ask_git(self.__directory, ("ls-tree", "-r", "-z", "HEAD"))
        entries = (entry.partition(b"\t") for entry in listed.split(b"\0"))
        known = {os.fsdecode(name) for about, _, name in entries if about.startswith(A_FILE) and b"\n" not in name}
        missing = sorted(set(names) - known)
        if trouble or missing:
            return trouble or missing[0] + " isn't in the last commit"
        if not parse_moment(self.last_moment()):
            return "git can't tell when the last commit was made"
        if self.__git("rev-parse", "--quiet", "--verify", "HEAD^"):
            links = sorted(set(names) & {self.__name(path) for path, _ in self.__files("T", NEW, "HEAD^", "HEAD")})
            return self.__trouble or (links[0] + " was a symbolic link before the last commit" if links else "")
        is_shallow = self.__git("rev-parse", "--is-shallow-repository").strip() == b"true"
        return ONE_COMMIT if is_shallow else ""

    def log(self) -> list[Path]:
        """Find the file that git writes in when something is committed, or when another commit is checked out.

        Returns:
            The path of the file, alone in a list. It may not exist yet. Empty if the source directory isn't in a repository.
        """
        path = self.__git("rev-parse", "--git-path", "logs/HEAD").rstrip(b"\n")
        return [Path(self.__directory, os.fsdecode(path))] if path else []

    @cached_property
    def __changed(self):
        """Read the committed text of every page that isn't as in the last commit.

        Returns:
            The text by source file. Changes that are staged count too.
        """
        return self.__pages("M", OLD, "HEAD")

    def __pages(self, kind, side, *commits) -> dict[str, str]:
        """Read what pages said in a commit, for those that were changed, removed or added.

        The text is what git would write in the source directory, for example with other line endings than in the repository.
        Otherwise a page that nobody touched could look changed. All pages are asked for at once, since starting git for each
        would be slow.

        Args:
            kind: The letter that git has for the change: ``M`` for changed, ``D`` for removed and ``A`` for added.
            side: ``OLD`` to read what the pages said before the change, ``NEW`` for what they said after it.
            *commits: The commits before and after the change. With only one, it is compared with the files on the disk.

        Returns:
            The text by source file. A file with a line break in its name is left out, since git is asked with one name on each
            line.
        """
        asked = {self.__name(path): blob + b" " + path.lstrip(b" \t") for path, blob in self.__files(kind, side, *commits)
                 if b"\n" not in path and self.__is_page(self.__name(path))}
        if not asked:
            return {}
        mark = uuid4().hex
        answer = self.__need("cat-file", "--filters", "--batch=" + mark + "%(objectname) %(rest)",
                             asked=b"\n".join(asked.values()) + b"\n")
        found = {about: page[:-1] for about, _, page in (part.partition(b"\n") for part in answer.split(mark.encode())[1:])}
        for name in (name for name, about in asked.items() if about not in found):
            self.__trouble = self.__trouble or "git doesn't have the older text of " + name
        return {name: self.__text(found[about]) for name, about in asked.items() if about in found}

    @cached_property
    def __here(self) -> bytes:
        """Find where the source directory is in the repository.

        Returns:
            Its path from the top, with a slash at the end. Empty if it is the top.
        """
        return self.__git("rev-parse", "--show-prefix").rstrip(b"\n")

    def __name(self, path) -> str:
        """Name a file as the pages of the site are named.

        Args:
            path: Its path from the top of the repository.

        Returns:
            Its path from the source directory.
        """
        return os.fsdecode(path[len(self.__here):])

    def __files(self, kind, side, *commits) -> Iterator[tuple[bytes, bytes]]:
        """List the files in the source directory that are different.

        Args:
            kind: The letter that git has for the change, as in ``__pages``, or ``T`` for another type of file.
            side: ``OLD`` or ``NEW``.
            *commits: The commits to compare, as in ``__pages``.

        Returns:
            The path of each file, counted from the top of the repository, and the id of its content on that side. Symbolic
            links are left out.
        """
        listed = self.__need("-c", "diff.relative=false", "diff", "--raw", "--no-abbrev", "--no-renames",
                             "--diff-filter=" + kind, "-z", *commits, "--", ".").split(b"\0")
        described = ((path, about[1:].split()) for about, path in zip(listed[::2], listed[1::2]))
        return ((path, about[2 + side]) for path, about in described if about[side].startswith(A_FILE))

    def __text(self, page) -> str:
        """Make the text of a page from what git gives, in the same way as it is read from the disk.

        Args:
            page: The content, as bytes.

        Returns:
            The text, without a byte order mark and with one kind of line endings. Bytes that aren't right in the encoding
            become a mark for unknown letters, so that an old mistake doesn't stop the build.
        """
        return without_byte_order_mark(io.StringIO(page.decode(self.__encoding, "replace"), newline=None).read())

    def __need(self, *arguments, asked=None) -> bytes:
        """Ask git for something that is needed to know what has changed. The first failure is remembered.

        Args:
            asked: What git gets to read, as bytes, or ``None``.
            *arguments: What git shall do.

        Returns:
            What git answers. Empty if it fails.
        """
        answer, trouble = _ask_git(self.__directory, arguments, asked)
        self.__trouble = self.__trouble or trouble
        return answer

    def __git(self, *arguments) -> bytes:
        """Ask git for something that it may not have.

        Args:
            *arguments: What git shall do.

        Returns:
            What git answers. Empty if it fails.
        """
        return _ask_git(self.__directory, arguments)[0]


def _ask_git(directory, arguments, asked=None) -> tuple[bytes, str]:
    """Run git.

    Args:
        directory: Where to run it.
        arguments: What git shall do, as a sequence.
        asked: What git gets to read, as bytes, or ``None``.

    Returns:
        What git answers, and why it failed. One of them is empty. It fails if it isn't installed, or if the directory isn't in
        a repository.
    """
    try:
        return subprocess.run(["git", "--no-optional-locks", *arguments], cwd=directory, check=True, capture_output=True,
                              env=_environment(), input=asked).stdout, ""
    except subprocess.CalledProcessError as e:
        return b"", e.stderr.decode("utf-8", "replace").strip() or str(e)
    except OSError as e:
        return b"", str(e)


def _only_visible(pages) -> dict[str, str]:
    """Leave out drafts and other files that aren't published.

    Args:
        pages: The text of each page by source file.

    Returns:
        The pages without a name or directory that starts with ``_`` or a dot.
    """
    return {name: page for name, page in pages.items() if Visible().is_satisfied_by(name)}


def _before_new_name(removed, added) -> dict[str, str]:
    """Find pages that got another name.

    git can guess it from the text, but that takes two posts that are much alike for the same one. The ``Date`` follows a page.

    Args:
        removed: The text of each page that was removed, by source file.
        added: The text of each page that was added.

    Returns:
        The older text by the new name, for pages that have the same ``Date`` as a removed one.
    """
    old, new = _only_ones_by_date(removed), _only_ones_by_date(added)
    return {new[date]: removed[old[date]] for date in old.keys() & new.keys()}


def _only_ones_by_date(pages) -> dict[str, str]:
    """Find the pages that can be recognised by their ``Date``.

    Args:
        pages: The text of each page by source file.

    Returns:
        The source file by the date as it is written. Pages without a date are left out, and so are those that share one.
    """
    dates = {name: meta_of(page).get("date") for name, page in pages.items()}
    count = Counter(dates.values())
    return {date: name for name, date in dates.items() if count[date] == 1 and parse_date(date)}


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
