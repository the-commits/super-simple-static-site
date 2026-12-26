# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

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
    refuse_wrong_kinds,
    warn_about_subdirectory,
    warn_about_yes_and_no_in_quotes,
)
from ssss.generate.agents import check_agent_settings
from ssss.render import BlogRoute, MarkdownRule

LEFT_OUT = {"no_sitemap": "sitemap.xml", "no_feed": "rss.xml", "no_llm": "llms.txt"}


def read_settings(file) -> dict:
    with open(file, "r", encoding="utf-8") as text:
        try:
            settings = yaml.safe_load(text)
        except (yaml.YAMLError, ValueError) as e:
            raise ValueError(str(file) + ": " + str(e)) from e
    if settings is None:
        raise ValueError("Configuration file is empty. It is " + str(file))
    return _names_and_values(settings, os.path.basename(file))


def with_defaults(defaults, settings) -> dict:
    return defaults | settings | {"site": defaults["site"] | _names_and_values(settings.get("site"), "site")}


def build_config(settings, arguments, settings_file) -> dict:
    refuse_wrong_kinds(settings)
    warn_about_yes_and_no_in_quotes(settings)
    places = _places(settings)
    refuse_output_that_holds_sources(places["outpath"], places["searchpath"], settings_file)
    reading = _reading(settings)
    site = _with_empty_text_for_blanks(settings["site"])
    route = BlogRoute(site.get("blog_url") or application_default_blog_url(), clean_urls=settings.get("clean_urls") is True)
    site |= {"blog_url": route.url()} | ({"seo": False} if arguments.no_seo else {})
    refuse_taken_blog_url(route.url(), places["searchpath"])
    warn_about_subdirectory(site["url"])
    agent_ready = arguments.agent_ready or settings.get("agent_ready") is True
    if agent_ready:
        check_agent_settings(site)
    left_out = _left_out(arguments, places["searchpath"])
    variables = {"site": site, "charset": html_charset(reading["encoding"])} | site | left_out
    return places | reading | left_out | {
        "route": route, "env_globals": variables, "agent_ready": agent_ready,
        "automatic_dates": _automatic_dates(settings), "settings_file": settings_file, "read_only": arguments.read_only,
        "older_dates_file": Path(settings_file).with_suffix(".dates.yml")}


def _names_and_values(settings, name) -> dict:
    if settings is not None and not isinstance(settings, dict):
        raise ValueError(name + " must hold names and values, not " + str(settings))
    return settings or {}


def _places(settings) -> dict:
    return {
        "searchpath": get_full_path(settings.get("source") or application_default_source()),
        "outpath": get_full_path(settings.get("output") or application_default_output()),
    }


def _reading(settings) -> dict:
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
    chosen = _names_and_values(settings.get("dates"), "dates")
    refuse_unusable_dates(chosen)
    return chosen


def _with_empty_text_for_blanks(site) -> dict:
    read_by_the_templates = (*application_starter_config_data()["site"], "locale")
    return site | {name: "" for name in read_by_the_templates if name in site and site[name] is None}


def _left_out(arguments, searchpath) -> dict:
    return {name: getattr(arguments, name) and not os.path.exists(os.path.join(searchpath, file))
            for name, file in LEFT_OUT.items()}
