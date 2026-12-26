# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Find the image file that an address in a page leads to, and make smaller copies of it."""

import logging
import posixpath
from functools import partial
from hashlib import sha256
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit

from ssss.common.io import ending_of_smaller, image_size, smaller_image
from ssss.render.value import Name

logger = logging.getLogger(__name__)
DIRECTORY = "resized"
VERSION_OF_COPIES = b"1"
LETTERS_OF_HASH = 20
NAME_OF_A_COPY = r"[0-9a-f]{20}-\d+\.(jpg|png|webp)"


class ImageFiles:
    """Finds the images of a site from the addresses in its pages."""

    def __init__(self, route, source_of, reader, make_copies):
        """Prepare to look for images.

        Args:
            route: The ``Route`` of the site.
            source_of: A function that takes a path in the built site and gives the source file. ``None`` if there is none.
            reader: The ``PageReader`` of the site.
            make_copies: A function that takes the source file of an image and its width, and gives the path and the width of
                each smaller copy, as ``SmallerCopies.make``.
        """
        self.__route = route
        self.__source_of = source_of
        self.__reader = reader
        self.__sizes = {}
        self.__make_copies = make_copies
        self.__copies = {}

    def size_of(self, page, address) -> tuple[int, int] | None:
        """Read how large an image is.

        Args:
            page: The source file of the page.
            address: The address, as it is written in the page.

        Returns:
            The width and the height. ``None`` if the image isn't in the site, or if nobody can say.

        Raises:
            OSError: If the file can't be read.
        """
        source = self.__file_of(page, address)
        if source not in self.__sizes:
            self.__sizes[source] = self.__reader.of_file("size", source, image_size) if source else None
        return self.__sizes[source]

    def copies_of(self, page, address) -> list[tuple[str, int]]:
        """Make the smaller copies of an image. They are only made the first time.

        Args:
            page: The source file of the page.
            address: The address, as it is written in the page. ``size_of`` must know the size.

        Returns:
            The address and the width of each copy, the smallest first. They begin with ``/`` if the address of the image does.
            Otherwise they are counted from the page, so that the site also works in a directory of another site.
        """
        source = self.__file_of(page, address)
        if source not in self.__copies:
            self.__copies[source] = self.__make_copies(source, self.__sizes[source][0])
        start = "/" if address.startswith("/") else self.__way_to_the_top(page)
        return [(start + name, width) for name, width in self.__copies[source]]

    def __way_to_the_top(self, page) -> str:
        """Find how the address of the first page is written on another page.

        Args:
            page: The source file of the other page.

        Returns:
            One ``../`` for each directory, or an empty text.
        """
        directory = posixpath.dirname(self.__route.page_url(self.__route.published(page)))
        return "../" * len(directory.strip("/").split("/")) if directory.strip("/") else ""

    def __file_of(self, page, address):
        """Find the source file of an image.

        Args:
            page: The source file of the page.
            address: The address, as a browser reads it from where the page is published.

        Returns:
            The source file. ``None`` if the address leads out of the site or to nothing.
        """
        try:
            where = urlsplit(urljoin(self.__route.page_url(self.__route.published(page)), address))
        except ValueError:
            return None
        return None if where.scheme or where.netloc else self.__source_of(unquote(where.path).lstrip("/"))


class SmallerCopies:
    """Makes smaller copies of the images in a site."""

    def __init__(self, widths, kept, site_path, output, steps):
        """Prepare to make copies.

        Args:
            widths: The widths of the copies, in pixels.
            kept: The ``KeptFiles`` that has the copies from earlier builds.
            site_path: A function that gives the full path of a source file.
            output: The ``Output`` to write to.
            steps: The ``Steps`` of the build. An image is the step ``resize``.
        """
        self.__widths = sorted(set(widths))
        self.__kept = kept
        self.__path = site_path
        self.__output = output
        self.__steps = steps

    def make(self, source, width) -> list[tuple[str, int]]:
        """Write the copies of one image in the built site.

        Args:
            source: The source file of the image.
            width: Its width.

        Returns:
            The path in the built site and the width of each copy. Those that aren't narrower than the image, or whose files
            aren't smaller, are left out. An image that can't be read gets none, with a warning.

        Raises:
            OSError: If the image can't be read, or a copy can't be written.
        """
        widths = [narrower for narrower in self.__widths if narrower < width]
        try:
            return self.__steps.run("resize", source, lambda: self.__write(source, widths)) if widths else []
        except ValueError as e:
            logger.warning("%s has no smaller copies: %s", source, e)
            return []

    def __write(self, source, widths):
        """Make copies and write them.

        Args:
            source: The source file of the image.
            widths: The widths of the copies.

        Returns:
            The same as ``make``.

        Raises:
            ValueError: If the image is broken.
        """
        image = Path(self.__path(source)).read_bytes()
        name = sha256(VERSION_OF_COPIES + image).hexdigest()[:LETTERS_OF_HASH]
        ending = ending_of_smaller(image)
        made = []
        for width in widths if ending else ():
            file = name + "-" + str(width) + ending
            copy = self.__kept.get(file, partial(smaller_image, image, width))
            if copy and len(copy) < len(image):
                self.__output.write_bytes(Name(DIRECTORY + "/" + file), copy)
                made.append((DIRECTORY + "/" + file, width))
        return made
