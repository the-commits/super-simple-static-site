# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import os
from pathlib import Path

from ssss.common.application import application_name

MARK_OF_BUILD = ".ssss"
IN_EVERY_BUILD = "robots.txt"
NEVER_BUILT = (".git", MARK_OF_BUILD)


def make_empty(dir_path, keep=()):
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
    return all(Path(directory, name).is_file() for name in (MARK_OF_BUILD, IN_EVERY_BUILD))


def files_of_build(directory, pattern="*") -> list[Path]:
    return [path for path in Path(directory).rglob(pattern)
            if path.is_file() and path.relative_to(directory).parts[0] not in NEVER_BUILT]


def have_write_permission(dir_path) -> bool:
    return os.access(dir_path, os.X_OK | os.W_OK)


def get_user_home_directory() -> str:
    return os.path.expanduser("~")


def get_user_config_directory() -> str:
    return get_user_home_directory() + "/." + application_name()


def get_current_directory() -> str:
    return os.getcwd()


def get_full_path(path) -> str:
    if path is None or path == "" or path == ".":
        path = get_current_directory()
    return os.path.abspath(path)


def holds(directory, path) -> bool:
    real_directory = os.path.realpath(directory)
    return any(Path(place).is_relative_to(real_directory) for place in (os.path.abspath(path), os.path.realpath(path)))


def create_directory_if_not_exists(dir_path):
    if not os.path.exists(dir_path):
        os.makedirs(dir_path)
