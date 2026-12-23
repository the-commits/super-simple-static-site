# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import logging
import os
from pathlib import Path

import markdown

from ssss.common.application.variables import application_default_template_file, application_default_template_path, \
    application_default_template_extension, shared_directory
from ssss.common.md.info import markdown_escape, read_meta, read_text
from ssss.render.engine import JinjaEngine

logger = logging.getLogger(__name__)


def markdown_text(path, encoding, site_variables, helpers) -> str:
    engine = JinjaEngine(filters={"markdown_escape": markdown_escape}, variables=site_variables)
    return engine.parse(read_text(path, encoding)).render(read_meta(path, encoding) | helpers)


def to_html(text) -> str:
    return markdown.Markdown(extensions=["meta", "fenced_code", "tables", "sane_lists"]).convert(text)


def without_front_matter(text) -> str:
    return "\n".join(_without_meta(text.split("\n"))).strip("\n") + "\n"


def _without_meta(lines) -> list:
    """Leave out as many lines as Markdown reads as frontmatter. It expands tabs first, but the body keeps its own."""
    md = markdown.Markdown(extensions=["meta"])
    rest = md.preprocessors["meta"].run([line.expandtabs(md.tab_length) for line in lines])
    return lines[len(lines) - len(rest):]


def find_template(site, name) -> str:
    """Return the name of the layout for a page: its own, its directory's, or the default. The site's come before ssss's."""
    layouts = _layouts(name)
    default_template = application_default_template_file()
    has_its_own_default = os.path.exists(os.path.join(site.searchpath, default_template))
    directories = [site.searchpath] if has_its_own_default else [site.searchpath, shared_directory()]
    found = next((layout for directory in directories for layout in layouts
                  if os.path.exists(os.path.join(directory, layout))), None)
    if found:
        return found

    logger.info("No template found for %s", name)
    logger.info("Looking at: %s, using default template: %s", ", ".join(layouts), default_template)
    return default_template


def _layouts(name) -> list[str]:
    """Return the names a layout made for this page can have, the most specific first."""
    page = Path(name)
    stems = dict.fromkeys((page.stem, page.name.split(".")[0]))
    layouts = [page.parent / ("__" + stem) for stem in stems] + [page.parent] * (page.parent != Path())
    return [application_default_template_path() + layout.as_posix() + application_default_template_extension()
            for layout in layouts]
