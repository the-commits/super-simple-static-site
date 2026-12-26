# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""An extension to Markdown that lets a page be read before all its images have come."""

from html import unescape

from markdown.extensions import Extension
from markdown.treeprocessors import Treeprocessor
from markdown.util import AMP_SUBSTITUTE

AFTER_ALL_OTHERS = -1
MARK_OF_FULL_SIZE = "data-full-size"


class LazyImages(Extension):
    """Tells browsers to wait with the images that aren't seen yet, and how much space they need.

    Only images that are written in Markdown are changed, not those in HTML.

    Attributes:
        page: The source file of the page that is converted. Set it before each page.
    """

    def __init__(self, size_of):
        """Prepare the extension.

        Args:
            size_of: A function that takes the source file of a page and the address of an image, as it is written there, and
                gives the width and the height. ``None`` if they aren't known.
        """
        super().__init__()
        self.page = ""
        self.__size_of = size_of

    def extendMarkdown(self, md):
        """Add the extension. Python-Markdown calls it.

        Args:
            md: The converter.
        """
        md.treeprocessors.register(_Images(md, self), "ssss_images", AFTER_ALL_OTHERS)

    def describe(self, image, is_first):
        """Write what a browser needs to know in one image. What is there already is kept.

        The size is that of the file, and is marked as such. So a stylesheet can make those images fit the page, and leave a
        size that someone has chosen.

        The first image is loaded at once, since it is often seen when the page opens.

        Args:
            image: The element.
            is_first: Whether it is the first one of the page.
        """
        _add(image, decoding="async")
        size = self.__size_of(self.page, unescape(image.get("src", "").replace(AMP_SUBSTITUTE, "&")))
        if size and "width" not in image.attrib and "height" not in image.attrib:
            image.set(MARK_OF_FULL_SIZE, "")
            _add(image, height=str(size[1]), width=str(size[0]))
        if not is_first:
            _add(image, loading="lazy")


class _Images(Treeprocessor):
    """Finds the images of a page."""

    def __init__(self, md, lazy):
        """Prepare for a converter.

        Args:
            md: The converter.
            lazy: The ``LazyImages``.
        """
        super().__init__(md)
        self.__lazy = lazy

    def run(self, root):
        """Go through a page. Python-Markdown calls it.

        Args:
            root: The page.
        """
        for number, image in enumerate(root.iter("img")):
            self.__lazy.describe(image, is_first=number == 0)


def _add(element, **attributes):
    """Add attributes that an element doesn't have.

    Args:
        element: The element.
        **attributes: Their names and values.
    """
    for name, value in attributes.items():
        element.attrib.setdefault(name, value)
