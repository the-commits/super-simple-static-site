# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import logging
import os
from pathlib import Path

import markdown

from ssss.common.application.variables import application_default_data, application_default_encoding, \
    application_default_template_file, application_default_template_path, application_default_template_extension
from ssss.common.md.info import markdown_escape, read_meta
from ssss.render.engine import JinjaEngine
from ssss.render.listing import posts
from ssss.render.route import BlogRoute

logger = logging.getLogger(__name__)


def variables(template, data=application_default_data(), site_variables=None, route=BlogRoute(), names=None,
              encoding=application_default_encoding()) -> dict:
    """Return the frontmatter of a Markdown file, and its body as HTML in ``content``.

    The body may use the frontmatter and, where that says nothing, the variables of the site.
    ``posts()`` in the body lists from ``names``, see there.
    """
    raw_content = Path(template.filename).read_text(encoding=encoding)
    returned_variables = read_meta(template.filename, encoding)

    engine = JinjaEngine(filters={"markdown_escape": markdown_escape}, variables=site_variables)
    # Passed after the frontmatter so a "posts" key can't hide the helper.
    rendered_markdown = engine.parse(raw_content).render(
        returned_variables, posts=lambda directory: posts(_searchpath(template), directory, data, route, names, encoding)
    )

    md = markdown.Markdown(extensions=["meta", "fenced_code", "tables", "sane_lists"])
    returned_variables["content"] = md.convert(rendered_markdown)

    return returned_variables


def _searchpath(template) -> Path:
    """Return the source directory, derived from the template's name relative to it."""
    filename = Path(template.filename)
    name = getattr(template, "name", None)
    if not name:
        raise ValueError("Cannot find the source directory of " + str(filename) + ": template has no name")
    return filename.parents[len(Path(name).parts) - 1]


def find_template(site, data) -> str:
    """Return the name of the layout for a page: its own, its directory's, or the default."""
    layouts = _layouts(data.name)
    for layout in layouts:
        if os.path.exists(os.path.join(site.searchpath, layout)):
            return layout

    default_template = application_default_template_file()
    logger.info("No template found for %s", data.name)
    logger.info("Looking at: %s, using default template: %s", ", ".join(layouts), default_template)
    return default_template


def _layouts(name) -> list[str]:
    """Return the names a layout made for this page can have, the most specific first."""
    page = Path(name)
    own = page.parent / ("__" + page.name.split(".")[0])
    layouts = [own] if page.parent == Path() else [own, page.parent]
    return [application_default_template_path() + layout.as_posix() + application_default_template_extension()
            for layout in layouts]
