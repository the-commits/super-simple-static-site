# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Read ``ssss.yml``, and make the settings of a build from it, the command line and the default values."""

import os
from pathlib import Path

import yaml

from ssss.common.application.variables import (
    application_default_blog_url,
    application_default_data,
    application_default_encoding,
    application_default_followlinks,
    application_default_output,
    application_default_source,
    application_default_widths,
    application_starter_config_data,
)
from ssss.common.fs.directory import get_full_path
from ssss.common.io import html_charset
from ssss.configuration.checks import (
    refuse_invalid_pattern,
    refuse_output_that_holds_sources,
    refuse_taken_blog_url,
    refuse_unknown_encoding,
    refuse_unusable_dates,
    refuse_file_in_the_way,
    refuse_unusable_images,
    refuse_wrong_kinds,
    warn_about_subdirectory,
    warn_about_unknown_names,
    warn_about_yes_and_no_in_quotes,
)
from ssss.generate.agents import check_agent_settings
from ssss.render import BlogRoute, MarkdownRule
from ssss.render.images import DIRECTORY as DIRECTORY_OF_COPIES

LEFT_OUT = {"no_sitemap": "sitemap.xml", "no_feed": "rss.xml", "no_llm": "llms.txt"}


def read_settings(file) -> dict:
    """Read the file with the settings.

    Args:
        file: The file. It is always read as UTF-8.

    Returns:
        The settings as they are written, without default values.

    Raises:
        OSError: If the file can't be read.
        ValueError: If the file isn't YAML, is empty, or holds something else than names and values.
    """
    with open(file, "r", encoding="utf-8") as text:
        try:
            settings = yaml.safe_load(text)
        except (yaml.YAMLError, ValueError) as e:
            raise ValueError(str(file) + ": " + str(e)) from e
    if settings is None:
        raise ValueError("Configuration file is empty. It is " + str(file))
    return _names_and_values(settings, os.path.basename(file))


def with_defaults(defaults, settings) -> dict:
    """Fill in what the settings don't say.

    Args:
        defaults: The default settings, with ``site``.
        settings: What is written in ``ssss.yml``. It wins, also when a value is blank. ``site`` may be missing or blank.

    Returns:
        All settings. ``site`` is joined name by name, so that a site with only a title keeps the other default values.

    Raises:
        ValueError: If ``site`` isn't names and values.

    Example:
        >>> with_defaults({"site": {"title": "Site Name", "url": "/"}}, {"output": "public", "site": {"title": "Tea"}})
        {'site': {'title': 'Tea', 'url': '/'}, 'output': 'public'}
    """
    return defaults | settings | {"site": defaults["site"] | _names_and_values(settings.get("site"), "site")}


def build_config(settings, arguments, settings_file) -> dict:
    """Make all that a build needs to know, and refuse what can't work.

    Args:
        settings: The settings with their default values, from ``with_defaults``.
        arguments: The command line, from ``read_arguments``.
        settings_file: The path of the file with the settings.

    Returns:
        The settings of the build, by name:

        - ``searchpath``, ``outpath``: The full paths of the source and the output.
        - ``rules``: A list with the rule for which files are Markdown pages.
        - ``encoding``: The name of the encoding of the source and the site.
        - ``followlinks``: Whether symbolic links to directories are followed.
        - ``no_sitemap``, ``no_feed``, ``no_llm``: Whether these files are left out.
        - ``route``: Where the blog is published, and what the addresses of pages look like.
        - ``env_globals``: The variables that every template can use: ``site``, each name in it, ``charset``, the three above
          that start with ``no_``, and ``ssss_describes_images`` if ``images`` is on.
        - ``agent_ready``: Whether files for AI agents are written.
        - ``images``: ``lazy`` and ``sizes``, or an empty dict if both are off.
        - ``automatic_dates``: The setting ``dates``, or an empty dict.
        - ``read_only``: Whether the source must stay as it is.
        - ``strict``: Whether a warning is a fault. Then ``read_only`` is true too.
        - ``older_dates_file``: Where ssss 3.7.0 kept the dates, beside the settings. It may not exist.
        - ``not_sources``: The output, the settings and the older dates, which aren't published if they are in the source.

    Raises:
        ValueError: If a setting can't be used. Nothing is written or deleted here, so the last build is still there.
    """
    refuse_wrong_kinds(settings)
    warn_about_unknown_names(settings)
    warn_about_yes_and_no_in_quotes(settings)
    places = _places(settings)
    refuse_output_that_holds_sources(places["outpath"], places["searchpath"], settings_file)
    reading = _reading(settings)
    site = _with_empty_text_for_blanks(settings["site"])
    route = BlogRoute(site.get("blog_url") or application_default_blog_url(), clean_urls=settings.get("clean_urls") is True)
    site |= {"blog_url": route.url()} | ({"seo": False} if arguments.no_seo else {})
    refuse_taken_blog_url(route.url(), places["searchpath"])
    warn_about_subdirectory(site["url"])
    images = _images(settings, places["searchpath"])
    agent_ready = arguments.agent_ready or settings.get("agent_ready") is True
    if agent_ready:
        check_agent_settings(site)
    left_out = _left_out(arguments, places["searchpath"])
    older_dates_file = Path(settings_file).with_suffix(".dates.yml")
    described = {"ssss_describes_images": True} if images else {}
    variables = {"site": site, "charset": html_charset(reading["encoding"])} | site | left_out | described
    return places | reading | left_out | {
        "route": route, "env_globals": variables, "agent_ready": agent_ready, "images": images,
        "automatic_dates": _automatic_dates(settings), "read_only": arguments.read_only or arguments.strict,
        "strict": arguments.strict, "older_dates_file": older_dates_file,
        "not_sources": (places["outpath"], settings_file, older_dates_file)}


def _names_and_values(settings, name) -> dict:
    """Refuse a setting that isn't names and values.

    Args:
        settings: What YAML has read. ``None`` if it is blank or missing.
        name: What to call it in the message.

    Returns:
        The names and values. Empty if there are none.

    Raises:
        ValueError: If it is something else, such as a text or a list.

    Example:
        >>> _names_and_values({"published": True}, "dates"), _names_and_values(None, "dates")
        ({'published': True}, {})
    """
    if settings is not None and not isinstance(settings, dict):
        raise ValueError(name + " must hold names and values, not " + str(settings))
    return settings or {}


def _places(settings) -> dict:
    """Find where the source and the output are.

    Args:
        settings: All settings. Blank ones get their default values.

    Returns:
        ``searchpath`` and ``outpath``, as full paths from the directory where ssss is run.
    """
    return {
        "searchpath": get_full_path(settings.get("source") or application_default_source()),
        "outpath": get_full_path(settings.get("output") or application_default_output()),
    }


def _reading(settings) -> dict:
    """Find how the source is read.

    Args:
        settings: All settings. Blank ones get their default values.

    Returns:
        ``rules``, ``encoding`` and ``followlinks``, as in ``build_config``.

    Raises:
        ValueError: If ``data`` isn't a regular expression, or ``encoding`` is unknown.
    """
    pattern = settings.get("data") or application_default_data()
    refuse_invalid_pattern(pattern)
    encoding = str(settings.get("encoding") or application_default_encoding())
    refuse_unknown_encoding(encoding)
    followlinks = settings.get("followlinks")
    return {
        "rules": [MarkdownRule(pattern)],
        "encoding": encoding,
        "followlinks": application_default_followlinks() if followlinks is None else bool(followlinks),
    }


def _automatic_dates(settings) -> dict:
    """Find which dates ssss writes in the pages.

    Args:
        settings: All settings.

    Returns:
        What ``dates`` says. Empty if it is missing, and then no dates are written unless a page asks for them.

    Raises:
        ValueError: If it says something else than yes or no to ``published`` and ``updated``.
    """
    chosen = _names_and_values(settings.get("dates"), "dates")
    refuse_unusable_dates(chosen)
    return chosen


def _images(settings, searchpath) -> dict:
    """Find what to do with the images in pages.

    Args:
        settings: All settings.
        searchpath: The source directory.

    Returns:
        ``lazy``, which is True or False, and ``sizes``, which is a list of widths. Empty if both are off, and then images are
        written as they always were.

    Raises:
        ValueError: If it says something that can't be used.
    """
    chosen = _names_and_values(settings.get("images"), "images")
    refuse_unusable_images(chosen)
    lazy, sizes = bool(chosen.get("lazy")), chosen.get("sizes") or []
    sizes = application_default_widths() if sizes is True else sizes
    if sizes:
        refuse_file_in_the_way(searchpath, DIRECTORY_OF_COPIES)
    return {"lazy": lazy, "sizes": sizes} if lazy or sizes else {}


def _with_empty_text_for_blanks(site) -> dict:
    """Make blank values in ``site`` empty texts, so that no page shows the word ``None``.

    Args:
        site: The names and values of ``site``.

    Returns:
        The same, where the names that the templates of ssss use have no ``None``. Names that a site has made up keep theirs.

    Example:
        >>> _with_empty_text_for_blanks({"title": "Tea", "author": None, "favourite": None})
        {'title': 'Tea', 'author': '', 'favourite': None}
    """
    read_by_the_templates = (*application_starter_config_data()["site"], "locale")
    return site | {name: "" for name in read_by_the_templates if name in site and site[name] is None}


def _left_out(arguments, searchpath) -> dict:
    """Find which special files aren't written.

    Args:
        arguments: The command line, from ``read_arguments``.
        searchpath: The directory with the source.

    Returns:
        ``no_sitemap``, ``no_feed`` and ``no_llm``. True if the flag is given, but not if the source has a file of its own with
        the name: it is published anyway, so the pages must still link to it.
    """
    return {name: getattr(arguments, name) and not os.path.exists(os.path.join(searchpath, file))
            for name, file in LEFT_OUT.items()}
