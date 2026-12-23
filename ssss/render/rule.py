# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

from ssss.common.application.variables import application_default_template_path
from ssss.common.md import front_matter, iso_date, meta_of, read_meta
from ssss.render.breadcrumbs import breadcrumbs
from ssss.render.contract import Rule
from ssss.render.heading import heading_apart
from ssss.render.page import find_template, markdown_text, to_html, without_front_matter
from ssss.render.specification import Binary, Matching
from ssss.render.value import MarkdownName, MarkdownUrl, Name, OutputName


class _PageRule(Rule):
    """Text becomes a page: its content placed in a layout."""

    def output(self, published):
        return OutputName(published)

    def render(self, site, name):
        published = site.route.published(name)
        text = self.text(site, name)
        page = site.meta(name) | {"content": to_html(text)}
        offered = site.helpers | heading_apart(page) | {"page_topics": site.topics_of_page(name)}
        context = _without(site.variables, offered) | page
        context["page_url"] = site.route.page_url(published)
        context["breadcrumbs"] = breadcrumbs(site, name, context)
        if site.agent_ready and not self.__is_taken(MarkdownName(published), site, name):
            context["markdown_url"] = MarkdownUrl(published).value()
            site.write_copy(MarkdownName(published), _described(context, site.variables) + "\n" + without_front_matter(text))
        site.write(self.output(published), site.get_template(find_template(site, name)), context)

    def __is_taken(self, copy, site, name) -> bool:
        """Another source file, which isn't a page, is published under the same name."""
        source = site.sources.get(copy.value(), name)
        return source != name and not site.is_page(source)


class MarkdownRule(Matching, _PageRule):
    """A matching Markdown file."""

    def meta(self, site, name):
        return read_meta(site.path(name), site.encoding)

    def text(self, site, name):
        return markdown_text(site.path(name), site.encoding, site.variables, site.helpers)


class TopicRule(_PageRule):
    """A list of posts, or of topics, that has no source file of its own."""

    def meta(self, site, name):
        return meta_of(self.text(site, name))

    def text(self, site, name):
        topic = site.generated[name]
        template = site.get_template(application_default_template_path() + ("topic.md" if topic else "topics.md"))
        return template.render(site.helpers | {"topic": topic})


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

    def meta(self, site, name):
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
        context = _without(site.variables, site.helpers) | {"breadcrumbs": []}
        site.write(self.output(site.route.published(name)), site.get_template(name), context)
