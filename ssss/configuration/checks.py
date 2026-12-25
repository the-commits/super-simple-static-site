# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import logging
import os
import re
from pathlib import Path, PurePosixPath

from ssss.common.application.variables import (
    application_default_blog_url,
    application_default_output_extension,
    application_special_files,
)
from ssss.common.fs.directory import holds

logger = logging.getLogger(__name__)

TEXT_COUNTS_AS = {"followlinks": "yes", "clean_urls": "no", "agent_ready": "no", "seo": "yes"}
ADDRESS_WITH_A_PATH = re.compile(r"[^/]*//[^/]+/+[^/]")


def refuse_wrong_kinds(settings):
    for name in ("source", "output", "data"):
        if not isinstance(settings.get(name) or "", str):
            raise ValueError(name + " must be text, not " + str(settings[name]))
    language = settings["site"].get("language")
    if language is not None and not isinstance(language, str):
        raise ValueError('language must be text. Norwegian needs quotes: "no"')


def refuse_invalid_pattern(pattern):
    try:
        re.compile(pattern)
    except re.error as e:
        raise ValueError("data is no regular expression: " + pattern + ": " + str(e)) from e


def refuse_unknown_encoding(encoding):
    try:
        "".encode(encoding)
    except LookupError as e:
        raise ValueError("encoding is unknown: " + encoding) from e


def warn_about_subdirectory(url):
    if ADDRESS_WITH_A_PATH.match(str(url)):
        logger.warning("url %s is not the root of its host. The links and stylesheets of the templates only work there.", url)


def warn_about_yes_and_no_in_quotes(settings):
    for name, meaning in TEXT_COUNTS_AS.items():
        written = (settings | {"seo": settings["site"].get("seo")}).get(name)
        if written and isinstance(written, str):
            logger.warning("%s: %r is text, and counts as %s. Write yes or no without quotes", name, written, meaning)


def refuse_unusable_dates(chosen):
    if set(chosen) - {"published", "updated"} or not all(isinstance(value, bool | None) for value in chosen.values()):
        raise ValueError("dates must say yes or no to published and updated, without quotes, not " + str(chosen))


def refuse_missing_source(searchpath):
    if not os.path.isdir(searchpath):
        raise ValueError("source directory not found: " + searchpath)


def refuse_output_that_holds_sources(output, searchpath, settings_file):
    if holds(output, searchpath) or holds(output, settings_file):
        raise ValueError("output " + output + " is emptied before every build, but holds the source files or "
                         + os.path.basename(settings_file) + ". Give it a directory of its own.")


def refuse_taken_blog_url(url, searchpath):
    directory = os.path.join(searchpath, url.lstrip("/"))
    if url != application_default_blog_url() and os.path.exists(directory):
        raise ValueError("blog_url " + url + " is taken by the source directory " + directory)
    path = PurePosixPath(url.lstrip("/"))
    for part in (path, *path.parents[:-1]):
        if _is_built_as_a_file(part, searchpath):
            raise ValueError("blog_url " + url + " is taken by the file " + part.as_posix())


def _is_built_as_a_file(path, searchpath) -> bool:
    source = Path(searchpath) / path
    is_page = path.suffix == application_default_output_extension() and source.with_suffix(".md").is_file()
    return is_page or source.is_file() or path.as_posix() in application_special_files()
