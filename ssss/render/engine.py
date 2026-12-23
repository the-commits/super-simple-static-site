# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import traceback
from contextlib import contextmanager

from jinja2 import Environment, FileSystemLoader, TemplateNotFound, TemplateSyntaxError

from ssss.common.application.variables import application_default_base_html, application_default_breadcrumbs_template, \
    application_default_encoding, application_default_followlinks, application_default_template_file
from ssss.render.contract import Engine


@contextmanager
def errors_that_name(source):
    try:
        yield
    except TemplateNotFound as e:
        raise FileNotFoundError(source + ": " + str(e.name) + " is missing" + _where_to_get(e.name)) from e
    except TemplateSyntaxError as e:
        raise ValueError(_place(e.filename or source, e.lineno) + str(e.message)) from e
    except Exception as e:
        frame = _innermost_template_frame(e)
        if frame:
            raise ValueError(_place(frame["__file__"] or source, frame["line"], source) + str(e)) from e
        if isinstance(e, UnicodeEncodeError):
            raise ValueError(source + ": " + str(e)) from e
        raise


def _place(file, line, source=None) -> str:
    is_parsed_text = file.startswith("<")
    return (source if is_parsed_text else file) + ", line " + str(line) + ": "


def _innermost_template_frame(error) -> dict | None:
    frames = [frame.f_globals | {"line": line} for frame, line in traceback.walk_tb(error.__traceback__)
              if "__jinja_exception__" in frame.f_globals]
    return frames[-1] if frames else None


def _where_to_get(name) -> str:
    starters = (application_default_template_file(), application_default_base_html(),
                application_default_breadcrumbs_template())
    return ". ssss --scaffold writes the starter templates." if name in starters else ""


class _Loader(FileSystemLoader):
    def get_source(self, environment, template):
        if not self.searchpath:
            raise ValueError("only layouts can include " + template)
        try:
            return super().get_source(environment, template)
        except UnicodeDecodeError as e:
            raise UnicodeError("Unable to decode " + template + ": " + str(e)) from e


class JinjaEngine(Engine):
    """The only place that knows Jinja2. Without a ``searchpath`` it can parse text, but has no named files."""

    def __init__(self, searchpath=(), encoding=application_default_encoding(), followlinks=application_default_followlinks(),
                 filters=None, variables=None, autoescape=False):
        super().__init__()
        self.__environment = Environment(
            loader=_Loader(searchpath, encoding=encoding, followlinks=followlinks), autoescape=autoescape
        )
        self.__environment.filters.update(filters or {})
        self.__environment.globals.update(variables or {})

    def names(self):
        return self.__environment.list_templates()

    def get(self, name):
        return self.__environment.get_template(name)

    def parse(self, text):
        return self.__environment.from_string(text)
