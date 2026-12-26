# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Templates with Jinja. No other module of ssss imports Jinja.

A template that the site lacks is taken from the shared ones that come with ssss.
"""

import traceback
import unicodedata
from contextlib import contextmanager

from jinja2 import Environment, FileSystemLoader, TemplateNotFound, TemplateSyntaxError
from jinja2.filters import FILTERS as DEFAULT_FILTERS
from jinja2.meta import find_undeclared_variables

from ssss.common.application.variables import (
    application_default_encoding,
    application_default_followlinks,
    application_default_template_path,
    read_shared_file,
    shared_directory,
    shared_files,
)
from ssss.common.md import iso_date, iso_moment, markdown_escape, readable_date
from ssss.render.contract import Engine


SHARED = FileSystemLoader(shared_directory())
SHARED_PREFIX = "ssss/"
FILTERS = {read.__name__: read for read in (iso_date, iso_moment, markdown_escape, readable_date)}


def filter_names() -> set[str]:
    """List the filters that every template has.

    Returns:
        The names of those from Jinja and from ssss.
    """
    return {*DEFAULT_FILTERS, *FILTERS}


def names_in_shared_templates() -> set[str]:
    """List the names that the templates of ssss read.

    Returns:
        The names, such as ``image`` and ``posts``.
    """
    environment = Environment()
    environment.filters.update(FILTERS)
    templates = (environment.parse(read_shared_file(name)) for name in shared_files()
                 if name.startswith(application_default_template_path()))
    return set().union(*map(find_undeclared_variables, templates))


@contextmanager
def errors_that_name(source):
    """Make errors say in which file and on which line they are, for the one who wrote it.

    It is used with ``with``, around the reading and rendering of a source file.

    Args:
        source: The file to name when the error doesn't come from another one, such as a layout.

    Yields:
        Nothing.

    Raises:
        FileNotFoundError: If a template is missing.
        ValueError: If a template has an error, if anything goes wrong when it is filled in, or if the encoding of the site
            lacks a letter. Any other error goes through unchanged.
    """
    try:
        yield
    except TemplateNotFound as e:
        raise FileNotFoundError(source + ": " + str(e.name) + " is missing") from e
    except TemplateSyntaxError as e:
        raise ValueError(_place(e.filename or source, e.lineno) + str(e.message)) from e
    except Exception as e:
        frame = _innermost_template_frame(e)
        if frame:
            raise ValueError(_place(frame["__file__"] or source, frame["line"], source) + str(e)) from e
        if isinstance(e, UnicodeEncodeError):
            raise ValueError(source + ": the encoding lacks " + _named(e.object[e.start])
                             + ". It can come from the page, ssss.yml, or the name of a page without a Title") from e
        raise


def _named(letter) -> str:
    r"""Name a letter that can't be written, in a way that every terminal can show.

    Args:
        letter: The letter.

    Returns:
        Its code and its name in Unicode.

    Example:
        >>> print(_named("\u00e5"))
        '\xe5' (LATIN SMALL LETTER A WITH RING ABOVE)
    """
    return ascii(letter) + " (" + unicodedata.name(letter, "a letter without a name") + ")"


def _place(file, line, source=None) -> str:
    """Write where an error is.

    Args:
        file: The file of the template. Jinja gives a name such as ``<template>`` to a text that isn't from a file.
        line: The number of the line.
        source: The file to name for a text that isn't from a file. It is only needed then.

    Returns:
        The beginning of an error message.

    Example:
        >>> _place("base.html", 3), _place("<template>", 3, "blog/a.md")
        ('base.html, line 3: ', 'blog/a.md, line 3: ')
    """
    is_parsed_text = file.startswith("<")
    return (source if is_parsed_text else file) + ", line " + str(line) + ": "


def _innermost_template_frame(error) -> dict | None:
    """Find the template that an error comes from, when one includes another.

    Args:
        error: The error, after it was raised.

    Returns:
        What Jinja knows about the template, with its file as ``__file__`` and the number of the line as ``line``. ``None`` if
        the error comes from no template.
    """
    frames = [frame.f_globals | {"line": line} for frame, line in traceback.walk_tb(error.__traceback__)
              if "__jinja_exception__" in frame.f_globals]
    return frames[-1] if frames else None


class _Loader(FileSystemLoader):
    """Reads templates from the source, and those that it lacks from the shared ones."""

    def get_source(self, environment, template):
        """Read a template. Jinja calls it.

        A name that starts with ``ssss/`` leads to the shared template, even if the site has one with the same name. So a
        template can build on the one that it replaces.

        Args:
            environment: The settings of Jinja.
            template: The path of the template, counted from the source.

        Returns:
            The text, the file, and a function that tells if the file is unchanged.

        Raises:
            ValueError: If there is no source to read from. It happens when the text of a page includes a file.
            UnicodeError: If the file has another encoding than the site.
            jinja2.TemplateNotFound: If neither the source nor ssss has the template.
        """
        if not self.searchpath:
            raise ValueError("only layouts can include " + template)
        try:
            return super().get_source(environment, template)
        except UnicodeError as e:
            raise UnicodeError("Unable to decode " + template + ": " + str(e)) from e
        except TemplateNotFound:
            return SHARED.get_source(environment, template.removeprefix(SHARED_PREFIX))


class JinjaEngine(Engine):
    """The ``Engine`` of ssss. Its templates also have filters for dates and for Markdown."""

    def __init__(self, searchpath=(), encoding=application_default_encoding(), followlinks=application_default_followlinks(),
                 variables=None, autoescape=False, filters=None):
        """Prepare the reading of templates.

        Args:
            searchpath: The source directory. Without it, there are no files to get or to include, and only ``parse`` is of
                use.
            encoding: The encoding of the source files.
            followlinks: Whether ``names`` also lists what is in directories that are symbolic links.
            variables: What every template can use, by name. ``None`` gives nothing extra.
            autoescape: Whether to escape everything that a template inserts. It is for XML. Pages and layouts escape
                themselves.
            filters: More filters, by name. They win over those of ssss and Jinja.
        """
        super().__init__()
        self.__environment = Environment(
            loader=_Loader(searchpath, encoding=encoding, followlinks=followlinks), autoescape=autoescape
        )
        self.__environment.filters.update(FILTERS | (filters or {}))
        self.__environment.globals.update(variables or {})

    def names(self):
        """List every file of the source, also hidden ones, drafts and images.

        Returns:
            Their paths, sorted. The shared templates aren't in it. Empty if there is no source.
        """
        return self.__environment.list_templates()

    def get(self, name):
        """Read a file as a template.

        Args:
            name: Its path, counted from the source. If the source lacks it, the shared one is used.

        Returns:
            The template.

        Raises:
            ValueError: If the engine has no source, or if the file has another encoding, as ``UnicodeError``.
            jinja2.TemplateNotFound: If there is no such file.
            jinja2.TemplateSyntaxError: If the file isn't a correct template.
        """
        return self.__environment.get_template(name)

    def parse(self, text):
        """Make a template of a text.

        Args:
            text: The text.

        Returns:
            The template.

        Raises:
            jinja2.TemplateSyntaxError: If the text isn't a correct template.

        Example:
            >>> JinjaEngine(variables={"name": "Ann"}).parse("Hello {{ name }}").render()
            'Hello Ann'
        """
        return self.__environment.from_string(text)
