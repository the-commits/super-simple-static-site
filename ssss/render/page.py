# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import os
from pathlib import Path

import markdown

from ssss.common.application.variables import application_default_data, application_default_template_file, \
    application_default_template_path, application_default_template_extension
from ssss.common.md.info import markdown_escape, read_meta
from ssss.render.engine import JinjaEngine
from ssss.render.listing import posts
from ssss.render.value import OutputName, PageUrl


def variables(template, data=application_default_data()) -> dict:
    """Return the frontmatter of a Markdown file, and its body as HTML in ``content``."""
    raw_content = Path(template.filename).read_text(encoding="utf-8")
    returned_variables = read_meta(template.filename)

    # Passed after the frontmatter so a "posts" key can't hide the helper.
    rendered_markdown = JinjaEngine(filters={"markdown_escape": markdown_escape}).parse(raw_content).render(
        returned_variables, posts=lambda directory: posts(_searchpath(template), directory, data)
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
    default_template = application_default_template_file()

    template_stem = str(Path(data.name).parent)

    if template_stem == ".":
        template_stem = "__" + str(data.name).split(".")[0]

    template = application_default_template_path() + template_stem + application_default_template_extension()
    template_path = os.path.join(site.searchpath, template)

    if not os.path.exists(template_path):
        print("No template found for " + str(data.name))
        print("Looking at: " + template + ", using default template: " + default_template)
        template = default_template

    return template


def run(site, data, **kwargs):
    out = site.outpath / Path(OutputName(data.name).value())
    os.makedirs(out.parent, exist_ok=True)
    kwargs["page_url"] = PageUrl(data.name).value()
    site.get_template(find_template(site, data)).stream(**kwargs).dump(str(out), encoding=site.encoding)
