# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Write the files of a new site, and copies of the shared templates and stylesheets to change.

A file that exists is never overwritten without a yes.
"""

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
    """Write ``ssss.yml`` for a new site.

    Args:
        file: Where to write it, as a full ``Path``. Directories above it are made if they are missing. If the file exists, it
            is only overwritten after a yes, and is otherwise left as it is.
        seo: False turns off the tags for search engines and social media in the settings.

    Raises:
        NotADirectoryError: If a file has the name of the directory.
        PermissionError: If this user may not make files in the directory.
        OSError: If the file can't be written for another reason.
    """
    if file.parent.is_file():
        raise NotADirectoryError(str(file.parent) + " is a file, not a directory")
    create_directory_if_not_exists(file.parent)
    if not have_write_permission(file.parent):
        raise PermissionError("No write permission for configuration directory " + str(file.parent))
    if not file.exists() or confirm_overwrite(str(file)):
        with open(file, "w", encoding="utf-8") as text:
            yaml.dump(application_starter_config_data(seo=seo), text)


def create_structure(config):
    """Make the directories of a site: the output, the source, and those for templates and the blog in it.

    It is also done before every ordinary build, so that a site where some are missing can be built.

    Args:
        config: The settings of the build. Directories that exist are left as they are.

    Raises:
        OSError: If a directory can't be made.
    """
    create_directory_if_not_exists(config["outpath"])
    for directory in ("", application_default_template_path(), application_default_blog_directory()):
        create_directory_if_not_exists(os.path.join(config["searchpath"], directory))


def create_content(config):
    """Write the first pages of a new site, and a copy of the stylesheet with its colours and fonts.

    Args:
        config: The settings of the build. The files are written in the source, after a question for each that exists.

    Raises:
        OSError: If a file can't be written.
        UnicodeEncodeError: If the encoding of the site lacks a letter in a file.
    """
    for name, content in content_of_a_new_site().items():
        _write_source(config, name, content)
    _write_source(config, application_default_theme(), read_shared_file(application_default_theme()))


def customize(config, chosen):
    """Copy a shared template or stylesheet to the source, where the site uses it instead of the one in ssss.

    Args:
        config: The settings of the build.
        chosen: The name of the file, such as ``blog.j2`` or ``static/css/theme.css``. ``_templates/`` may be left out. An
            empty text copies nothing, and prints the names of all files.

    Raises:
        OSError: If the file can't be written.
        UnicodeEncodeError: If the encoding of the site lacks a letter in the file.
        ValueError: If ssss has no such file. The message lists those it has.
    """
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
    """List the files that can be copied to a site.

    Returns:
        Their names on one line each, without ``_templates/``.
    """
    return "\n".join(name.removeprefix(application_default_template_path()) for name in shared_files())


def _write_source(config, name, content) -> bool:
    """Write a file in the source, unless one is there and the person wants to keep it.

    Args:
        config: The settings of the build.
        name: The name of the file, from the source. Directories above it are made if they are missing.
        content: The text to write.

    Returns:
        True if the file is written, and False if the answer was no.

    Raises:
        OSError: If the file can't be written.
        UnicodeEncodeError: If the encoding of the site lacks a letter in the text.
    """
    path = os.path.join(config["searchpath"], name)
    if os.path.exists(path) and not confirm_overwrite(path):
        return False
    create_directory_if_not_exists(os.path.dirname(path))
    with open(path, "w", encoding=config["encoding"]) as file:
        file.write(content)
    return True
