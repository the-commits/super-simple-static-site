# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Write the posts and images of a large site.

The posts aren't all alike: some lack a title or a date, since ssss then has to find it in another way.
"""

from datetime import date, timedelta

from large.png import grey_png

FIRST_DAY = date(1999, 1, 1)
TOPICS = 40
SMALLEST_IMAGE = (320, 200)


def write_content(source, posts, images):
    """Write the images, and then the posts, which all show every image.

    Args:
        source: The source directory of the site, as a ``Path``. It must have a directory for the blog.
        posts: How many posts to write.
        images: How many images to make, each larger than the one before.
    """
    addresses = [_write_image(source, number) for number in range(1, images + 1)]
    for number in range(1, posts + 1):
        (source / "blog" / post_name(number)).write_text(_post(number, addresses), encoding="utf-8")


def post_name(number) -> str:
    """Name the file of a post, so that the names have the same order as the numbers.

    Args:
        number: The number of the post.

    Returns:
        The file name.

    Example:
        >>> post_name(7)
        'post-000007.md'
    """
    return "post-" + str(number).zfill(6) + ".md"


def _write_image(source, number) -> str:
    """Write an image with a size and a shade of its own.

    Args:
        source: The source directory of the site, as a ``Path``.
        number: The number of the image, from 1. The size grows with it.

    Returns:
        The address of the image on the site.
    """
    width, height = (side * number for side in SMALLEST_IMAGE)
    name = "static/images/grey-" + str(width) + "x" + str(height) + ".png"
    (source / name).parent.mkdir(parents=True, exist_ok=True)
    (source / name).write_bytes(grey_png(width, height, shade=(number * 60) % 256))
    return "/" + name


def _post(number, addresses) -> str:
    """Write the text of a post.

    Args:
        number: The number of the post. It decides the topics, and whether there is a title and a date: every third post has no
            title, and every second has no date.
        addresses: The addresses of the images to show.

    Returns:
        The post as Markdown, with its front matter.
    """
    header = ["Description: What post " + str(number) + " is about",
              "Topics: Topic " + str(number % TOPICS) + ", Topic " + str((number * 7 + 1) % TOPICS)]
    has_a_title = number % 3 > 0
    if has_a_title:
        header.append("Title: Post " + str(number))
    has_a_date = number % 2 == 0
    if has_a_date:
        header.append("Date: " + (FIRST_DAY + timedelta(days=number)).isoformat())
    pictures = ["![Grey picture " + str(at) + "](" + address + ")" for at, address in enumerate(addresses, start=1)]
    words = "Some words about **post " + str(number) + "**, with `code` and a [link](/about.html). " * 4
    text = ("\n\n" + words + "\n\n").join(["", *pictures, ""]).strip()
    return "\n".join(header) + "\n\n# Post " + str(number) + "\n\n" + text + "\n"
