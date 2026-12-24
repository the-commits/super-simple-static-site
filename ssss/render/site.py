# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import logging
import os
import shutil
from functools import cached_property
from pathlib import Path

from ssss.common.application.variables import (
    application_default_blog_directory,
    application_default_output_extension,
    shared_static_files,
)
from ssss.common.fs.directory import create_directory_if_not_exists, files_of_build, holds
from ssss.render.dates import AutomaticDates
from ssss.render.engine import errors_that_name
from ssss.render.links import is_linked, stylesheets_linked_from_page, stylesheets_linked_from_stylesheet
from ssss.render.listing import posts
from ssss.render.rule import CopyRule, MarkdownRule, PlainRule, TopicRule
from ssss.render.specification import Visible
from ssss.render.topics import pages_of, posts_by_topic, same_topic, topic_titles, topics_of
from ssss.render.value import Name, OutputName, Url

logger = logging.getLogger(__name__)


class Site:
    def __init__(self, config, engine, dates=None):
        super().__init__()
        self.searchpath = config["searchpath"]
        self.outpath = config["outpath"]
        self.encoding = config["encoding"]
        self.variables = config["env_globals"]
        self.route = config["route"]
        self.agent_ready = config["agent_ready"]
        self.dates = dates or AutomaticDates()
        self.copies = set()
        self.__meta = {}
        self.__posts = {}
        self.__posts_by_topic = {}
        self.__places_without_sources = [place for place in (self.outpath, *config["files_of_ssss"])
                                         if holds(self.searchpath, place)]
        self.__rules = [*config["rules"], CopyRule(self.searchpath, self.encoding), PlainRule()]
        self.__topic_rule = TopicRule()
        self.__engine = engine

    @cached_property
    def names(self):
        return [name for name in self.__engine.names()
                if not any(holds(place, self.path(name)) for place in self.__places_without_sources)]

    @cached_property
    def sources(self):
        return {self.route.published(name): name for name in self.__visible()}

    @cached_property
    def built(self):
        return {_page(self, name): name for name in self.generated} | self.__built_from_files

    @cached_property
    def __built_from_files(self):
        return {self.__file_rule(name).output(self.route.published(name)).value(): name for name in self.__visible_files()}

    @cached_property
    def generated(self):
        pages = pages_of(self.topics)
        generated = {name: topic for name, topic in pages.items() if _page(self, name) not in self.__built_from_files}
        self.__warn_about_names_that_almost_match(generated)
        return generated

    def __warn_about_names_that_almost_match(self, generated):
        own = {same_topic(built): name for built, name in self.__built_from_files.items()}
        for name in generated:
            almost = own.get(same_topic(_page(self, name)))
            if almost:
                logger.warning("%s is not the page of a topic. Call it %s if it should be", almost, name)

    @cached_property
    def topics(self):
        return topics_of(self.__blog, lambda source: self.route.page_url(self.route.published(source)))

    @cached_property
    def __blog(self):
        directory = application_default_blog_directory()
        return self.posts(directory) if os.path.isdir(self.path(directory)) else []

    @cached_property
    def helpers(self):
        return {"posts": self.posts, "all_topics": lambda: self.topics}

    def posts(self, directory, topic=None):
        if directory not in self.__posts:
            self.__posts[directory] = posts(self.searchpath, directory, route=self.route, encoding=self.encoding,
                                            names=filter(self.is_page, self.names), describe=self.__meta_of_file)
            self.__posts_by_topic[directory] = posts_by_topic(self.__posts[directory])
        chosen = self.__posts[directory] if topic is None else self.__posts_by_topic[directory].get(same_topic(topic), [])
        return [dict(post) for post in chosen]

    def topics_of_page(self, name):
        post = self.__post_at.get(Url(self.route.published(name)).value(), {})
        return [self.__topic_called[same_topic(title)] for title in topic_titles(post.get("topics"))]

    @cached_property
    def __post_at(self):
        return {post["url"]: post for post in self.__blog}

    @cached_property
    def __topic_called(self):
        return {same_topic(topic["title"]): topic for topic in self.topics}

    def is_page(self, name):
        return any(isinstance(rule, MarkdownRule) and rule.is_satisfied_by(name) for rule in self.__rules)

    def path(self, name):
        return os.path.join(self.searchpath, name)

    def meta(self, name):
        return self.__meta_from(self.__rule, name)

    def __meta_of_file(self, name):
        return self.__meta_from(self.__file_rule, name)

    def __meta_from(self, rule_of, name):
        if name not in self.__meta:
            self.__meta[name] = rule_of(name).meta(self, name)
        return self.__meta[name]

    def meta_of_built(self, built):
        meta = self.meta(self.built[built])
        return meta | {"topics": [self.__spelled(title) for title in topic_titles(meta.get("topics"))]}

    def __spelled(self, title):
        return self.__topic_called.get(same_topic(title), {"title": title})["title"]

    def render(self):
        for name in self.__visible():
            logger.info("Rendering %s...", name)
            with errors_that_name(name):
                self.__rule(name).render(self, name)
            self.__warn_if_replaced(name)
        self.__write_shared_files_that_pages_link_to()

    def get_template(self, name):
        return self.__engine.get(name)

    def write(self, name, template, context):
        self.__write_text(name, template.render(context))

    def write_copy(self, name, text):
        self.copies.add(name.value())
        self.__write_text(name, text)

    def __write_text(self, name, text):
        with open(self.__output(name), "w", encoding=self.encoding, newline="") as file:
            file.write(text)

    def copy(self, source, name):
        shutil.copyfile(os.path.join(self.searchpath, source), self.__output(name))

    def __write_shared_files_that_pages_link_to(self):
        links = self.__stylesheets_linked_from("*" + application_default_output_extension(), stylesheets_linked_from_page) \
            | self.__stylesheets_linked_from("*.css", stylesheets_linked_from_stylesheet)
        for name in shared_static_files():
            if name not in self.sources and is_linked(name, links):
                self.write(Name(name), self.get_template(name), {})

    def __stylesheets_linked_from(self, files, find):
        root = Path(self.outpath)
        return {link for file in files_of_build(root, files)
                for link in find(file.read_text(encoding=self.encoding, errors="replace"),
                                 file.relative_to(root).parent.as_posix())}

    def __warn_if_replaced(self, name):
        built = self.__rule(name).output(self.route.published(name)).value()
        used = self.built[built]
        if used != name:
            logger.warning("%s and %s both become %s: %s is used", name, used, built, used)

    def __visible(self):
        return [*self.__visible_files(), *self.generated]

    def __visible_files(self):
        return filter(Visible().is_satisfied_by, self.names)

    def __output(self, name):
        path = os.path.join(self.outpath, name.value())
        create_directory_if_not_exists(os.path.dirname(path))
        return path

    def __rule(self, name):
        return self.__topic_rule if name in self.generated else self.__file_rule(name)

    def __file_rule(self, name):
        return next(rule for rule in self.__rules if rule.is_satisfied_by(name))


def _page(site, name) -> str:
    return OutputName(site.route.published(name)).value()
