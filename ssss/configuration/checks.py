# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Refuse settings that can't work, before the output is emptied.

An error that comes later, when the pages are made, leaves the person without a site. The messages name the setting and what is
wrong with it. A function that starts with ``refuse`` raises ``ValueError``, and one that starts with ``warn`` lets the build
go on.
"""

import logging
import os
import re
from difflib import get_close_matches
from pathlib import Path, PurePosixPath

from ssss.common.application.variables import (
    application_default_blog_url,
    application_default_output_extension,
    application_special_files,
    application_starter_config_data,
)
from ssss.common.io import can_make_smaller_images
from ssss.common.fs.directory import holds

logger = logging.getLogger(__name__)

SETTINGS = ("source", "output", "data", "encoding", "followlinks", "clean_urls", "dates", "agent_ready", "plugins",
            "images", "site")
IMAGES = ("lazy", "sizes")
MORE_UNDER_SITE = ("content_signal", "icon", "icon_sizes", "image_height", "image_width", "locale", "me", "touch_icon")
ALMOST_THE_SAME = 0.8
TEXT_COUNTS_AS = {"followlinks": "yes", "clean_urls": "no", "agent_ready": "no", "seo": "yes"}
ADDRESS_WITH_A_PATH = re.compile(r"[^/]*//[^/]+/+[^/]")


def refuse_wrong_kinds(settings):
    """Refuse settings that YAML has read as something else than text.

    Args:
        settings: All settings. ``source``, ``output``, ``data`` and the ``language`` of ``site`` are checked. Those that are
            missing or blank are fine. So is ``no`` for the first three, which then get their default values.

    Raises:
        ValueError: If one of them isn't text. ``language: no`` is the most likely, since YAML reads it as False.
    """
    for name in ("source", "output", "data"):
        if not isinstance(settings.get(name) or "", str):
            raise ValueError(name + " must be text, not " + str(settings[name]))
    language = settings["site"].get("language")
    if language is not None and not isinstance(language, str):
        raise ValueError('language must be text. Norwegian needs quotes: "no"')


def warn_about_unknown_names(settings):
    """Warn about settings that ssss doesn't have, since they do nothing, and tell which name was meant if it is almost right.

    Names under ``site`` are never warned about, since a site may have its own there for its templates. Neither are names that
    start with ``x-``. They are for parts that are used in other places in the file, as in other programs that read YAML.

    Args:
        settings: All settings. Names that aren't text, such as a number, are left out.
    """
    under_site = (*application_starter_config_data(seo=False)["site"], *MORE_UNDER_SITE)
    meant = {name: name + " under site" for name in under_site} | {name: name for name in SETTINGS}
    for name in (name for name in settings if isinstance(name, str) and not name.startswith("x-")):
        if name not in SETTINGS:
            nearest = get_close_matches(name.lower(), meant, n=1, cutoff=ALMOST_THE_SAME)
            hint = ". Did you mean " + meant[nearest[0]] + "?" if nearest else ""
            logger.warning("%s isn't a setting, so it does nothing%s", name, hint)


def refuse_invalid_pattern(pattern):
    """Refuse a ``data`` that isn't a regular expression.

    Args:
        pattern: The setting, as text.

    Raises:
        ValueError: If Python can't read it.
    """
    try:
        re.compile(pattern)
    except re.error as e:
        raise ValueError("data is no regular expression: " + pattern + ": " + str(e)) from e


def refuse_unknown_encoding(encoding):
    """Refuse an ``encoding`` that Python can't write text in.

    Args:
        encoding: The name of the encoding, as text.

    Raises:
        ValueError: If there is none with that name, or if it isn't for text, such as ``hex``.
    """
    try:
        "".encode(encoding)
    except LookupError as e:
        raise ValueError("encoding is unknown: " + encoding) from e


def warn_about_subdirectory(url):
    """Warn if the site has a directory after its host, such as ``https://example.com/tea``.

    The templates link from the root of the host, so their links and stylesheets would lead to the wrong place.

    Args:
        url: The address of the site. A slash after the host is no directory.
    """
    if ADDRESS_WITH_A_PATH.match(str(url)):
        logger.warning("url %s is not the root of its host. The links and stylesheets of the templates only work there.", url)


def warn_about_yes_and_no_in_quotes(settings):
    """Warn if a yes or no is written in quotes, since it then is text and may mean the opposite.

    The settings are ``followlinks``, ``clean_urls`` and ``agent_ready``, and ``seo`` of ``site``. The warning says what the
    text counts as. An empty text gives no warning.

    Args:
        settings: All settings.
    """
    for name, meaning in TEXT_COUNTS_AS.items():
        written = (settings | {"seo": settings["site"].get("seo")}).get(name)
        if written and isinstance(written, str):
            logger.warning("%s: %r is text, and counts as %s. Write yes or no without quotes", name, written, meaning)


def refuse_unusable_dates(chosen):
    """Refuse ``dates`` that don't say yes or no.

    Args:
        chosen: The setting: ``published`` and ``updated``, each with True, False or ``None``. Both may be missing.

    Raises:
        ValueError: If there is another name, or another value, such as ``"yes"`` in quotes.
    """
    if set(chosen) - {"published", "updated"} or not all(isinstance(value, bool | None) for value in chosen.values()):
        raise ValueError("dates must say yes or no to published and updated, without quotes, not " + str(chosen))


def refuse_unusable_images(chosen):
    """Refuse ``images`` with an unknown name, or with something that can't be used.

    Args:
        chosen: The setting. It may be empty.

    Raises:
        ValueError: If something can't be used, or if ``sizes`` needs a library that isn't installed.
    """
    for name in chosen:
        if name not in IMAGES:
            raise ValueError("images: " + str(name) + " isn't known. Choose " + " or ".join(IMAGES))
    lazy, sizes = chosen.get("lazy"), chosen.get("sizes")
    if not isinstance(lazy, bool | None):
        raise ValueError("images: lazy must be yes or no, without quotes, not " + str(lazy))
    if not isinstance(sizes, bool | None) and not _are_widths(sizes):
        raise ValueError("images: sizes must be yes, no, or widths in pixels, such as [480, 960], not " + str(sizes))
    if sizes and not can_make_smaller_images():
        raise ValueError("images: sizes needs Pillow. Install ssss[images] instead of ssss, or write uvx 'ssss[images]'")


def refuse_file_in_the_way(searchpath, name):
    """Refuse a file in the source with the name of a directory that ssss writes in.

    Args:
        searchpath: The source directory.
        name: The name of the directory.

    Raises:
        ValueError: If there is such a file.
    """
    if Path(searchpath, name).is_file():
        raise ValueError("images: sizes needs a directory called " + name + " in the site, but " + name + " is a file in the "
                         "source. Give it another name")


def _are_widths(sizes) -> bool:
    """Tell if something is a list of widths.

    Args:
        sizes: What is written.

    Returns:
        True if it is a list with whole numbers from 1. It may be empty.
    """
    return isinstance(sizes, list) and all(type(width) is int and width > 0 for width in sizes)


def refuse_missing_source(searchpath):
    """Refuse to build without a source, for example in the wrong directory.

    Args:
        searchpath: The directory with the source.

    Raises:
        ValueError: If there is no such directory.
    """
    if not os.path.isdir(searchpath):
        raise ValueError("source directory not found: " + searchpath)


def refuse_output_that_holds_sources(output, searchpath, settings_file):
    """Refuse an output where the build would delete what the person has written.

    Args:
        output: The directory to build in. It is emptied before every build.
        searchpath: The directory with the source.
        settings_file: The file with the settings.

    Raises:
        ValueError: If the source or the settings are in the output, or if the source and the output are the same.
    """
    if holds(output, searchpath) or holds(output, settings_file):
        raise ValueError("output " + output + " is emptied before every build, but holds the source files or "
                         + os.path.basename(settings_file) + ". Give it a directory of its own.")


def refuse_taken_blog_url(url, searchpath):
    """Refuse an address for the blog that something else on the site has.

    Args:
        url: The address of the blog, with a slash first and none last.
        searchpath: The directory with the source.

    Raises:
        ValueError: If the source has a directory there, or if the address or one above it is a file, such as ``/about.html``
            or ``/rss.xml``. The usual address, ``/blog``, may have a directory, since it is the blog.
    """
    directory = os.path.join(searchpath, url.lstrip("/"))
    if url != application_default_blog_url() and os.path.exists(directory):
        raise ValueError("blog_url " + url + " is taken by the source directory " + directory)
    path = PurePosixPath(url.lstrip("/"))
    for part in (path, *path.parents[:-1]):
        if _is_built_as_a_file(part, searchpath):
            raise ValueError("blog_url " + url + " is taken by the file " + part.as_posix())


def _is_built_as_a_file(path, searchpath) -> bool:
    """Tell if the site gets a file with a certain name.

    Args:
        path: The name in the built site, as a ``PurePosixPath``.
        searchpath: The directory with the source.

    Returns:
        True if it is a page that is made from a ``.md`` file, another file in the source, or a file that ssss writes itself.
    """
    source = Path(searchpath) / path
    is_page = path.suffix == application_default_output_extension() and source.with_suffix(".md").is_file()
    return is_page or source.is_file() or path.as_posix() in application_special_files()
