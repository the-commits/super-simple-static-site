# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Topics: how they are read from posts, when two are the same, and which pages they get."""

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
    """Read the topics that a page has.

    Args:
        written: What the front matter says: a text with commas, a list of such texts, or ``None``.

    Returns:
        The topics as they are written, without extra spaces. One that is there twice is given once, with its first spelling
        and its last place. Empty if there are none.

    Example:
        >>> topic_titles("Rust, The  web,"), topic_titles(["Rust", "Go, C"]), topic_titles(None)
        (['Rust', 'The web'], ['Rust', 'Go', 'C'], [])
        >>> topic_titles("Rust, Go, rust")
        ['Go', 'Rust']
    """
    lines = written if isinstance(written, list) else [written or ""]
    titles = [_tidied(title) for line in lines for title in line.split(",")]
    return list({same_topic(title): title for title in reversed(titles) if title}.values())[::-1]


def same_topic(title) -> str:
    """Make a text that is the same for every spelling of a topic.

    Args:
        title: The topic. A number is read as text.

    Returns:
        The topic without capitals and extra spaces. It is for comparing, not for showing.

    Example:
        >>> same_topic("The  Web") == same_topic("the web")
        True
    """
    return _tidied(str(title)).casefold()


def _tidied(title) -> str:
    r"""Remove extra spaces, and write letters with accents in one way.

    A letter such as ``å`` can be stored as one character or as two that look the same.

    Args:
        title: The topic.

    Returns:
        The tidy topic, on one line.

    Example:
        >>> _tidied("  The \n web "), len(_tidied("a\u030a"))
        ('The web', 1)
    """
    return normalize("NFC", " ".join(title.split()))


def posts_by_topic(posts) -> dict:
    """Sort posts into topics.

    Args:
        posts: The posts, with what they say in ``topics``.

    Returns:
        The posts of each topic, in the order they came. The keys are what ``same_topic`` makes of the topics.

    Example:
        >>> posts_by_topic([{"url": "/a", "topics": "Rust"}, {"url": "/b"}])
        {'rust': [{'url': '/a', 'topics': 'Rust'}]}
    """
    found = {}
    for post in posts:
        for title in topic_titles(post.get("topics")):
            found.setdefault(same_topic(title), []).append(post)
    return found


def topics_of(posts, url) -> list[dict]:
    """List the topics that posts have.

    Args:
        posts: The posts, newest first.
        url: A function that takes the source file of a topic's page and gives its address.

    Returns:
        A dict with ``title``, ``count`` and ``url`` for each topic, sorted by name without regard to capitals. The title is
        spelled as in the first post that has it, and the count is the number of posts.

    Example:
        >>> topics_of([{"topics": "Rust"}, {"topics": "rust"}], lambda source: "/" + source)
        [{'title': 'Rust', 'count': 2, 'url': '/blog/topics/rust.md'}]
    """
    spelling = {}
    count = {}
    for title in (title for post in posts for title in topic_titles(post.get("topics"))):
        spelling.setdefault(same_topic(title), title)
        count[same_topic(title)] = count.get(same_topic(title), 0) + 1
    return [{"title": spelling[topic], "count": count[topic], "url": url(source_of(topic))} for topic in sorted(spelling)]


def pages_of(topics) -> dict:
    """Decide which pages the topics get.

    Args:
        topics: The topics, from ``topics_of``.

    Returns:
        The topic for each page, by the name that its source file would have. The first is the list of topics, which has
        ``None``. Empty if there are no topics.

    Raises:
        ValueError: If two topics, or a topic and the list, get the same address.

    Example:
        >>> pages_of([{"title": "Rust"}])
        {'blog/topics/index.md': None, 'blog/topics/rust.md': {'title': 'Rust'}}
    """
    pages = {(DIRECTORY / (LIST + ".md")).as_posix(): None} if topics else {}
    for topic in topics:
        source = source_of(topic["title"])
        if source in pages:
            other = pages[source]["title"] if pages[source] else "the list of topics"
            raise ValueError("the topics " + other + " and " + topic["title"] + " get the same address. Rename one of them.")
        pages[source] = topic
    return pages


def source_of(title) -> str:
    """Name the source file that the page of a topic would have.

    Spaces, ``%`` and characters that can't be in file names everywhere become ``-``, one for each group of them. Every ``_``
    and ``.`` first is removed, since such a file is not published. If nothing is left, the name is ``-``. A long name is cut,
    because file systems have a limit.

    Args:
        title: The topic, in any spelling.

    Returns:
        The path, counted from the source. Two topics can get the same one.

    Example:
        >>> source_of("The Web"), source_of("A/B testing"), source_of(".NET")
        ('blog/topics/the-web.md', 'blog/topics/a-b-testing.md', 'blog/topics/net.md')
    """
    file = UNSAFE_IN_FILE_NAMES.sub("-", same_topic(title)).lstrip(MARKS_A_FILE_THAT_IS_NOT_BUILT) or "-"
    file = file.encode("utf-8")[:LONGEST_FILE_NAME_IN_BYTES].decode("utf-8", errors="ignore")
    return (DIRECTORY / (file + ".md")).as_posix()
