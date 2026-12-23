# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

from pathlib import Path
from urllib.parse import quote

from ssss.common.application.variables import application_default_output_extension
from ssss.render.contract import Value


class Name(Value):
    """The path of a source file, relative to the source directory."""

    def __init__(self, name):
        super().__init__()
        self.__name = Path(name)

    def value(self):
        return self.__name.as_posix()

    def with_extension(self, extension):
        return self.__name.with_suffix(extension).as_posix()


class OutputName(Name):
    """The path of the page a source file becomes, relative to the output directory."""

    def value(self):
        return self.with_extension(application_default_output_extension())


class Url(OutputName):
    """The address of the page file, encoded so that it works as a link whatever the file is called."""

    def value(self):
        return _address(super().value())


class MarkdownName(Name):
    """The path of the Markdown copy of a page, relative to the output directory."""

    def value(self):
        return self.with_extension(".md")


class MarkdownUrl(MarkdownName):
    """The address of the Markdown copy, encoded like the page's."""

    def value(self):
        return _address(super().value())


class PageUrl(Name):
    """The canonical address of a page on any web server: its file, or the directory of an index."""

    EXTENSION = application_default_output_extension()

    def value(self):
        address, index = _address(self.with_extension(self.EXTENSION)), "index" + self.EXTENSION
        return address.removesuffix(index) if address.endswith("/" + index) else address


class CleanPageUrl(PageUrl):
    """The canonical address where the web server adds the extension itself."""

    EXTENSION = ""


def _address(path) -> str:
    """The path as a link from the site root, byte for byte also when the file name isn't UTF-8."""
    return "/" + quote(path, errors="surrogateescape")
