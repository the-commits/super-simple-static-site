# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Files: find ``ssss.yml``, and write in a file without the risk of losing it."""

import os
import shutil
import tempfile
from pathlib import Path

from ssss.common.application import application_name
from ssss.common.fs.directory import get_user_config_directory, get_current_directory


def find_config() -> str:
    """Find the settings when ``--config`` doesn't name them.

    Returns:
        The full path of the file. See ``search_config_in_dirs`` for where it can be.

    Raises:
        FileNotFoundError: If there is none.
    """
    found = search_config_in_dirs()
    if found is not None:
        return found
    else:
        raise FileNotFoundError("No configuration file found. Make one with ssss --init, or a whole site with ssss --scaffold")


def application_config_file_extension() -> list[str]:
    """List the endings that the file with the settings can have.

    Returns:
        The endings with their dots. The first is used for new files, and is also looked for first.
    """
    return [".yml", ".yaml"]


def search_config_in_dir(directory) -> str | None:
    """Look for the settings in one directory.

    Args:
        directory: The path of the directory, as text.

    Returns:
        The full path of ``ssss.yml``, or else of ``ssss.yaml``. ``None`` if neither is a file there.
    """
    for ext in application_config_file_extension():
        if os.path.exists(
            directory + "/" + application_name() + ext
        ) and os.path.isfile(directory + "/" + application_name() + ext):
            return os.path.abspath(directory + "/" + application_name() + ext)
    return None


def search_config_in_dirs() -> str | None:
    """Look for the settings where ssss is run, and then in ``~/.ssss``.

    Returns:
        The full path of the first file found, or ``None``.
    """
    directories = [
        get_current_directory(),
        get_user_config_directory(),
    ]

    for directory in directories:
        found = search_config_in_dir(directory)
        if found is not None:
            return found
    return None


def overwrite_file(path, content):
    """Change what a file holds, so that a stop halfway doesn't destroy it.

    It is for the files that people wrote. The file is replaced whole, by a finished copy, if that can be done. Otherwise it is
    written in place, and gets its old content back if that fails. In place is for a file with more than one name (hard links),
    which would lose the others if it was replaced, and for a directory where no new file can be made.

    Args:
        path: The file, which must exist. A symbolic link stays a link, and the file that it leads to is changed.
        content: The new content, as bytes.

    Raises:
        OSError: If the file is missing or can't be written.
    """
    file = Path(os.path.realpath(path))
    has_one_name = file.stat().st_nlink == 1
    if not (has_one_name and os.access(file, os.W_OK) and _replace(file, content)):
        _overwrite_in_place(file, content)


def _replace(file, content) -> bool:
    """Put a finished copy in the place of a file, so that no one ever sees half of it.

    The copy is first made beside the file, with a hidden name that no other file has.

    Args:
        file: The file, as a ``Path``.
        content: The new content, as bytes.

    Returns:
        True if the file is replaced. False if the copy can't be made or be like the file, and then the file is as before.

    Raises:
        OSError: If the copy can't be removed.
    """
    try:
        descriptor, name = tempfile.mkstemp(dir=file.parent, prefix=".", suffix=".ssss")
    except OSError:
        return False
    beside = Path(name)
    try:
        with open(descriptor, "wb") as copy:
            copy.write(content)
        _be_like(file, beside)
        os.replace(beside, file)
        return True
    except OSError:
        return False
    finally:
        beside.unlink(missing_ok=True)


def _be_like(original, copy):
    """Give a copy the owner, the permissions and the other marks of a file.

    The time of the last change isn't copied. It is now, so that other programs see that the file has changed.

    Args:
        original: The file to be like, as a ``Path``.
        copy: The file that gets the marks.

    Raises:
        PermissionError: If the copy has marks that the file lacks, from the rules of its directory. Others could read it then.
        OSError: If this user may not do it, for example because someone else owns the file.
    """
    owner = original.stat()
    os.chown(copy, owner.st_uid, owner.st_gid)
    shutil.copystat(original, copy)
    if _marks(copy) != _marks(original):
        raise PermissionError("Not the same readers as " + str(original))
    os.utime(copy)


def _marks(file) -> list[str]:
    """List the names of the extra marks of a file, such as rules for who may read it (ACL).

    Args:
        file: The file.

    Returns:
        The names, in order. Empty where the system has no such marks.
    """
    return sorted(os.listxattr(file)) if hasattr(os, "listxattr") else []


def _overwrite_in_place(path, content):
    """Write in the file itself, and put the old content back if that is interrupted.

    Args:
        path: The file, which must exist.
        content: The new content, as bytes.

    Raises:
        OSError: If the file can't be read or written.
    """
    with open(path, "r+b", buffering=0) as file:
        before = file.read()
        try:
            _write_all(file, content)
        except BaseException:
            _write_all(file, before)
            raise


def _write_all(file, content):
    """Replace all that an open file holds.

    A file without a buffer may write only a part each time, so it is asked until nothing is left.

    Args:
        file: The file, open for writing bytes, without a buffer.
        content: The new content, as bytes.

    Raises:
        OSError: If the disk is full, or the file can't be written for another reason.
    """
    file.seek(0)
    while content:
        content = content[file.write(content):]
    file.truncate()
