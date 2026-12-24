# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import re
from pathlib import PurePosixPath
from unicodedata import normalize

from ssss.common.application.variables import application_default_blog_directory

DIRECTORY = PurePosixPath(application_default_blog_directory()) / "topics"
LIST = "index"
UNSAFE_IN_FILE_NAMES = re.compile(r'[\s/\\:*?"<>|%\x00-\x1f]+')
MARKS_A_FILE_THAT_IS_NOT_BUILT = "_."
LONGEST_FILE_NAME_IN_BYTES = 200


def topic_titles(written) -> list[str]:
    lines = written if isinstance(written, list) else [written or ""]
    titles = [_tidied(title) for line in lines for title in line.split(",")]
    return list({same_topic(title): title for title in reversed(titles) if title}.values())[::-1]


def same_topic(title) -> str:
    return _tidied(str(title)).casefold()


def _tidied(title) -> str:
    return normalize("NFC", " ".join(title.split()))


def posts_by_topic(posts) -> dict:
    found = {}
    for post in posts:
        for title in topic_titles(post.get("topics")):
            found.setdefault(same_topic(title), []).append(post)
    return found


def topics_of(posts, url) -> list[dict]:
    spelling = {}
    count = {}
    for title in (title for post in posts for title in topic_titles(post.get("topics"))):
        spelling.setdefault(same_topic(title), title)
        count[same_topic(title)] = count.get(same_topic(title), 0) + 1
    return [{"title": spelling[topic], "count": count[topic], "url": url(source_of(topic))} for topic in sorted(spelling)]


def pages_of(topics) -> dict:
    pages = {(DIRECTORY / (LIST + ".md")).as_posix(): None} if topics else {}
    for topic in topics:
        source = source_of(topic["title"])
        if source in pages:
            other = pages[source]["title"] if pages[source] else "the list of topics"
            raise ValueError("the topics " + other + " and " + topic["title"] + " get the same address. Rename one of them.")
        pages[source] = topic
    return pages


def source_of(title) -> str:
    file = UNSAFE_IN_FILE_NAMES.sub("-", same_topic(title)).lstrip(MARKS_A_FILE_THAT_IS_NOT_BUILT) or "-"
    file = file.encode("utf-8")[:LONGEST_FILE_NAME_IN_BYTES].decode("utf-8", errors="ignore")
    return (DIRECTORY / (file + ".md")).as_posix()
