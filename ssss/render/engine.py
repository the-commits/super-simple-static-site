# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

from jinja2 import Environment, FileSystemLoader

from ssss.common.application.variables import application_default_encoding, application_default_followlinks
from ssss.render.contract import Engine


class JinjaEngine(Engine):
    """The only place that knows Jinja2. Without a ``searchpath`` it can parse text, but has no named files."""

    def __init__(self, searchpath=(), encoding=application_default_encoding(), followlinks=application_default_followlinks(),
                 filters=None, variables=None, autoescape=False):
        super().__init__()
        self.__environment = Environment(
            loader=FileSystemLoader(searchpath, encoding=encoding, followlinks=followlinks), autoescape=autoescape
        )
        self.__environment.filters.update(filters or {})
        self.__environment.globals.update(variables or {})

    def names(self):
        return self.__environment.list_templates()

    def get(self, name):
        try:
            return self.__environment.get_template(name)
        except UnicodeDecodeError as e:
            raise UnicodeError("Unable to decode " + name + ": " + str(e)) from e

    def parse(self, text):
        return self.__environment.from_string(text)
