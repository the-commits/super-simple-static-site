# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import logging
import re
import shutil
from html import unescape
from pathlib import Path

from ssss.common.application.variables import (
    application_default_encoding,
    application_default_site,
    application_default_template_path,
    read_shared_file,
)
from ssss.common.md import read_text, rss_date
from ssss.generate.agents import CATALOG, content_signal, generate_agent_files
from ssss.generate.pages import built_pages, is_post
from ssss.render import BlogRoute, JinjaEngine
from ssss.render.engine import errors_that_name
from ssss.render.listing import newest_first

logger = logging.getLogger(__name__)

UTF_8_THAT_BROWSERS_RECOGNIZE = "utf-8-sig"
ROBOTS = ("User-agent: *\n{% if signal %}Content-Signal: {{ signal }}\n{% endif %}Allow: /\n"
          "{% if not no_sitemap %}\nSitemap: {{ url }}/sitemap.xml{% endif %}"
          "{% if catalog %}\nAgentmap: {{ url }}{{ catalog }}{% endif %}")


class SpecialFiles:
    def __init__(self, config, copies, meta_of_built):
        self.__outpath = Path(config["outpath"])
        self.__searchpath = Path(config["searchpath"])
        self.__encoding = config.get("encoding", application_default_encoding())
        self.__site = config.get("env_globals", {})
        self.__texts = _site_texts(self.__site)
        self.__left_out = {name: config.get(name, False) for name in ("no_sitemap", "no_feed", "no_llm")}
        self.__agent_ready = config.get("agent_ready", False)
        self.__has_start_page_copy = "index.md" in copies
        route = config.get("route", BlogRoute())
        self.__pages = built_pages(self.__outpath, route, self.__encoding, copies, self.__texts["description"], meta_of_built)
        self.__posts = newest_first(page for page in self.__pages if is_post(page, route.url()))

    def write(self):
        if not self.__left_out["no_sitemap"]:
            self.__write_from_template("sitemap.xml", "sitemap.xml.j2", pages=self.__pages)
        if not self.__left_out["no_feed"]:
            self.__write_feed()
        if not self.__left_out["no_llm"]:
            self.__write_llms()
        self.__write_robots()
        if self.__agent_ready:
            self.__write_agent_files()

    def __write_feed(self):
        self.__write_from_template(
            "rss.xml", "rss.xml.j2", finish=_with_rss_dates, pages=self.__pages, posts=self.__posts,
            title=self.__texts["title"], description=self.__texts["description"],
            language=self.__site.get("language") or "en")
        feed = self.__outpath / "rss.xml"
        if feed.is_file() and not self.__is_your_own("feed.xml"):
            shutil.copyfile(feed, self.__outpath / "feed.xml")

    def __write_llms(self):
        self.__write_from_template(
            "llms.txt", "llms.txt.j2", written_as=UTF_8_THAT_BROWSERS_RECOGNIZE, pages=self.__pages,
            title=_line(self.__texts["title"]), description=_line(self.__texts["description"]),
            author=_line(self.__texts["author"], between=", "), email=_line(self.__texts["email"]))

    def __write_robots(self):
        self.__write("robots.txt", "robots.txt", ROBOTS,
                     signal=content_signal(self.__site.get("content_signal")) if self.__agent_ready else "",
                     catalog=CATALOG if self.__agent_ready else "")

    def __write_agent_files(self):
        logger.info("Agent-ready is a beta feature: what it writes can change in any release.")
        generate_agent_files(self.__outpath, {name: str(text) for name, text in self.__texts.items()}, {
            "llms": not self.__left_out["no_llm"],
            "feed": not self.__left_out["no_feed"],
            "sitemap": not self.__left_out["no_sitemap"],
            "start": self.__has_start_page_copy,
        })

    def __write_from_template(self, name, template_name, **options):
        self.__write(name, template_name, template_text(self.__searchpath, template_name, self.__encoding), **options)

    def __write(self, name, template_name, template, written_as="utf-8", finish=str, **variables):
        if self.__is_your_own(name):
            return
        everywhere = {"site": self.__site, "url": self.__texts["url"]} | self.__left_out
        engine = JinjaEngine(autoescape=name.endswith(".xml"))
        with errors_that_name(template_name):
            rendered = finish(engine.parse(template).render(everywhere | variables))
        with errors_that_name(name):
            (self.__outpath / name).write_text(rendered, encoding=written_as, newline="")

    def __is_your_own(self, name):
        is_your_own = (self.__searchpath / name).exists()
        if is_your_own:
            logger.info("Keeping your own %s", name)
        return is_your_own


def template_text(searchpath, name, encoding) -> str:
    for own in (searchpath / name, searchpath / application_default_template_path() / name):
        if own.exists():
            return read_text(own, encoding)
    return read_shared_file(application_default_template_path() + name)


def _line(value, between=" ") -> str:
    parts = value if isinstance(value, list) else [value]
    return " ".join(between.join(map(str, parts)).split())


def _site_texts(site) -> dict:
    texts = {name: site.get(name, default) for name, default in application_default_site().items()}
    return texts | {"url": str(texts["url"]).rstrip("/")}


def _with_rss_dates(feed) -> str:
    return re.sub(r"<pubDate>(.*?)</pubDate>", _rss_date_element, feed)


def _rss_date_element(written) -> str:
    moment = rss_date(unescape(written.group(1)))
    return "<pubDate>" + moment + "</pubDate>" if moment else ""
