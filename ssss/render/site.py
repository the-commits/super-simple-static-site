# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import logging
import os
from functools import cached_property

from ssss.common.application.variables import application_default_blog_directory, shared_static_files
from ssss.render.blog import Blog
from ssss.render.dates import AutomaticDates
from ssss.render.engine import errors_that_name
from ssss.render.links import is_linked, stylesheets_linked_from_build
from ssss.render.listing import posts
from ssss.render.output import Output
from ssss.render.page import Converter
from ssss.render.rule import CopyRule, MarkdownRule, PlainRule, TopicRule
from ssss.render.sources import names_outside
from ssss.render.specification import Visible
from ssss.render.topics import pages_of, same_topic
from ssss.render.value import Name, OutputName

logger = logging.getLogger(__name__)


class Site:
    def __init__(self, config, engine, dates=None):
        self.searchpath = config["searchpath"]
        self.encoding = config["encoding"]
        self.variables = config["env_globals"]
        self.route = config["route"]
        self.agent_ready = config["agent_ready"]
        self.dates = dates or AutomaticDates()
        self.converter = Converter()
        self.output = Output(config["outpath"], self.encoding)
        self.blog = Blog(self.__list_posts, os.path.isdir(self.path(application_default_blog_directory())), self.route)
        self.__meta = {}
        self.__places_without_sources = (config["outpath"], config["settings_file"], config["older_dates_file"])
        self.__rules = [*config["rules"], CopyRule(self.searchpath, self.encoding), PlainRule()]
        self.__topic_rule = TopicRule()
        self.__engine = engine

    @cached_property
    def names(self):
        return names_outside(self.__engine.names(), self.searchpath, self.__places_without_sources)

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
        pages = pages_of(self.blog.topics)
        generated = {name: topic for name, topic in pages.items() if _page(self, name) not in self.__built_from_files}
        self.__warn_about_names_that_almost_match(generated)
        return generated

    def __warn_about_names_that_almost_match(self, generated):
        own = {same_topic(built): name for built, name in self.__built_from_files.items()}
        for name in generated:
            almost = own.get(same_topic(_page(self, name)))
            if almost:
                logger.warning("%s is not the page of a topic. Call it %s if it should be", almost, name)

    def __list_posts(self, directory):
        return posts(self.searchpath, directory, route=self.route, encoding=self.encoding,
                     names=filter(self.__is_listed, self.names), describe=self.__meta_of_file, converter=self.converter)

    def __is_listed(self, name):
        return self.is_page(name) and self.__built_from_files.get(_page(self, name), name) == name

    def is_page(self, name):
        return any(isinstance(rule, MarkdownRule) and rule.is_satisfied_by(name) for rule in self.__rules)

    def heading_of(self, name):
        has_a_heading = self.is_page(name) and name not in self.generated
        return self.converter.heading_in_source(self.path(name), self.encoding) if has_a_heading else ""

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
        return meta | {"topics": self.blog.spelled(meta.get("topics"))}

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
        self.output.write(name, template.render(context))

    def __write_shared_files_that_pages_link_to(self):
        links = stylesheets_linked_from_build(self.output.directory, self.encoding)
        for name in shared_static_files():
            if name not in self.sources and is_linked(name, links):
                self.write(Name(name), self.get_template(name), {})

    def __warn_if_replaced(self, name):
        built = self.__rule(name).output(self.route.published(name)).value()
        used = self.built[built]
        if used != name:
            logger.warning("%s and %s both become %s: %s is used", name, used, built, used)

    def __visible(self):
        return [*self.__visible_files(), *self.generated]

    def __visible_files(self):
        return filter(Visible().is_satisfied_by, self.names)

    def __rule(self, name):
        return self.__topic_rule if name in self.generated else self.__file_rule(name)

    def __file_rule(self, name):
        return next(rule for rule in self.__rules if rule.is_satisfied_by(name))


def _page(site, name) -> str:
    return OutputName(site.route.published(name)).value()
