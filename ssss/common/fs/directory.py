# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Directories: empty them, find files in them, and tell what ssss has built.

A directory that ssss has built holds two files that show it, ``.ssss`` and ``robots.txt``. Only such a directory may be
emptied before a build, so that nobody loses files that ssss didn't make.
"""

import os
from pathlib import Path

from ssss.common.application import application_name

MARK_OF_BUILD = ".ssss"
IN_EVERY_BUILD = "robots.txt"
NEVER_BUILT = (".git", MARK_OF_BUILD)


def make_empty(dir_path, keep=()):
    """Remove everything in a directory, but not the directory itself.

    A symbolic link in it is removed, and what the link leads to is left alone.

    Args:
        dir_path: The directory. Nothing happens if there is none, or if it is a file.
        keep: Names at the top of the directory that stay, with all they hold.

    Raises:
        OSError: If something can't be removed.
    """
    if os.path.isdir(dir_path):
        for entry in Path(dir_path).iterdir():
            if entry.name in keep:
                continue
            if entry.is_dir() and not entry.is_symlink():
                make_empty(entry)
                entry.rmdir()
            else:
                entry.unlink()


def is_marked_as_build(directory) -> bool:
    """Tell if ssss built what a directory holds.

    Args:
        directory: The directory.

    Returns:
        True if both files that every build has are there.
    """
    return all(Path(directory, name).is_file() for name in (MARK_OF_BUILD, IN_EVERY_BUILD))


def files_of_build(directory, pattern="*") -> list[Path]:
    """List the files of a built site, at any depth.

    Args:
        directory: Where the site is built.
        pattern: What the name of a file must be like, such as ``*.html``.

    Returns:
        The files, in no certain order. ``.git`` and the mark of ssss aren't part of the site, and are left out.
    """
    return [path for path in Path(directory).rglob(pattern)
            if path.is_file() and path.relative_to(directory).parts[0] not in NEVER_BUILT]


def have_write_permission(dir_path) -> bool:
    """Tell if new files can be made in a directory.

    Args:
        dir_path: The directory.

    Returns:
        True if this user may both open the directory and write in it.
    """
    return os.access(dir_path, os.X_OK | os.W_OK)


def get_user_home_directory() -> str:
    """Find the home directory of this user.

    Returns:
        Its full path.
    """
    return os.path.expanduser("~")


def get_user_config_directory() -> str:
    """Name the directory in the user's home where ``ssss.yml`` can be, for one who has a single site.

    Returns:
        The full path of ``~/.ssss``. It may not exist.
    """
    return get_user_home_directory() + "/." + application_name()


def get_current_directory() -> str:
    """Find the directory where ssss is run.

    Returns:
        Its full path.
    """
    return os.getcwd()


def get_full_path(path) -> str:
    """Make a path full, counted from the directory where ssss is run.

    Args:
        path: A path. ``None``, an empty text and ``.`` are the current directory.

    Returns:
        The full path, without ``.`` and ``..``.

    Example:
        >>> get_full_path("/sites/../site/source")
        '/site/source'
    """
    if path is None or path == "" or path == ".":
        path = get_current_directory()
    return os.path.abspath(path)


def holds(directory, path) -> bool:
    """Tell if a path is a certain directory, or somewhere inside it.

    Both the path as written and the place it leads to are tried, since a symbolic link can lead into the directory.

    Args:
        directory: The directory.
        path: The path to look for. It doesn't have to exist.

    Returns:
        True if the path is the directory itself, or inside it at any depth.

    Example:
        >>> holds("/site/build", "/site/build/blog"), holds("/site/build", "/site/build-old")
        (True, False)
    """
    real_directory = os.path.realpath(directory)
    return any(Path(place).is_relative_to(real_directory) for place in (os.path.abspath(path), os.path.realpath(path)))


def create_directory_if_not_exists(dir_path):
    """Make a directory, and those above it, unless something with that name is there.

    Args:
        dir_path: The directory. If it is a file, nothing happens and nothing is raised.

    Raises:
        OSError: If it can't be made, for example because one of those above it is a file.
    """
    if not os.path.exists(dir_path):
        os.makedirs(dir_path)
