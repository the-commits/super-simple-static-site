# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import logging
import os

from ssss.common.fs.directory import create_directory_if_not_exists
from ssss.render.rule import PlainRule
from ssss.render.specification import Visible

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
        self.__rules = [*config["rules"], PlainRule()]
        self.__engine = engine

    def render(self):
        for name in filter(Visible().is_satisfied_by, self.__engine.names()):
            template = self.get_template(name)
            logger.info("Rendering %s...", name)
            self.__rule(name).render(self, template)

    def get_template(self, name):
        return self.__engine.get(name)

    def write(self, name, template, context):
        path = os.path.join(self.outpath, name.value())
        create_directory_if_not_exists(os.path.dirname(path))
        template.stream(context).dump(path, encoding=self.encoding)

    def __rule(self, name):
        return next(rule for rule in self.__rules if rule.is_satisfied_by(name))
