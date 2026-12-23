# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import codecs
import os
import re
from pathlib import Path, PurePosixPath

import yaml

from ssss.common.application import application_default_config_data, application_version
from ssss.common.application.variables import (
    application_default_template_path,
    application_default_template_file,
    application_default_theme,
    application_default_source,
    application_default_output,
    application_default_output_extension,
    application_default_data,
    application_default_encoding,
    application_default_followlinks,
    application_default_filters,
    application_default_site,
    application_starter_config_data,
    application_default_blog_directory,
    application_default_blog_url,
    application_special_files,
    content_of_a_new_site,
    read_shared_file,
    shared_files,
)
from ssss.common.fs import find_config
from ssss.common.fs.directory import (
    get_full_path,
    create_directory_if_not_exists,
    have_write_permission,
    holds,
)
from ssss.common.io import confirm_overwrite, html_charset
from ssss.common.md import iso_date, markdown_escape
from ssss.configuration.arguments import Arguments
from ssss.configuration.default import config_file_path
from ssss.generate.agents import check_agent_settings
from ssss.render import BlogRoute, MarkdownRule


def _read_settings(file):
    try:
        return yaml.safe_load(file)
    except (yaml.YAMLError, ValueError) as e:
        raise ValueError(file.name + ": " + str(e)) from e


def _names_and_values(settings, name) -> dict:
    if settings is not None and not isinstance(settings, dict):
        raise ValueError(name + " must hold names and values, not " + str(settings))
    return settings or {}


def _with_empty_text_for_blanks(site) -> dict:
    read_by_the_scaffold = (*application_starter_config_data()["site"], "language")
    return site | {name: "" for name in read_by_the_scaffold if name in site and site[name] is None}


def _refuse_wrong_kinds(settings):
    for name in ("source", "output", "data"):
        if not isinstance(settings.get(name, ""), str):
            raise ValueError(name + " must be text, not " + str(settings[name]))


def _refuse_invalid_pattern(pattern):
    try:
        re.compile(pattern)
    except re.error as e:
        raise ValueError("data is no regular expression: " + pattern + ": " + str(e)) from e


def _shared_names() -> str:
    return "\n".join(name.removeprefix(application_default_template_path()) for name in shared_files())


def _has_files(directory) -> bool:
    return any(files for _, _, files in os.walk(directory))


def _is_built_by_ssss(directory) -> bool:
    return os.path.isfile(os.path.join(directory, "robots.txt"))


def _refuse_unknown_encoding(encoding):
    try:
        codecs.lookup(encoding)
    except LookupError as e:
        raise ValueError("encoding is unknown: " + encoding) from e


class Application(Arguments):
    def __init__(self):
        self.config = {}
        self.__init_config = None
        self.__scaffold = None
        self.__customize = None
        self.__no_seo = False
        self.__no_llm = False
        self.__no_feed = False
        self.__no_sitemap = False
        self.__agent_ready = False

        super().__init__()

        self.data = application_default_config_data()

        if self.__init_config:
            self.init_config()

        if self.__config is None:
            self.__config = find_config()

        self.load_config()

    def handle_args(self):
        self.parse.add_argument("-c", "--config", help="Path to configuration file")
        self.parse.add_argument(
            "--init",
            action="store_true",
            help="Create configuration file and site directory structure",
            default=False,
        )
        self.parse.add_argument(
            "--scaffold",
            action="store_true",
            help="Run --init and write starter template and content files",
            default=False,
        )
        self.parse.add_argument(
            "--customize",
            nargs="?",
            const="",
            metavar="FILE",
            help="Copy one of the shared templates or stylesheets to the site, to change it. Without a name: list them",
        )
        self.parse.add_argument(
            "-v",
            "--version",
            action="version",
            version=application_version(),
        )
        self.parse.add_argument(
            "--no-seo",
            action="store_true",
            help="Omit SEO meta tags (og:*, twitter:*, canonical) from the pages",
            default=False,
        )
        self.parse.add_argument(
            "--no-llm",
            action="store_true",
            help="Omit llms.txt from the build",
            default=False,
        )
        self.parse.add_argument(
            "--no-feed",
            action="store_true",
            help="Omit RSS feed from the build",
            default=False,
        )
        self.parse.add_argument(
            "--no-sitemap",
            action="store_true",
            help="Omit sitemap.xml from the build",
            default=False,
        )
        self.parse.add_argument(
            "--agent-ready",
            action="store_true",
            help="(beta) Also write what AI agents look for: Markdown copies of the pages and a skill",
            default=False,
        )
        args = self.parse.parse_args()

        if args.config is not None:
            if os.path.exists(args.config) and os.path.isfile(args.config):
                self.__config = os.path.abspath(args.config)
            else:
                self.__config = os.path.join(os.getcwd(), args.config)

        else:
            self.__config = None

        self.__init_config = args.init or args.scaffold
        self.__scaffold = args.scaffold
        self.__customize = args.customize
        self.__no_seo = args.no_seo
        self.__no_llm = args.no_llm
        self.__no_feed = args.no_feed
        self.__no_sitemap = args.no_sitemap
        self.__agent_ready = args.agent_ready

    def load_config(self):
        with open(self.__config, "r", encoding="utf-8") as file:
            yaml_data = _read_settings(file)

        if yaml_data is not None:
            yaml_data = _names_and_values(yaml_data, os.path.basename(self.__config))
            site_data = self.data.get("site", {}) | _names_and_values(yaml_data.get("site"), "site")
            site_filters = self.data.get("filters", {}) | _names_and_values(yaml_data.get("filters"), "filters")
            self.data = self.data | yaml_data
            self.data["site"] = site_data
            self.data["filters"] = site_filters

            self.set_config()
            self.refuse_missing_source()
            if not self.only_customizes():
                self.create_structure()

            if self.__scaffold:
                self.create_scaffold()
            if self.__customize:
                self.customize()
            elif self.__customize is not None:
                print(_shared_names())

        else:
            raise NotImplementedError

    def set_config(self):
        chosen_followlinks = self.data.get("followlinks")
        self.config["followlinks"] = (
            application_default_followlinks() if chosen_followlinks is None else bool(chosen_followlinks))
        self.data = {k: v for k, v in self.data.items() if v}
        _refuse_wrong_kinds(self.data)
        self.config["searchpath"] = get_full_path(
            self.data.get("source", application_default_source())
        )
        self.config["outpath"] = get_full_path(
            self.data.get("output", application_default_output())
        )
        self.refuse_output_that_holds_sources()
        _refuse_invalid_pattern(self.data.get("data", application_default_data()))
        self.config["rules"] = [MarkdownRule(self.data.get("data", application_default_data()))]
        self.config["encoding"] = str(
            self.data.get("encoding", application_default_encoding())
        )
        _refuse_unknown_encoding(self.config["encoding"])
        self.config["filters"] = {"iso_date": iso_date, "markdown_escape": markdown_escape} | dict(
            self.data.get("filters", application_default_filters())
        )
        site = _with_empty_text_for_blanks(self.data.get("site", application_default_site()))
        self.config["route"] = BlogRoute(
            site.get("blog_url") or application_default_blog_url(), clean_urls=self.data.get("clean_urls") is True
        )
        site["blog_url"] = self.config["route"].url()
        if self.__no_seo:
            site["seo"] = False
        left_out = {
            "no_sitemap": self.__no_sitemap and not self.has_source("sitemap.xml"),
            "no_feed": self.__no_feed and not self.has_source("rss.xml"),
            "no_llm": self.__no_llm and not self.has_source("llms.txt"),
        }
        self.config["env_globals"] = {"site": site, "charset": html_charset(self.config["encoding"])} | site | left_out
        self.config |= left_out
        self.config["agent_ready"] = self.__agent_ready or self.data.get("agent_ready") is True

        self.refuse_taken_blog_url(site["blog_url"])
        if self.config["agent_ready"]:
            check_agent_settings(site)

    def has_source(self, name) -> bool:
        return os.path.exists(os.path.join(self.config["searchpath"], name))

    def only_creates_structure(self) -> bool:
        return self.__init_config and not self.__scaffold

    def only_customizes(self) -> bool:
        return self.__customize is not None and not self.__scaffold

    def refuse_missing_source(self):
        if not self.__init_config and not os.path.isdir(self.config["searchpath"]):
            raise ValueError("source directory not found: " + self.config["searchpath"])

    def refuse_output_that_holds_sources(self):
        output = self.config["outpath"]
        if holds(output, self.config["searchpath"]) or holds(output, self.__config):
            raise ValueError("output " + output + " is emptied before every build, but holds the source files or "
                             + os.path.basename(self.__config) + ". Give it a directory of its own.")

        if holds(self.config["searchpath"], output) and _has_files(output) and not _is_built_by_ssss(output):
            raise ValueError("output " + output + " is emptied before every build, but is inside the source directory and "
                             "holds files that ssss did not build. Empty it yourself, or give it a directory of its own.")

    def refuse_taken_blog_url(self, url):
        directory = os.path.join(self.config["searchpath"], url.lstrip("/"))
        if url != application_default_blog_url() and os.path.exists(directory):
            raise ValueError("blog_url " + url + " is taken by the source directory " + directory)
        path = PurePosixPath(url.lstrip("/"))
        for part in (path, *path.parents[:-1]):
            if self.is_built_as_a_file(part):
                raise ValueError("blog_url " + url + " is taken by the file " + part.as_posix())

    def is_built_as_a_file(self, path) -> bool:
        source = Path(self.config["searchpath"]) / path
        is_page = path.suffix == application_default_output_extension() and source.with_suffix(".md").is_file()
        return is_page or source.is_file() or path.as_posix() in application_special_files()

    def init_config(self):

        if self.__config is None:
            config_path = config_file_path()
        else:
            config_path = Path(self.__config)

        self.__config = config_path.absolute()

        if have_write_permission(config_path.parent):
            if not config_path.exists() or confirm_overwrite(str(config_path)):
                with open(config_path, "w", encoding="utf-8") as file:
                    yaml.dump(application_starter_config_data(seo=not self.__no_seo), file)
        else:
            raise PermissionError

    def __getitem__(self, item):
        return self.config[item]

    def create_structure(self):
        create_directory_if_not_exists(self.config["outpath"])
        create_directory_if_not_exists(self.config["searchpath"])

        create_directory_if_not_exists(
            os.path.join(self.config["searchpath"], application_default_template_path())
        )

        create_directory_if_not_exists(
            os.path.join(self.config["searchpath"], application_default_blog_directory())
        )

    def create_scaffold(self):
        for name, content in content_of_a_new_site().items():
            self.write_source(name, content)
        self.write_source(application_default_theme(), read_shared_file(application_default_theme()))

    def customize(self):
        name = next((name for name in (self.__customize, application_default_template_path() + self.__customize)
                     if name in shared_files()), None)
        if name is None:
            raise ValueError("ssss has no file " + self.__customize + " to customize. It has:\n" + _shared_names())
        if self.write_source(name, read_shared_file(name)):
            print("Wrote " + os.path.relpath(os.path.join(self.config["searchpath"], name)))
        if name == application_default_template_file():
            print("It is the layout of every page that has no layout of your own, also of the blog.")

    def write_source(self, name, content) -> bool:
        path = os.path.join(self.config["searchpath"], name)
        if os.path.exists(path) and not confirm_overwrite(path):
            return False
        create_directory_if_not_exists(os.path.dirname(path))
        with open(path, "w", encoding=self.config["encoding"]) as file:
            file.write(content)
        return True
