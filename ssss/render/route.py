# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import re
from pathlib import PurePosixPath

from ssss.common.application.variables import application_default_blog_directory, application_default_blog_url
from ssss.render.contract import Route
from ssss.render.value import CleanPageUrl, Name, PageUrl


class BlogRoute(Route):
    """The blog is published under a url of its own choice; everything else where it lies."""

    def __init__(self, url=application_default_blog_url(), clean_urls=False):
        super().__init__()
        self.__directory = PurePosixPath(application_default_blog_directory())
        self.__target = _path(url)
        self.__page_url = CleanPageUrl if clean_urls else PageUrl

    def url(self):
        return "/" + self.__target.as_posix()

    def published(self, name):
        return _moved(name, self.__directory, self.__target)

    def source(self, name):
        return _moved(name, self.__target, self.__directory)

    def page_url(self, published):
        return self.__page_url(published).value()


def _path(url) -> PurePosixPath:
    path = PurePosixPath(str(url).strip("/"))
    if not path.parts or ".." in path.parts or not re.fullmatch(r"[\w.~/-]+", str(url)):
        raise ValueError("blog_url must be a path like " + application_default_blog_url() + ": " + str(url))
    return path


def _moved(name, origin, destination) -> str:
    path = PurePosixPath(Name(name).value())
    return (destination / path.relative_to(origin) if origin in path.parents else path).as_posix()
