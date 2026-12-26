# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""The text of a page: from Markdown with tags to HTML, and to the layout that it is put in."""

import logging
import os
import re
from pathlib import Path

from ssss.common.application.variables import (
    application_default_template_extension,
    application_default_template_file,
    application_default_template_path,
    shared_directory,
)
from ssss.common.md import PAGE_EXTENSIONS, converter, header_and_body
from ssss.render.engine import JinjaEngine

logger = logging.getLogger(__name__)

HAS_A_TAG = re.compile(r"\{[{%#]")
END_OF_HEADER = "\ue000end-of-header\ue000"


def markdown_text(text, meta, site_variables, helpers, filters=None) -> str:
    """Fill in the tags in a Markdown page, such as ``{{ title }}``. The result is still Markdown.

    The front matter and the text are kept apart meanwhile. Otherwise a tag that removes the empty line between them, such as
    ``{%- set a = 1 %}``, would make the text a part of the front matter.

    Args:
        text: The whole page.
        meta: Its front matter, which its tags can use.
        site_variables: What the settings give to every page. The front matter wins over them.
        helpers: The functions that the tags can call. They win over the front matter and the settings.
        filters: More filters that the tags can use, by name.

    Returns:
        The whole page, with its front matter.

    Raises:
        jinja2.TemplateSyntaxError: If a tag isn't correct. Other errors come from what the tags do.
    """
    header, body = header_and_body(text)
    engine = JinjaEngine(variables=site_variables, filters=filters)
    return engine.parse(header + END_OF_HEADER + body).render(meta | helpers).replace(END_OF_HEADER, "")


def to_html(text, *more) -> str:
    r"""Turn Markdown into HTML.

    Args:
        text: The page. Its front matter is left out of the HTML.
        *more: More extensions to Markdown, from ``page_extension``.

    Returns:
        The HTML, without a layout.

    Example:
        >>> to_html("Title: Pets\n\n# Cats")
        '<h1>Cats</h1>'
    """
    return converter(*PAGE_EXTENSIONS, *more).convert(text)


def find_template(site, name) -> str:
    """Find the layout of a page.

    The site's own layouts come first: that of the page, then that of its directory, then the default one. The layouts that
    come with ssss are only used by a site without a default layout of its own.

    Args:
        site: The ``Site``.
        name: The source file of the page.

    Returns:
        The path of the layout, counted from the source, such as ``_templates/blog.j2``. If the page and its directory have
        none, it is the default layout.
    """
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
    """Name the layouts that a page could have.

    Args:
        name: The source file of the page.

    Returns:
        The paths, with that of the page first and then that of its directory. A page at the top has no directory.

    Example:
        >>> _layouts("blog/first.md")
        ['_templates/blog/__first.j2', '_templates/blog.j2']
        >>> _layouts("v1.2.md")
        ['_templates/__v1.2.j2', '_templates/__v1.j2']
    """
    page = Path(name)
    stems = dict.fromkeys((page.stem, page.name.split(".")[0]))
    layouts = [page.parent / ("__" + stem) for stem in stems] + [page.parent] * (page.parent != Path())
    return [application_default_template_path() + layout.as_posix() + application_default_template_extension()
            for layout in layouts]
