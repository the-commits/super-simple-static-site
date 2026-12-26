# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""The files that a site gets besides its pages: the sitemap, the feed, ``llms.txt``, ``robots.txt``, and those for AI agents.

If the source has a file with the same name, that one is used instead. That isn't so for the files for AI agents, since they
are in a hidden directory, and hidden files in the source aren't published.
"""

import logging
import re
import shutil
from html import unescape
from functools import partial
from pathlib import Path

from ssss.common.application.variables import (
    application_default_encoding,
    application_default_site,
    application_default_template_path,
    read_shared_file,
)
from ssss.common.md import read_text, rss_date
from ssss.common.steps import Steps
from ssss.generate.agents import AGENT_FILES, CATALOG, content_signal, generate_agent_files
from ssss.generate.pages import built_pages, is_post
from ssss.render import BlogRoute, JinjaEngine
from ssss.render.engine import errors_that_name
from ssss.render.heading import heading_text
from ssss.render.listing import newest_first

logger = logging.getLogger(__name__)

AT_THE_TOP = ("sitemap.xml", "rss.xml", "feed.xml", "llms.txt", "robots.txt")
UTF_8_THAT_BROWSERS_RECOGNIZE = "utf-8-sig"
ROBOTS = ("User-agent: *\n{% if signal %}Content-Signal: {{ signal }}\n{% endif %}Allow: /\n"
          "{% if not no_sitemap %}\nSitemap: {{ url }}/sitemap.xml{% endif %}"
          "{% if catalog %}\nAgentmap: {{ url }}{{ catalog }}{% endif %}")


def is_special(name) -> bool:
    """Tell if a file is one that ``SpecialFiles`` can write. Which ones it does write depends on the settings.

    Args:
        name: The path in the built site.

    Returns:
        True if it is one of them.

    Example:
        >>> is_special("rss.xml"), is_special("blog/rss.xml"), is_special(".well-known/ai-catalog.json")
        (True, False, True)
    """
    return name in AT_THE_TOP or "/" + name in AGENT_FILES


class SpecialFiles:
    """Writes the special files of a site that is already rendered.

    Attributes:
        pages: The pages of the site, as in ``built_pages``.
    """

    def __init__(self, config, copies, meta_of_built):
        """Read the built pages, and find the posts among them. Nothing is written yet.

        Args:
            config: The settings, as a dict. ``outpath`` and ``searchpath`` must be there. ``encoding``, ``env_globals``,
                ``route``, ``agent_ready``, ``no_sitemap``, ``no_feed``, ``no_llm``, ``steps``, ``functions`` and ``filters``
                have default values.
            copies: The paths of the Markdown copies that were written, as text.
            meta_of_built: A function that takes the path of a built page and gives its front matter.

        Raises:
            OSError: If a page can't be read.
            UnicodeError: If a page has another encoding.
        """
        self.__steps = config.get("steps") or Steps()
        self.__globals = config.get("env_globals") if "functions" in config else None
        self.__filters = config.get("filters")
        self.__outpath = Path(config["outpath"])
        self.__searchpath = Path(config["searchpath"])
        self.__encoding = config.get("encoding", application_default_encoding())
        self.__site = config.get("env_globals", {})
        self.__texts = _site_texts(self.__site)
        self.__left_out = {name: config.get(name, False) for name in ("no_sitemap", "no_feed", "no_llm")}
        self.__agent_ready = config.get("agent_ready", False)
        self.__has_start_page_copy = "index.md" in copies
        route = config.get("route", BlogRoute())
        self.pages = built_pages(self.__outpath, route, self.__encoding, copies, self.__texts["description"], meta_of_built,
                                 partial(heading_text, can_have_permalink=bool(config.get("markdown"))))
        self.__posts = newest_first(page for page in self.pages if is_post(page, route.url()))

    def write(self):
        """Write the files that the settings don't leave out. ``robots.txt`` is always written.

        Raises:
            ValueError: If a template has an error, or ``content_signal`` can't be used.
            OSError: If a file can't be written.
        """
        for step, is_wanted, write in (
                ("sitemap", not self.__left_out["no_sitemap"], self.__write_sitemap),
                ("feed", not self.__left_out["no_feed"], self.__write_feed),
                ("llms", not self.__left_out["no_llm"], self.__write_llms),
                ("robots", True, self.__write_robots),
                ("agent_files", self.__agent_ready, self.__write_agent_files)):
            if is_wanted:
                self.__steps.run(step, "", write)

    def __write_sitemap(self):
        """Write ``sitemap.xml``, the list of pages for search engines."""
        self.__write_from_template("sitemap.xml", "sitemap.xml.j2", pages=self.pages)

    def __write_feed(self):
        """Write the feed as ``rss.xml``, and copy it to ``feed.xml``, so that it is found with both names.

        If the site has a ``rss.xml`` of its own, ``feed.xml`` is a copy of that one.
        """
        self.__write_from_template(
            "rss.xml", "rss.xml.j2", finish=_with_rss_dates, pages=self.pages, posts=self.__posts,
            title=self.__texts["title"], description=self.__texts["description"],
            language=self.__site.get("language") or "en")
        feed = self.__outpath / "rss.xml"
        if feed.is_file() and not self.__is_your_own("feed.xml"):
            shutil.copyfile(feed, self.__outpath / "feed.xml")

    def __write_llms(self):
        """Write ``llms.txt``, the list of pages for language models.

        It starts with a byte order mark. Without it, browsers can show letters such as ``å`` wrong, because a text file
        doesn't say its encoding.
        """
        self.__write_from_template(
            "llms.txt", "llms.txt.j2", written_as=UTF_8_THAT_BROWSERS_RECOGNIZE, pages=self.pages,
            title=_line(self.__texts["title"]), description=_line(self.__texts["description"]),
            author=_line(self.__texts["author"], between=", "), email=_line(self.__texts["email"]))

    def __write_robots(self):
        """Write ``robots.txt``. The signals and the address of the catalog are only there if the site is agent-ready."""
        self.__write("robots.txt", "robots.txt", ROBOTS,
                     signal=content_signal(self.__site.get("content_signal")) if self.__agent_ready else "",
                     catalog=CATALOG if self.__agent_ready else "")

    def __write_agent_files(self):
        """Write the files for AI agents, and tell that they are a beta feature."""
        logger.info("Agent-ready is a beta feature: what it writes can change in any release.")
        generate_agent_files(self.__outpath, {name: str(text) for name, text in self.__texts.items()}, {
            "llms": not self.__left_out["no_llm"],
            "feed": not self.__left_out["no_feed"],
            "sitemap": not self.__left_out["no_sitemap"],
            "start": self.__has_start_page_copy,
        }, self.__steps)

    def __write_from_template(self, name, template_name, **options):
        """Write a file with a template that the site can replace.

        Args:
            name: The name of the file, at the top of the site.
            template_name: The name of the template.
            **options: What ``__write`` also takes: ``written_as``, ``finish``, and variables for the template.
        """
        self.__write(name, template_name, template_text(self.__searchpath, template_name, self.__encoding), **options)

    def __write(self, name, template_name, template, written_as="utf-8", finish=str, **variables):
        """Fill in a template and write a file at the top of the site, unless the site has its own.

        Args:
            name: The name of the file. If it ends with ``.xml``, what the template inserts is escaped.
            template_name: What to call the template in an error message.
            template: The text of the template.
            written_as: The encoding of the file. It isn't that of the site, because those who read these files expect UTF-8.
            finish: A function that changes the text before it is written.
            **variables: What the template can use besides ``site``, ``url``, ``no_sitemap``, ``no_feed`` and ``no_llm``.

        Raises:
            ValueError: If the template has an error, or if it includes or extends another one, which it can't. The message
                says where.
            OSError: If the file can't be written.
        """
        if self.__is_your_own(name):
            return
        everywhere = {"site": self.__site, "url": self.__texts["url"]} | self.__left_out
        engine = JinjaEngine(variables=self.__globals, autoescape=name.endswith(".xml"), filters=self.__filters)
        with errors_that_name(template_name):
            rendered = self.__steps.run("write", name, lambda: finish(engine.parse(template).render(everywhere | variables)))
        with errors_that_name(name):
            (self.__outpath / name).write_text(rendered, encoding=written_as, newline="")

    def __is_your_own(self, name):
        """Tell if the source has a file that would be replaced, and say that it is kept.

        Args:
            name: The name of the file, at the top of the site.

        Returns:
            True if it is in the source.
        """
        is_your_own = (self.__searchpath / name).exists()
        if is_your_own:
            logger.info("Keeping your own %s", name)
        return is_your_own


def template_text(searchpath, name, encoding) -> str:
    """Read the template of a special file.

    Args:
        searchpath: The source directory, as a ``Path``.
        name: The name of the template, such as ``rss.xml.j2``.
        encoding: The encoding of the source.

    Returns:
        The template at the top of the source, or else in its ``_templates``, or else the one that comes with ssss.

    Raises:
        FileNotFoundError: If none of them exists.
        UnicodeError: If the file has another encoding.
    """
    for own in (searchpath / name, searchpath / application_default_template_path() / name):
        if own.exists():
            return read_text(own, encoding)
    return read_shared_file(application_default_template_path() + name)


def _line(value, between=" ") -> str:
    r"""Write a setting on one line, since a line break in it would end the line in ``llms.txt`` too early.

    Args:
        value: The setting: a text, a number, or a list.
        between: What to put between the values of a list.

    Returns:
        The text, with one space for each line break or group of spaces.

    Example:
        >>> _line("Tea\n  and more"), _line(["Ann", "Bo"], between=", ")
        ('Tea and more', 'Ann, Bo')
    """
    parts = value if isinstance(value, list) else [value]
    return " ".join(between.join(map(str, parts)).split())


def _site_texts(site) -> dict:
    """Choose the settings of the site that ssss knows, and fill in those that are missing.

    Args:
        site: The settings of the site.

    Returns:
        The value for each name in ``application_default_site``. ``url`` has no slash last, so that a path can follow it.

    Example:
        >>> _site_texts({"url": "https://example.com/", "title": "Tea"})["url"]
        'https://example.com'
    """
    texts = {name: site.get(name, default) for name, default in application_default_site().items()}
    return texts | {"url": str(texts["url"]).rstrip("/")}


def _with_rss_dates(feed) -> str:
    """Write the dates in a feed as RSS wants them. The template has them as the pages do, and a template of the site may too.

    Args:
        feed: The feed, as XML.

    Returns:
        The feed. A date that can't be read is removed with its element, since a wrong one makes the feed invalid.

    Example:
        >>> _with_rss_dates("<item><pubDate>2026-03-07</pubDate></item><item><pubDate>soon</pubDate></item>")
        '<item><pubDate>Sat, 07 Mar 2026 00:00:00 +0000</pubDate></item><item></item>'
    """
    return re.sub(r"<pubDate>(.*?)</pubDate>", _rss_date_element, feed)


def _rss_date_element(written) -> str:
    """Write one date of a feed.

    Args:
        written: What the regular expression found, with the date as its first group.

    Returns:
        The element with the date in the form of RSS. Empty if it isn't a date.
    """
    moment = rss_date(unescape(written.group(1)))
    return "<pubDate>" + moment + "</pubDate>" if moment else ""
