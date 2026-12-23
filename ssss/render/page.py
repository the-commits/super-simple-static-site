# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import logging
import os
from pathlib import Path

import markdown

from ssss.common.application.variables import application_default_data, application_default_encoding, \
    application_default_template_file, application_default_template_path, application_default_template_extension, \
    shared_directory
from ssss.common.md.info import markdown_escape, read_meta, read_text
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
    returned_variables = read_meta(template.filename, encoding)

    md = markdown.Markdown(extensions=["meta", "fenced_code", "tables", "sane_lists"])
    returned_variables["content"] = md.convert(
        _render(template, returned_variables, data, site_variables, route, names, encoding))

    return returned_variables


def body(template, data=application_default_data(), site_variables=None, route=BlogRoute(), names=None,
         encoding=application_default_encoding()) -> str:
    """Return the body of a Markdown file as Markdown, without its frontmatter. The same arguments as ``variables``."""
    rendered = _render(template, read_meta(template.filename, encoding), data, site_variables, route, names, encoding)
    return "\n".join(_without_meta(rendered.split("\n"))).strip("\n") + "\n"


def _without_meta(lines) -> list:
    """Leave out as many lines as Markdown reads as frontmatter. It expands tabs first, but the body keeps its own."""
    md = markdown.Markdown(extensions=["meta"])
    rest = md.preprocessors["meta"].run([line.expandtabs(md.tab_length) for line in lines])
    return lines[len(lines) - len(rest):]


def _render(template, meta, data, site_variables, route, names, encoding) -> str:
    engine = JinjaEngine(filters={"markdown_escape": markdown_escape}, variables=site_variables)
    helpers = {"posts": lambda directory: posts(_searchpath(template), directory, data, route, names, encoding)}
    return engine.parse(read_text(template.filename, encoding)).render(meta | helpers)


def _searchpath(template) -> Path:
    """Return the source directory, derived from the template's name relative to it."""
    filename = Path(template.filename)
    name = getattr(template, "name", None)
    if not name:
        raise ValueError("Cannot find the source directory of " + str(filename) + ": template has no name")
    return filename.parents[len(Path(name).parts) - 1]


def find_template(site, data) -> str:
    """Return the name of the layout for a page: its own, its directory's, or the default. The site's come before ssss's."""
    layouts = _layouts(data.name)
    default_template = application_default_template_file()
    has_its_own_default = os.path.exists(os.path.join(site.searchpath, default_template))
    directories = [site.searchpath] if has_its_own_default else [site.searchpath, shared_directory()]
    found = next((layout for directory in directories for layout in layouts
                  if os.path.exists(os.path.join(directory, layout))), None)
    if found:
        return found

    logger.info("No template found for %s", data.name)
    logger.info("Looking at: %s, using default template: %s", ", ".join(layouts), default_template)
    return default_template


def _layouts(name) -> list[str]:
    """Return the names a layout made for this page can have, the most specific first."""
    page = Path(name)
    stems = dict.fromkeys((page.stem, page.name.split(".")[0]))
    layouts = [page.parent / ("__" + stem) for stem in stems] + [page.parent] * (page.parent != Path())
    return [application_default_template_path() + layout.as_posix() + application_default_template_extension()
            for layout in layouts]
