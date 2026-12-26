# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Check the files that a plugin wants to add to the built site."""

from pathlib import PurePosixPath, PureWindowsPath

REFUSED = {".", "..", ".git"}


def checked_files(files, origin) -> dict:
    """Refuse files that aren't inside the built site, or that aren't text or bytes.

    Args:
        files: What the plugin gave.
        origin: The ``Origin`` of the plugin, for the message.

    Returns:
        The files: a text or bytes for each path.

    Raises:
        ValueError: If one can't be used.
    """
    if not isinstance(files, dict):
        raise ValueError(str(origin) + ": files must return the content of each file by its path, not " + type(files).__name__)
    for name, content in files.items():
        if not _is_inside(name):
            raise ValueError(str(origin) + ": " + repr(name) + " can't be a file in the site. "
                             "Write a path such as data/tea.json")
        if not isinstance(content, str | bytes):
            raise ValueError(str(origin) + ": " + name + " must be text or bytes, not " + type(content).__name__)
    return files


def _is_inside(name) -> bool:
    r"""Tell if a path is that of a file inside the directory that it is counted from.

    A ``.git`` there is kept between builds, and what is written in it can be run by git. So no file may be in it.

    Args:
        name: The path.

    Returns:
        True if it is, in every operating system.

    Example:
        >>> [_is_inside(name) for name in ("data/tea.json", "../tea.json", "/tea.json", "a//b", "C:tea", "a\\b", "")]
        [True, False, False, False, False, False, False]
    """
    if not isinstance(name, str) or "\\" in name or not name.isprintable() or PureWindowsPath(name).drive:
        return False
    return name == PurePosixPath(name).as_posix() and not name.startswith("/") and not REFUSED & {*name.lower().split("/")}
