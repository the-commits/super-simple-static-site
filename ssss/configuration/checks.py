# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import codecs
import os
import re
from pathlib import Path, PurePosixPath

from ssss.common.application.variables import (
    application_default_blog_url,
    application_default_output_extension,
    application_special_files,
)
from ssss.common.fs.directory import holds


def refuse_wrong_kinds(settings):
    for name in ("source", "output", "data"):
        if not isinstance(settings.get(name) or "", str):
            raise ValueError(name + " must be text, not " + str(settings[name]))


def refuse_invalid_pattern(pattern):
    try:
        re.compile(pattern)
    except re.error as e:
        raise ValueError("data is no regular expression: " + pattern + ": " + str(e)) from e


def refuse_unknown_encoding(encoding):
    try:
        codecs.lookup(encoding)
    except LookupError as e:
        raise ValueError("encoding is unknown: " + encoding) from e


def refuse_missing_source(searchpath):
    if not os.path.isdir(searchpath):
        raise ValueError("source directory not found: " + searchpath)


def refuse_output_that_holds_sources(output, searchpath, settings_file):
    if holds(output, searchpath) or holds(output, settings_file):
        raise ValueError("output " + output + " is emptied before every build, but holds the source files or "
                         + os.path.basename(settings_file) + ". Give it a directory of its own.")

    if holds(searchpath, output) and _has_files(output) and not _is_built_by_ssss(output):
        raise ValueError("output " + output + " is emptied before every build, but is inside the source directory and "
                         "holds files that ssss did not build. Empty it yourself, or give it a directory of its own.")


def refuse_taken_blog_url(url, searchpath):
    directory = os.path.join(searchpath, url.lstrip("/"))
    if url != application_default_blog_url() and os.path.exists(directory):
        raise ValueError("blog_url " + url + " is taken by the source directory " + directory)
    path = PurePosixPath(url.lstrip("/"))
    for part in (path, *path.parents[:-1]):
        if _is_built_as_a_file(part, searchpath):
            raise ValueError("blog_url " + url + " is taken by the file " + part.as_posix())


def _has_files(directory) -> bool:
    return any(files for _, _, files in os.walk(directory))


def _is_built_by_ssss(directory) -> bool:
    return os.path.isfile(os.path.join(directory, "robots.txt"))


def _is_built_as_a_file(path, searchpath) -> bool:
    source = Path(searchpath) / path
    is_page = path.suffix == application_default_output_extension() and source.with_suffix(".md").is_file()
    return is_page or source.is_file() or path.as_posix() in application_special_files()
