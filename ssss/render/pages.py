# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Reading the pages of the source, and turning them into HTML, with the steps where others can change them."""

import os
from contextlib import suppress
from typing import NamedTuple

from ssss.common.md import header_and_body, meta_of, read_meta, read_text
from ssss.common.steps import Steps
from ssss.render.cache import read_again
from ssss.render.heading import heading_text
from ssss.render.page import HAS_A_TAG, to_html


class PageReader:
    """Reads the source files of pages, through the step ``read``."""

    def __init__(self, searchpath, encoding, steps=None, remember=read_again):
        """Prepare to read. No file is read yet.

        Args:
            searchpath: The source directory.
            encoding: The encoding of the source files.
            steps: The ``Steps`` of the build. Without it, nothing can change what is read.
            remember: A function that is used as ``FileCache.of_file``.
        """
        super().__init__()
        self.encoding = encoding
        self.steps = steps or Steps()
        self.__searchpath = searchpath
        self.__remember = remember
        self.__changed = {}

    def text(self, name) -> str:
        """Read a whole page.

        Args:
            name: The source file.

        Returns:
            Its text, as the hooks want it. They are only asked once for each page.

        Raises:
            OSError: If the file can't be read.
            UnicodeError: If the file has another encoding.
        """
        if name in self.__changed:
            return self.__changed[name]
        text = self.steps.run("read", name, lambda: read_text(self.__path(name), self.encoding))
        if self.steps.changes("read"):
            self.__changed[name] = text
        return text

    def front_matter(self, name) -> dict:
        """Read what a page says about itself. No more of the file than that is read, unless a hook wants the whole page.

        Args:
            name: The source file.

        Returns:
            The front matter, with keys in lower case.

        Raises:
            OSError: If the file can't be read.
            UnicodeError: If the file has another encoding.
        """
        return meta_of(self.text(name)) if self.steps.changes("read") else self.front_matter_in_file(name)

    def front_matter_in_file(self, name) -> dict:
        """Read what is written in the front matter of a page, whatever the hooks want.

        Args:
            name: The source file.

        Returns:
            The front matter, with keys in lower case.

        Raises:
            OSError: If the file can't be read.
            UnicodeError: If the beginning of the file has another encoding.
        """
        path = self.__path(name)
        return self.__remember("front matter", path, lambda: read_meta(path, self.encoding))

    def remember(self, kind, name, make, *steps) -> object:
        """Keep something that is made from a page until its file changes, but not if a hook has a part in it.

        Args:
            kind: What it is, as in ``FileCache.of_file``.
            name: The source file.
            make: A function without arguments that makes it.
            *steps: The steps that it goes through.

        Returns:
            What the function gives.
        """
        return make() if self.steps.changes(*steps) else self.__remember(kind, self.__path(name), make)

    def of_file(self, kind, name, make) -> object:
        """Keep something that is made from a file that isn't a page, such as an image, until the file changes.

        Args:
            kind: What it is, as in ``FileCache.of_file``.
            name: The source file.
            make: A function that takes the full path of the file and makes it.

        Returns:
            What the function gives.
        """
        path = self.__path(name)
        return self.__remember(kind, path, lambda: make(path))

    def __path(self, name):
        """Find the full path of a source file.

        Args:
            name: Its path, counted from the source.

        Returns:
            The full path.
        """
        return os.path.join(self.__searchpath, name)


class Converted(NamedTuple):
    """The text of a page, without a layout.

    Attributes:
        markdown: The page as Markdown, with its tags filled in. It has its front matter, or an empty line in place of it.
        html: Its text as HTML.
    """

    markdown: str
    html: str


class Converter:
    """Turns pages into HTML, and finds their headings, without converting the same page twice.

    A list of posts needs the headings before the pages are rendered. What is made for it is kept until the page itself needs
    it.
    """

    def __init__(self, reader, extensions=(), in_markdown=None, images=None):
        """Start without any pages.

        Args:
            reader: The ``PageReader`` of the site.
            extensions: More extensions to Markdown, from ``page_extension``.
            in_markdown: A function that calls the one it gets, which converts a page, and raises ``ValueError`` if an
                extension has a mistake. It must be there if there are extensions.
            images: The ``DescribedImages``, if images are to be described for browsers.
        """
        self.__extensions = extensions
        self.__in_markdown = in_markdown
        self.__images = images
        self.__reader = reader
        self.__steps = reader.steps
        self.__converted = {}
        self.__headings = {}
        self.__headings_of_converted = {}

    def heading_of(self, name) -> str:
        """Find the first heading of a page that may not be rendered yet.

        Args:
            name: The source file.

        Returns:
            The heading as plain text. Empty if there is none, if the page has tags, if the file has another encoding, or if
            the encoding lacks a letter of the heading. The tags could change the heading, and they can't be filled in here,
            since they may ask for the list that the heading is for.
        """
        if name not in self.__headings:
            self.__headings[name] = self.__reader.remember(
                "heading", name, lambda: self.__heading_that_fits(name), "read", "markdown", "html")
        return self.__headings[name]

    def __heading_that_fits(self, name):
        """Find the heading, if it can be read and written in the encoding of the site.

        Args:
            name: The source file.

        Returns:
            The heading. Empty if there is none, or if it can't be used.
        """
        with suppress(UnicodeError):
            text = self.__reader.text(name).removesuffix("\n")
            if HAS_A_TAG.search(text):
                return ""
            if name not in self.__headings_of_converted:
                self.__converted[name] = self.__convert(name, lambda: text)
            heading = self.__headings_of_converted[name]
            heading.encode(self.__reader.encoding)
            return heading
        return ""

    def convert(self, name, fill_in) -> Converted:
        """Turn a page into HTML, or give what was made when its heading was looked for. That is given once.

        Args:
            name: The source file, or the name of a page that has none.
            fill_in: A function without arguments that gives the whole page as Markdown, with its tags filled in.

        Returns:
            The page as Markdown and as HTML. Errors in the tags come as Jinja raises them.
        """
        return self.__converted.pop(name, None) or self.__convert(name, fill_in)

    def __convert(self, name, fill_in):
        """Turn a page into HTML, in the steps ``markdown`` and ``html``.

        Args:
            name: The source file.
            fill_in: A function without arguments that gives the page, as in ``convert``.

        Returns:
            The ``Converted`` page. A text that a hook may have changed starts with an empty line instead of the front matter,
            so that no part of it is taken for front matter.
        """
        if self.__steps.changes("markdown"):
            markdown = "\n" + self.__steps.run("markdown", name, lambda: header_and_body(fill_in())[1])
        else:
            markdown = self.__steps.run("markdown", name, fill_in)
        html = self.__steps.run("html", name, lambda: self.__to_html(name, markdown))
        self.__headings_of_converted[name] = heading_text(html, bool(self.__extensions))
        return Converted(markdown, html)

    def __to_html(self, name, text):
        """Turn Markdown into HTML with the extensions of the site.

        Args:
            name: The source file.
            text: The page as Markdown.

        Returns:
            The HTML.

        Raises:
            ValueError: If an extension has a mistake.
        """
        extensions = self.__extensions
        if self.__images:
            self.__images.page = name
            extensions = (self.__images, *extensions)
        if not self.__extensions:
            return to_html(text, *extensions)
        try:
            return self.__in_markdown(lambda: to_html(text, *extensions))
        except ValueError as e:
            raise ValueError(name + ": " + str(e)) from e
