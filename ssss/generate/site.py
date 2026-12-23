# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import logging
import re
from pathlib import Path

from ssss.common.application.variables import (
    application_default_encoding,
    application_default_sitemap_content,
    application_default_rss_content,
    application_default_llms_txt_content,
    application_default_template_path,
)
from ssss.common.fs.directory import make_empty
from ssss.common.md.info import read_meta, title_from_name
from ssss.generate.agents import CATALOG, content_signal, generate_agent_files
from ssss.render import BlogRoute, JinjaEngine, MarkdownName, MarkdownUrl, Site, Url

logger = logging.getLogger(__name__)


def build(config):
    generate_special_files(config, bake(config))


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
    return site.copies


def generate_special_files(config, copies=frozenset()):
    """Write the files about the whole site. ``copies`` are the names of the Markdown copies that the pages have."""
    cfg_dict = config.config if hasattr(config, "config") else config

    outpath = Path(cfg_dict.get("outpath", "site/build"))
    searchpath = Path(cfg_dict.get("searchpath", "site/source"))
    site_globals = cfg_dict.get("env_globals", {})
    route = cfg_dict.get("route", BlogRoute())
    encoding = cfg_dict.get("encoding", application_default_encoding())

    site_title = site_globals.get("title", "Site Name")
    site_desc = site_globals.get("description", "Site Description")
    site_url = site_globals.get("url", "http://localhost:8000")
    site_author = site_globals.get("author", "developer")
    site_email = site_globals.get("email", "developer@localhost")

    no_sitemap = cfg_dict.get("no_sitemap", False)
    no_feed = cfg_dict.get("no_feed", False)
    no_llm = cfg_dict.get("no_llm", False)
    agent_ready = cfg_dict.get("agent_ready", False)
    if agent_ready:
        site_url = site_url.rstrip("/")

    pages = []
    for html_file in sorted(filter(Path.is_file, outpath.glob("**/*.html"))):
        rel_path = html_file.relative_to(outpath)
        url_path = Url(rel_path).value()
        content = html_file.read_text(encoding=encoding)

        # Try to read matching markdown file metadata
        md_path = searchpath / route.source(rel_path.with_suffix(".md"))
        meta = {}
        if md_path.exists():
            try:
                meta = read_meta(md_path, encoding)
            except Exception:
                pass

        changefreq = _first(meta.get("changefreq", "monthly"))
        default_prio = "1.0" if url_path == "/index.html" else "0.5"
        priority = _first(meta.get("priority", default_prio))

        title = _first(meta.get("title"))
        if not title:
            title_match = re.search(r"<h1>(.*?)</h1>", content)
            title = title_match.group(1) if title_match else title_from_name(rel_path.stem)

        description = _first(meta.get("description", site_desc))
        date = _first(meta.get("date"))

        pages.append({
            "url": url_path,
            "markdown_url": MarkdownUrl(rel_path).value() if MarkdownName(rel_path).value() in copies else None,
            "page_url": route.page_url(rel_path),
            "title": title,
            "description": description,
            "date": date,
            "changefreq": changefreq,
            "priority": priority,
            "content": content
        })

    xml_engine = JinjaEngine(autoescape=True)
    text_engine = JinjaEngine()

    # Render sitemap.xml
    if not no_sitemap:
        sitemap_tmpl = _get_template_content(searchpath, "sitemap.xml.j2", application_default_sitemap_content(), encoding)
        rendered = xml_engine.parse(sitemap_tmpl).render(
            pages=pages,
            site=site_globals,
            url=site_url
        )
        (outpath / "sitemap.xml").write_text(rendered, encoding="utf-8")

    # Render rss.xml and feed.xml
    if not no_feed:
        rss_tmpl = _get_template_content(searchpath, "rss.xml.j2", application_default_rss_content(), encoding)
        rendered = xml_engine.parse(rss_tmpl).render(
            pages=pages,
            posts=pages,
            site=site_globals,
            title=site_title,
            description=site_desc,
            url=site_url
        )
        (outpath / "rss.xml").write_text(rendered, encoding="utf-8")
        (outpath / "feed.xml").write_text(rendered, encoding="utf-8")

    # Render llms.txt
    if not no_llm:
        llms_tmpl = _get_template_content(searchpath, "llms.txt.j2", application_default_llms_txt_content(), encoding)
        rendered = text_engine.parse(llms_tmpl).render(
            pages=pages,
            site=site_globals,
            title=site_title,
            description=site_desc,
            url=site_url,
            author=site_author,
            email=site_email
        )
        # Prepend UTF-8 BOM so browsers always recognise the encoding
        (outpath / "llms.txt").write_bytes("\ufeff".encode("utf-8") + rendered.encode("utf-8"))

    # Render robots.txt
    robots_tmpl = ("User-agent: *\n{% if signal %}Content-Signal: {{ signal }}\n{% endif %}Allow: /\n\n"
                   "Sitemap: {{ url }}/sitemap.xml{% if catalog %}\nAgentmap: {{ url }}{{ catalog }}{% endif %}")
    rendered_robots = text_engine.parse(robots_tmpl).render(
        site=site_globals,
        url=site_url if agent_ready else site_globals.get("url", ""),
        signal=content_signal(site_globals.get("content_signal")) if agent_ready else "",
        catalog=CATALOG if agent_ready else "",
    )
    (outpath / "robots.txt").write_text(rendered_robots, encoding="utf-8")

    if agent_ready:
        logger.info("Agent-ready is a beta feature: what it writes can change in any release.")
        site_texts = {"title": str(site_title), "description": str(site_desc), "url": site_url}
        has = {"llms": not no_llm, "feed": not no_feed, "sitemap": not no_sitemap, "start": "index.md" in copies}
        generate_agent_files(outpath, site_texts, has)


def _first(value) -> str | None:
    """read_meta keeps multi-line frontmatter values as lists; use the first line."""
    return value[0] if isinstance(value, list) else value


def _get_template_content(searchpath, filename, default_content, encoding=application_default_encoding()):
    custom = searchpath / filename
    if custom.exists():
        return custom.read_text(encoding=encoding)
    tmpl_custom = searchpath / application_default_template_path() / filename
    if tmpl_custom.exists():
        return tmpl_custom.read_text(encoding=encoding)
    return default_content
