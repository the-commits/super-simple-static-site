# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""The sites that versions are compared with. Each is a new site with the same pages, but with settings of its own.

``SITES`` has what is special about each: ``settings`` for ``ssss.yml``, ``site`` for the part with that name, ``templates`` to
copy to the site, and ``flags`` for every build. All of them can be missing. The pages are written in the ways that people do
it, with dates in several forms.
"""

import re

import yaml

ALL_TEMPLATES = ("back.html", "base.html", "blog.j2", "blog/topics.j2", "breadcrumbs.html", "default.j2", "footer.html",
                 "head.html", "llms.txt.j2", "post-meta.html", "rss.xml.j2", "sitemap.xml.j2", "title.html", "topic.md",
                 "topics.md")
SITES = {
    "plain": {},
    "templates": {"templates": ALL_TEMPLATES},
    "addresses": {"settings": {"clean_urls": True, "output": "public"},
                  "site": {"blog_url": "/articles", "breadcrumbs": True}},
    "latin": {"settings": {"encoding": "latin-1", "output": "docs"}},
    "agents": {"flags": ("--agent-ready",), "templates": ("rss.xml.j2",)},
    "markdown": {"settings": {"data": r".*\.(md|markdown)$"}},
    "without-dates": {"settings": {"dates": {}}, "flags": ("--no-feed", "--no-seo")},
}
CHANGED_AFTER_THE_FIRST_BUILD = "blog/changed.md"
PAGES = {
    "about.md": "Title: About\nBreadcrumbs: yes\n\n# About us\n\nÅ, Ä and Ö.\n",
    "docs/index.md": "# Documents\n\n[First](first-steps.md)\n",
    "docs/first-steps.md": "Title: First steps\nDate: 2024-02-03\n\nWalk.\n",
    "docs/list.md": "Title: List\n\n{% for post in posts('blog') %}\n- {{ post.title | markdown_escape }} {{ post.date }} "
                    "{{ post.page_url }} {{ post.url }}\n{% endfor %}\n\n{% for topic in all_topics() %}\n"
                    "- {{ topic.title }} {{ topic.count }} {{ topic.url }}\n{% endfor %}\n",
    "blog/day.md": "Title: Day\nDate: 2025-05-05\nTopics: Rust, Static sites\n\nText with `code` & more.\n",
    "blog/morning.md": "Title: Morning\nDate: 2025-05-05 08:05\nTopics: rust\n\nText\n",
    "blog/zone.md": "Title: Zone\nDate: 2025-05-05 09:30+02:00\nUpdated: 2025-06-01 10:00Z\nTopics: STATIC  SITES\n\nText\n",
    "blog/words.md": "Title: Words\nDate: July 9, 2025\nDescription: Several\n    lines\n\nText\n",
    "blog/mail.md": "Title: Mail\nDate: Wed, 02 Jul 2025 10:00:00 +0200\n\nText\n",
    "blog/undated.md": "Title: Undated\nTopics: Rust\n\n# Undated\n\nText\n",
    "blog/heading.md": "Topics: Rust\n\n# Only a *heading*\n\nText\n",
    "blog/nothing.md": "Text without anything else.\n",
    "blog/fenced.md": "---\ntitle: Fenced\ndate: 2025-01-02\n---\n\n# Fenced\n\nText\n",
    "blog/jinja.md": "Title: Jinja\nDate: 2025-01-03\n\n{%- set who = 'Ann' %}\n\nHello {{ who }}.\n\n{# hidden #}\nMore.\n",
    "blog/windows.md": "Title: Windows\r\nDate: 2025-01-04\r\n\r\nText\r\n\r\n- one\r\n- two\r\n",
    "blog/with space å.md": "Title: Å name with a space\nDate: 2025-01-05\n\nText\n",
    "blog/other.markdown": "Title: Other\nDate: 2025-01-06\nTopics: Other\n\nText\n",
    "blog/_draft.md": "Title: Draft\n\nText\n",
    CHANGED_AFTER_THE_FIRST_BUILD: "Title: Changed\n\nFirst words.\n",
}
WRITTEN_BY_SSSS = re.compile(rb"20(?:2[6-9]|[3-9]\d)-\d\d-\d\d \d\d:\d\d")
AN_EARLIER_DAY = b"2025-03-04 05:06"


def write_settings(site, kind):
    """Put the settings of a site in its ``ssss.yml``, which must exist.

    Args:
        site: The directory of the site, as a ``Path``.
        kind: What is special about it, from ``SITES``.
    """
    file = site / "ssss.yml"
    settings = yaml.safe_load(file.read_text(encoding="utf-8")) | kind.get("settings", {})
    settings["site"] |= {"url": "https://example.com", "title": "Tea & more"} | kind.get("site", {})
    file.write_text(yaml.safe_dump(settings), encoding="utf-8")


def write_pages(site, kind):
    """Write the pages, in the encoding of the site.

    Args:
        site: The directory of the site, as a ``Path``.
        kind: What is special about it, from ``SITES``.
    """
    for name, text in PAGES.items():
        file = site / "site/source" / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(text.encode(_encoding(kind)))


def change_a_page(site, kind):
    """Add some words to one of the pages, to see what the next build says about when it was updated.

    Args:
        site: The directory of the site, as a ``Path``. Its pages must be written.
        kind: What is special about it, from ``SITES``.
    """
    with open(site / "site/source" / CHANGED_AFTER_THE_FIRST_BUILD, "ab") as file:
        file.write("\nLater words.\n".encode(_encoding(kind)))


def move_to_an_earlier_day(site):
    """Change the dates that ssss has written, so that the site seems to be built on an earlier day.

    Otherwise the next build would be on the day of publishing, when a change is no update. Dates with a time from 2026 on are
    changed. The pages have older ones, so theirs stay.

    Args:
        site: The directory of the site, as a ``Path``.
    """
    for file in [*site.glob("*.dates.yml"), *site.glob("site/source/**/*.md")]:
        file.write_bytes(WRITTEN_BY_SSSS.sub(AN_EARLIER_DAY, file.read_bytes()))


def output(site, kind):
    """Find where a site is built.

    Args:
        site: The directory of the site, as a ``Path``.
        kind: What is special about it, from ``SITES``.

    Returns:
        The path of the built site.
    """
    return site / kind.get("settings", {}).get("output", "site/build")


def _encoding(kind) -> str:
    """Find the encoding of a site.

    Args:
        kind: What is special about it, from ``SITES``.

    Returns:
        The name of the encoding.

    Example:
        >>> _encoding(SITES["latin"]), _encoding(SITES["plain"])
        ('latin-1', 'utf-8')
    """
    return kind.get("settings", {}).get("encoding", "utf-8")
