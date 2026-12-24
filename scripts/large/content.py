# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

from datetime import date, timedelta

from large.png import grey_png

FIRST_DAY = date(1999, 1, 1)
TOPICS = 40
SMALLEST_IMAGE = (320, 200)


def write_content(source, posts, images):
    addresses = [_write_image(source, number) for number in range(1, images + 1)]
    for number in range(1, posts + 1):
        (source / "blog" / post_name(number)).write_text(_post(number, addresses), encoding="utf-8")


def post_name(number) -> str:
    return "post-" + str(number).zfill(6) + ".md"


def _write_image(source, number) -> str:
    width, height = (side * number for side in SMALLEST_IMAGE)
    name = "static/images/grey-" + str(width) + "x" + str(height) + ".png"
    (source / name).parent.mkdir(parents=True, exist_ok=True)
    (source / name).write_bytes(grey_png(width, height, shade=(number * 60) % 256))
    return "/" + name


def _post(number, addresses) -> str:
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
