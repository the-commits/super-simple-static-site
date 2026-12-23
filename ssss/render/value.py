# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

from pathlib import Path
from urllib.parse import quote

from ssss.common.application.variables import application_default_output_extension
from ssss.render.contract import Value


class Name(Value):
    def __init__(self, name):
        super().__init__()
        self.__name = Path(name)

    def value(self):
        return self.__name.as_posix()

    def with_extension(self, extension):
        return self.__name.with_suffix(extension).as_posix()


class OutputName(Name):
    def value(self):
        return self.with_extension(application_default_output_extension())


class Url(OutputName):
    def value(self):
        return _address(super().value())


class MarkdownName(Name):
    def value(self):
        return self.with_extension(".md")


class MarkdownUrl(MarkdownName):
    def value(self):
        return _address(super().value())


class PageUrl(Name):
    EXTENSION = application_default_output_extension()

    def value(self):
        address, index = _address(self.with_extension(self.EXTENSION)), "index" + self.EXTENSION
        return address.removesuffix(index) if address.endswith("/" + index) else address


class CleanPageUrl(PageUrl):
    EXTENSION = ""


def _address(path) -> str:
    return "/" + quote(path, errors="surrogateescape")
