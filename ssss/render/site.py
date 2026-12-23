# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import logging
import os
import shutil
from functools import cached_property
from pathlib import Path

from ssss.common.application.variables import application_default_output_extension, shared_directory, shared_static_files
from ssss.common.fs.directory import create_directory_if_not_exists
from ssss.render.engine import errors_that_name
from ssss.render.links import is_linked, stylesheets_linked_from_page, stylesheets_linked_from_stylesheet
from ssss.render.rule import CopyRule, PlainRule
from ssss.render.specification import Visible
from ssss.render.value import Name

logger = logging.getLogger(__name__)


class Site:
    """The source files, the rules that render them, and the directory they are written to."""

    def __init__(self, config, engine):
        super().__init__()
        self.searchpath = config["searchpath"]
        self.outpath = config["outpath"]
        self.encoding = config["encoding"]
        self.variables = config["env_globals"]
        self.route = config["route"]
        self.agent_ready = config["agent_ready"]
        self.copies = set()
        self.__meta = {}
        self.__rules = [*config["rules"], CopyRule(self.searchpath, self.encoding), PlainRule()]
        self.__engine = engine

    @cached_property
    def names(self):
        """The source files. Looked up once, because every page can list them."""
        return self.__engine.names()

    @cached_property
    def sources(self):
        """The source file behind each published name."""
        return {self.route.published(name): name for name in self.__visible()}

    @cached_property
    def built(self):
        """The source file behind each built one."""
        return {self.__rule(name).output(self.route.published(name)).value(): name for name in self.__visible()}

    def meta(self, name):
        """What a source file says about itself, e.g. its title. Read once, because every page below an index asks for it."""
        if name not in self.__meta:
            self.__meta[name] = self.__rule(name).meta(os.path.join(self.searchpath, name), self.encoding)
        return self.__meta[name]

    def meta_of_built(self, built):
        return self.meta(self.built[built])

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
        template.stream(context).dump(self.__output(name), encoding=self.encoding)

    def write_copy(self, name, text):
        """Write the Markdown copy of a page, and remember that it has one."""
        self.copies.add(name.value())
        with open(self.__output(name), "w", encoding=self.encoding) as file:
            file.write(text)

    def copy(self, source, name):
        shutil.copyfile(os.path.join(self.searchpath, source), self.__output(name))

    def __write_shared_files_that_pages_link_to(self):
        links = self.__stylesheets_linked_from("*" + application_default_output_extension(), stylesheets_linked_from_page) \
            | self.__stylesheets_linked_from("*.css", stylesheets_linked_from_stylesheet)
        for name in shared_static_files():
            if name not in self.sources and is_linked(name, links):
                shutil.copyfile(shared_directory() / name, self.__output(Name(name)))

    def __stylesheets_linked_from(self, files, find):
        root = Path(self.outpath)
        return {link for file in root.rglob(files) if file.is_file()
                for link in find(file.read_text(encoding=self.encoding, errors="replace"),
                                 file.relative_to(root).parent.as_posix())}

    def __warn_if_replaced(self, name):
        built = self.__rule(name).output(self.route.published(name)).value()
        used = self.built[built]
        if used != name:
            logger.warning("%s and %s both become %s: %s is used", name, used, built, used)

    def __visible(self):
        return filter(Visible().is_satisfied_by, self.names)

    def __output(self, name):
        path = os.path.join(self.outpath, name.value())
        create_directory_if_not_exists(os.path.dirname(path))
        return path

    def __rule(self, name):
        return next(rule for rule in self.__rules if rule.is_satisfied_by(name))
