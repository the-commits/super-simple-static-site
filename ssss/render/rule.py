# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

from ssss.render.contract import Rule
from ssss.render.page import find_template, variables
from ssss.render.specification import Binary, Matching
from ssss.render.value import Name, OutputName, PageUrl


class MarkdownRule(Matching, Rule):
    """A matching Markdown file becomes a page: its content placed in a layout."""

    def __init__(self, pattern):
        super().__init__(pattern)
        self.__pattern = pattern

    def render(self, site, name):
        template = site.get_template(name)
        published = site.route.published(name)
        context = variables(template, self.__pattern, site.variables, site.route, site.names, site.encoding)
        context["page_url"] = PageUrl(published).value()
        site.write(OutputName(published), site.get_template(find_template(site, template)), context)


class CopyRule(Binary, Rule):
    """A binary file is copied unchanged, e.g. an image."""

    def render(self, site, name):
        site.copy(name, Name(site.route.published(name)))


class PlainRule(Rule):
    """Any text file is rendered as itself, e.g. a stylesheet."""

    def is_satisfied_by(self, name):
        return True

    def render(self, site, name):
        site.write(Name(site.route.published(name)), site.get_template(name), {})
