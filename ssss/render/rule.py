# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

from ssss.common.md import front_matter, iso_date, read_meta
from ssss.render.breadcrumbs import breadcrumbs
from ssss.render.contract import Rule
from ssss.render.heading import heading_apart
from ssss.render.listing import posts
from ssss.render.page import body, find_template, variables
from ssss.render.specification import Binary, Matching
from ssss.render.value import MarkdownName, MarkdownUrl, Name, OutputName


class MarkdownRule(Matching, Rule):
    """A matching Markdown file becomes a page: its content placed in a layout."""

    def __init__(self, pattern):
        super().__init__(pattern)
        self.__pattern = pattern

    def output(self, published):
        return OutputName(published)

    def meta(self, path, encoding):
        return read_meta(path, encoding)

    def render(self, site, name):
        template = site.get_template(name)
        published = site.route.published(name)
        source = (template, self.__pattern, site.variables, site.route, site.names, site.encoding)
        page = variables(*source)
        helpers = {"posts": lambda directory: posts(site.searchpath, directory, *source[1:2], *source[3:])}
        context = _without(site.variables, helpers | heading_apart(page)) | page
        context["page_url"] = site.route.page_url(published)
        context["breadcrumbs"] = breadcrumbs(site, name, context)
        if site.agent_ready and not self.__is_taken(MarkdownName(published), site, name):
            context["markdown_url"] = MarkdownUrl(published).value()
            site.write_copy(MarkdownName(published), _described(context, site.variables) + "\n" + body(*source))
        site.write(self.output(published), site.get_template(find_template(site, template)), context)

    def __is_taken(self, copy, site, name) -> bool:
        """Another source file, which isn't a page, is published under the same name."""
        source = site.sources.get(copy.value(), name)
        return source != name and not self.is_satisfied_by(source)


def _without(taken, offered) -> dict:
    return {name: value for name, value in offered.items() if name not in taken}


def _described(page, site) -> str:
    return front_matter({
        "title": page.get("title", site.get("title")),
        "description": page.get("description", site.get("description")),
        "date": iso_date(page.get("date")),
        "url": site["url"].rstrip("/") + page["page_url"],
    })


class _KeptRule(Rule):
    """A file that isn't a page keeps its name, and says nothing about itself."""

    def output(self, published):
        return Name(published)

    def meta(self, path, encoding):
        return {}


class CopyRule(Binary, _KeptRule):
    """A binary file is copied unchanged, e.g. an image."""

    def render(self, site, name):
        site.copy(name, self.output(site.route.published(name)))


class PlainRule(_KeptRule):
    """Any text file is rendered as itself, e.g. a stylesheet."""

    def is_satisfied_by(self, name):
        return True

    def render(self, site, name):
        site.write(self.output(site.route.published(name)), site.get_template(name), {"breadcrumbs": []})
