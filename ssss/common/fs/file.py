# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import os
import shutil
import tempfile
from pathlib import Path

from ssss.common.application import application_name
from ssss.common.fs.directory import get_user_config_directory, get_current_directory


def find_config() -> str:
    found = search_config_in_dirs()
    if found is not None:
        return found
    else:
        raise FileNotFoundError("No configuration file found. Make one with ssss --init, or a whole site with ssss --scaffold")


def application_config_file_extension() -> list[str]:
    return [".yml", ".yaml"]


def search_config_in_dir(directory) -> str | None:
    for ext in application_config_file_extension():
        if os.path.exists(
            directory + "/" + application_name() + ext
        ) and os.path.isfile(directory + "/" + application_name() + ext):
            return os.path.abspath(directory + "/" + application_name() + ext)
    return None


def search_config_in_dirs() -> str | None:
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
    file = Path(os.path.realpath(path))
    has_one_name = file.stat().st_nlink == 1
    if not (has_one_name and os.access(file, os.W_OK) and _replace(file, content)):
        _overwrite_in_place(file, content)


def _replace(file, content) -> bool:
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
    owner = original.stat()
    os.chown(copy, owner.st_uid, owner.st_gid)
    shutil.copystat(original, copy)
    if _marks(copy) != _marks(original):
        raise PermissionError("Not the same readers as " + str(original))
    os.utime(copy)


def _marks(file) -> list[str]:
    return sorted(os.listxattr(file)) if hasattr(os, "listxattr") else []


def _overwrite_in_place(path, content):
    with open(path, "r+b", buffering=0) as file:
        before = file.read()
        try:
            _write_all(file, content)
        except BaseException:
            _write_all(file, before)
            raise


def _write_all(file, content):
    file.seek(0)
    while content:
        content = content[file.write(content):]
    file.truncate()
