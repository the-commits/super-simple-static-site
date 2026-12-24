# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import os

import yaml

from ssss.common.application.variables import (
    application_default_blog_directory,
    application_default_template_file,
    application_default_template_path,
    application_default_theme,
    application_starter_config_data,
    content_of_a_new_site,
    read_shared_file,
    shared_files,
)
from ssss.common.fs.directory import create_directory_if_not_exists, have_write_permission
from ssss.common.io import confirm_overwrite


def write_starter_settings(file, seo):
    if file.is_dir():
        raise IsADirectoryError(str(file) + " is a directory. Name a file in it, such as " + str(file / "ssss.yml"))
    if file.parent.is_file():
        raise NotADirectoryError(str(file.parent) + " is a file, not a directory")
    create_directory_if_not_exists(file.parent)
    if not have_write_permission(file.parent):
        raise PermissionError("No write permission for configuration directory " + str(file.parent))
    if not file.exists() or confirm_overwrite(str(file)):
        with open(file, "w", encoding="utf-8") as text:
            yaml.dump(application_starter_config_data(seo=seo), text)


def create_structure(config):
    create_directory_if_not_exists(config["outpath"])
    for directory in ("", application_default_template_path(), application_default_blog_directory()):
        create_directory_if_not_exists(os.path.join(config["searchpath"], directory))


def create_content(config):
    for name, content in content_of_a_new_site().items():
        _write_source(config, name, content)
    _write_source(config, application_default_theme(), read_shared_file(application_default_theme()))


def customize(config, chosen):
    if not chosen:
        print(_shared_names())
        return
    name = next((name for name in (chosen, application_default_template_path() + chosen) if name in shared_files()), None)
    if name is None:
        raise ValueError("ssss has no file " + chosen + " to customize. It has:\n" + _shared_names())
    if _write_source(config, name, read_shared_file(name)):
        print("Wrote " + os.path.relpath(os.path.join(config["searchpath"], name)))
    if name == application_default_template_file():
        print("It is the layout of every page that has no layout of your own, also of the blog.")


def _shared_names() -> str:
    return "\n".join(name.removeprefix(application_default_template_path()) for name in shared_files())


def _write_source(config, name, content) -> bool:
    path = os.path.join(config["searchpath"], name)
    if os.path.exists(path) and not confirm_overwrite(path):
        return False
    create_directory_if_not_exists(os.path.dirname(path))
    with open(path, "w", encoding=config["encoding"]) as file:
        file.write(content)
    return True
