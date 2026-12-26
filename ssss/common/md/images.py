# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""An extension to Markdown that tells browsers what they need to know about the images of a page."""

from html import unescape

from markdown.extensions import Extension
from markdown.treeprocessors import Treeprocessor
from markdown.util import AMP_SUBSTITUTE

AFTER_ALL_OTHERS = -1
MARK_OF_FULL_SIZE = "data-full-size"


class DescribedImages(Extension):
    """Tells browsers how much space images need, which smaller copies there are, and to wait with those that aren't seen yet.

    Only images that are written in Markdown are changed, not those in HTML.

    Attributes:
        page: The source file of the page that is converted. Set it before each page.
    """

    def __init__(self, files, is_lazy):
        """Prepare the extension.

        Args:
            files: What knows the image files. Its ``size_of`` and ``copies_of`` take the source file of a page and the address
                of an image, as it is written there. The first gives the width and the height, or ``None`` if they aren't
                known. The second gives the address and the width of each smaller copy.
            is_lazy: Whether browsers are to wait.
        """
        super().__init__()
        self.page = ""
        self.__files = files
        self.__is_lazy = is_lazy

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
        address = unescape(image.get("src", "").replace(AMP_SUBSTITUTE, "&"))
        size = self.__files.size_of(self.page, address)
        if size and "width" not in image.attrib and "height" not in image.attrib:
            image.set(MARK_OF_FULL_SIZE, "")
            _add(image, height=str(size[1]), width=str(size[0]))
        if size and "srcset" not in image.attrib:
            self.__add_copies(image, address, size[0])
        if self.__is_lazy:
            _add(image, decoding="async", **({} if is_first else {"loading": "lazy"}))

    def __add_copies(self, image, address, width):
        """Let browsers choose between an image and its smaller copies.

        Args:
            image: The element.
            address: The address of the image.
            width: The width of the image file.
        """
        copies = self.__files.copies_of(self.page, address)
        if copies:
            choices = [*copies, (address.replace(" ", "%20").replace(",", "%2C"), width)]
            shown = image.get("width", "")
            shown = shown if shown.isdecimal() else str(width)
            image.set("srcset", ", ".join(address + " " + str(wide) + "w" for address, wide in choices))
            _add(image, sizes="(max-width: " + shown + "px) 100vw, " + shown + "px")


class _Images(Treeprocessor):
    """Finds the images of a page."""

    def __init__(self, md, images):
        """Prepare for a converter.

        Args:
            md: The converter.
            images: The ``DescribedImages``.
        """
        super().__init__(md)
        self.__images = images

    def run(self, root):
        """Go through a page. Python-Markdown calls it.

        Args:
            root: The page.
        """
        for number, image in enumerate(root.iter("img")):
            self.__images.describe(image, is_first=number == 0)


def _add(element, **attributes):
    """Add attributes that an element doesn't have.

    Args:
        element: The element.
        **attributes: Their names and values.
    """
    for name, value in attributes.items():
        element.attrib.setdefault(name, value)
