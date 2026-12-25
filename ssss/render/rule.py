# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

from pathlib import Path

from ssss.common.application.variables import application_default_template_path
from ssss.common.md import front_matter, iso_moment, meta_of, read_meta, read_text, title_from_name, without_front_matter
from ssss.render.breadcrumbs import breadcrumbs
from ssss.render.contract import Rule
from ssss.render.heading import heading_apart, heading_text
from ssss.render.page import find_template, markdown_text
from ssss.render.specification import Binary, Matching
from ssss.render.value import MarkdownName, MarkdownUrl, Name, OutputName


class _PageRule(Rule):
    def output(self, published):
        return OutputName(published)

    def render(self, site, name):
        published = site.route.published(name)
        text = self.text(site, name)
        trail = breadcrumbs(site, name, site.meta(name))
        page = site.meta(name) | {"content": site.converter.html(text)}
        offered = site.blog.helpers | heading_apart(page) | {"page_topics": site.blog.topics_of_page(name)}
        context = _without(site.variables, offered) | page
        context["page_url"] = site.route.page_url(published)
        context["breadcrumbs"] = trail
        if site.agent_ready and not self.__is_taken(MarkdownName(published), site, name):
            context["markdown_url"] = MarkdownUrl(published).value()
            copy = _described(published, context, site) + "\n" + without_front_matter(text)
            site.output.write_copy(MarkdownName(published), copy)
        site.write(self.output(published), site.get_template(find_template(site, name)), context)

    def __is_taken(self, copy, site, name):
        source = site.sources.get(copy.value(), name)
        return source != name and not site.is_page(source)


class MarkdownRule(Matching, _PageRule):
    def meta(self, site, name):
        path = site.path(name)
        return site.dates.dated(name, read_meta(path, site.encoding), lambda: read_text(path, site.encoding))

    def text(self, site, name):
        return markdown_text(site.path(name), site.encoding, site.meta(name), site.variables, site.blog.helpers)


class TopicRule(_PageRule):
    def __init__(self):
        super().__init__()
        self.__texts = {}

    def meta(self, site, name):
        return meta_of(self.text(site, name))

    def text(self, site, name):
        if name not in self.__texts:
            topic = site.generated[name]
            template = site.get_template(application_default_template_path() + ("topic.md" if topic else "topics.md"))
            self.__texts[name] = template.render(site.blog.helpers | {"topic": topic})
        return self.__texts[name]


def _without(taken, offered) -> dict:
    return {name: value for name, value in offered.items() if name not in taken}


def _described(name, page, site) -> str:
    return front_matter({
        "title": page.get("title") or heading_text(page["content"]) or title_from_name(Path(name).stem),
        "description": page.get("description", site.variables.get("description")),
        "date": iso_moment(page.get("date")),
        "updated": iso_moment(page.get("updated")),
        "url": site.variables["url"].rstrip("/") + page["page_url"],
    }, site.encoding)


class _KeptRule(Rule):
    def output(self, published):
        return Name(published)

    def meta(self, site, name):
        return {}


class CopyRule(Binary, _KeptRule):
    def render(self, site, name):
        site.output.copy(site.path(name), self.output(site.route.published(name)))


class PlainRule(_KeptRule):
    def is_satisfied_by(self, name):
        return True

    def render(self, site, name):
        context = _without(site.variables, site.blog.helpers) | {"breadcrumbs": []}
        site.write(self.output(site.route.published(name)), site.get_template(name), context)
