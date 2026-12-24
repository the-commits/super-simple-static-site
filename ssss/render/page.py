# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import logging
import os
import re
from contextlib import suppress
from pathlib import Path

import markdown

from ssss.common.application.variables import (
    application_default_template_extension,
    application_default_template_file,
    application_default_template_path,
    shared_directory,
)
from ssss.common.md import header_and_body, read_text
from ssss.render.engine import JinjaEngine
from ssss.render.heading import heading_text

logger = logging.getLogger(__name__)

HAS_A_TAG = re.compile(r"\{[{%#]")
END_OF_HEADER = "\ue000end-of-header\ue000"


def markdown_text(path, encoding, meta, site_variables, helpers) -> str:
    header, body = header_and_body(read_text(path, encoding))
    engine = JinjaEngine(variables=site_variables)
    return engine.parse(header + END_OF_HEADER + body).render(meta | helpers).replace(END_OF_HEADER, "")


def to_html(text) -> str:
    return markdown.Markdown(extensions=["meta", "fenced_code", "tables", "sane_lists"]).convert(text)


class Converter:
    def __init__(self):
        self.__converted = {}
        self.__headings = {}

    def heading_in_source(self, path, encoding):
        path = str(path)
        if path not in self.__headings:
            self.__headings[path] = self.__heading_that_fits(path, encoding)
        return self.__headings[path]

    def __heading_that_fits(self, path, encoding):
        with suppress(UnicodeError):
            heading = self.__heading_of(path, encoding)
            heading.encode(encoding)
            return heading
        return ""

    def __heading_of(self, path, encoding):
        text = read_text(path, encoding).removesuffix("\n")
        if HAS_A_TAG.search(text):
            return ""
        html = self.__converted[text] = to_html(text)
        return heading_text(html)

    def html(self, text):
        return self.__converted.pop(text, None) or to_html(text)


def find_template(site, name) -> str:
    layouts = _layouts(name)
    default_template = application_default_template_file()
    has_its_own_default = os.path.exists(os.path.join(site.searchpath, default_template))
    directories = [site.searchpath] if has_its_own_default else [site.searchpath, shared_directory()]
    found = next((layout for directory in directories for layout in layouts
                  if os.path.exists(os.path.join(directory, layout))), None)
    if found:
        return found

    logger.info("No template found for %s", name)
    logger.info("Looking at: %s, using default template: %s", ", ".join(layouts), default_template)
    return default_template


def _layouts(name) -> list[str]:
    page = Path(name)
    stems = dict.fromkeys((page.stem, page.name.split(".")[0]))
    layouts = [page.parent / ("__" + stem) for stem in stems] + [page.parent] * (page.parent != Path())
    return [application_default_template_path() + layout.as_posix() + application_default_template_extension()
            for layout in layouts]
