# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import logging
import re
from html import unescape
from pathlib import Path

from ssss.common.application.variables import (
    application_default_encoding,
    application_default_template_path,
    read_shared_file,
)
from ssss.common.fs.directory import make_empty
from ssss.common.md.info import one_line, read_text, rss_date, title_from_name
from ssss.generate.agents import CATALOG, content_signal, generate_agent_files
from ssss.render import BlogRoute, JinjaEngine, MarkdownName, MarkdownUrl, Site, Url
from ssss.render.engine import errors_that_name
from ssss.render.topics import topic_titles

logger = logging.getLogger(__name__)

UTF_8_THAT_BROWSERS_RECOGNIZE = "utf-8-sig"
ROBOTS = ("User-agent: *\n{% if signal %}Content-Signal: {{ signal }}\n{% endif %}Allow: /\n"
          "{% if not no_sitemap %}\nSitemap: {{ url }}/sitemap.xml{% endif %}"
          "{% if catalog %}\nAgentmap: {{ url }}{{ catalog }}{% endif %}")


def build(config):
    site = bake(config)
    generate_special_files(config, site.copies, meta_of_built=site.meta_of_built, generated=site.generated_pages)


def bake(config):
    make_empty(config["outpath"])
    engine = JinjaEngine(
        config["searchpath"],
        encoding=config["encoding"],
        followlinks=config["followlinks"],
        filters=config["filters"],
        variables=config["env_globals"],
    )
    site = Site(config, engine)
    site.render()
    return site


def generate_special_files(config, copies=frozenset(), *, meta_of_built, generated=frozenset()):
    cfg_dict = config.config if hasattr(config, "config") else config

    outpath = Path(cfg_dict.get("outpath", "site/build"))
    searchpath = Path(cfg_dict.get("searchpath", "site/source"))
    site_globals = cfg_dict.get("env_globals", {})
    route = cfg_dict.get("route", BlogRoute())
    encoding = cfg_dict.get("encoding", application_default_encoding())
    left_out = {name: cfg_dict.get(name, False) for name in ("no_sitemap", "no_feed", "no_llm")}
    agent_ready = cfg_dict.get("agent_ready", False)

    site_texts = {
        "title": site_globals.get("title", "Site Name"),
        "description": site_globals.get("description", "Site Description"),
        "url": str(site_globals.get("url", "http://localhost:8000")).rstrip("/"),
    }
    pages = _pages(outpath, route, encoding, copies, site_texts["description"], meta_of_built)
    everywhere = {"site": site_globals, "url": site_texts["url"]} | left_out

    def write(name, engine, template_name, template, text_encoding="utf-8", finish=str, **variables):
        if (searchpath / name).exists():
            logger.info("Keeping your own %s", name)
            return
        with errors_that_name(template_name):
            rendered = finish(engine.parse(template).render(everywhere | variables))
        (outpath / name).write_text(rendered, encoding=text_encoding, newline="")

    xml_engine = JinjaEngine(autoescape=True)
    text_engine = JinjaEngine()

    if not left_out["no_sitemap"]:
        template = _get_template_content(searchpath, "sitemap.xml.j2", encoding)
        write("sitemap.xml", xml_engine, "sitemap.xml.j2", template, pages=pages)

    if not left_out["no_feed"]:
        template = _get_template_content(searchpath, "rss.xml.j2", encoding)
        written = [page for page in pages if page["file"] not in generated]
        for name in ("rss.xml", "feed.xml"):
            write(name, xml_engine, "rss.xml.j2", template, pages=written, posts=written, title=site_texts["title"],
                  description=site_texts["description"], language=site_globals.get("language") or "en", finish=_with_rss_dates)

    if not left_out["no_llm"]:
        template = _get_template_content(searchpath, "llms.txt.j2", encoding)
        write("llms.txt", text_engine, "llms.txt.j2", template, UTF_8_THAT_BROWSERS_RECOGNIZE, pages=pages,
              title=site_texts["title"], description=site_texts["description"], author=site_globals.get("author", "developer"),
              email=site_globals.get("email", "developer@localhost"))

    write("robots.txt", text_engine, "robots.txt", ROBOTS,
          signal=content_signal(site_globals.get("content_signal")) if agent_ready else "",
          catalog=CATALOG if agent_ready else "")

    if agent_ready:
        logger.info("Agent-ready is a beta feature: what it writes can change in any release.")
        has = {"llms": not left_out["no_llm"], "feed": not left_out["no_feed"], "sitemap": not left_out["no_sitemap"],
               "start": "index.md" in copies}
        generate_agent_files(outpath, {name: str(text) for name, text in site_texts.items()}, has)


def _with_rss_dates(feed) -> str:
    return re.sub(r"<pubDate>(.*?)</pubDate>", _rss_date_element, feed)


def _rss_date_element(written) -> str:
    moment = rss_date(unescape(written.group(1)))
    return "<pubDate>" + moment + "</pubDate>" if moment else ""


def _pages(outpath, route, encoding, copies, site_description, meta_of_built) -> list[dict]:
    pages = []
    for html_file in sorted(filter(Path.is_file, outpath.glob("**/*.html"))):
        rel_path = html_file.relative_to(outpath)
        url_path = Url(rel_path).value()
        content = html_file.read_text(encoding=encoding)
        own_meta = meta_of_built(rel_path.as_posix())
        meta = {key: one_line(value) for key, value in own_meta.items()}
        pages.append({
            "file": rel_path.as_posix(),
            "topics": topic_titles(own_meta.get("topics")),
            "url": url_path,
            "markdown_url": MarkdownUrl(rel_path).value() if MarkdownName(rel_path).value() in copies else None,
            "page_url": route.page_url(rel_path),
            "title": meta.get("title") or _heading(content) or title_from_name(rel_path.stem),
            "description": meta.get("description", site_description),
            "date": meta.get("date"),
            "changefreq": meta.get("changefreq") or "monthly",
            "priority": meta.get("priority") or ("1.0" if url_path == "/index.html" else "0.5"),
            "content": content
        })
    return pages


def _heading(content) -> str:
    found = re.search(r"<h1>(.*?)</h1>", content)
    return unescape(re.sub(r"<[^>]+>", "", found.group(1))) if found else ""


def _get_template_content(searchpath, filename, encoding):
    custom = searchpath / filename
    if custom.exists():
        return read_text(custom, encoding)
    tmpl_custom = searchpath / application_default_template_path() / filename
    if tmpl_custom.exists():
        return read_text(tmpl_custom, encoding)
    return read_shared_file(application_default_template_path() + filename)
