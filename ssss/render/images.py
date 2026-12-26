# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Find the image file that an address in a page leads to."""

from urllib.parse import unquote, urljoin, urlsplit

from ssss.common.io import image_size


class ImageFiles:
    """Finds the images of a site from the addresses in its pages."""

    def __init__(self, route, source_of, reader):
        """Prepare to look for images.

        Args:
            route: The ``Route`` of the site.
            source_of: A function that takes a path in the built site and gives the source file. ``None`` if there is none.
            reader: The ``PageReader`` of the site.
        """
        self.__route = route
        self.__source_of = source_of
        self.__reader = reader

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
        return self.__reader.of_file("size", source, image_size) if source else None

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
