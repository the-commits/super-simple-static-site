# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import re
from html import escape, unescape

COMMENT = r"<!--(?:(?!-->).)*-->"
FIRST_HEADING = re.compile(r"((?:\s|" + COMMENT + r")*)<h1>(.*?)</h1>\s*", re.DOTALL | re.IGNORECASE)
HEADING_FROM_MARKDOWN = re.compile(r"<h1>(.*?)</h1>", re.DOTALL)
ANY_OTHER_HEADING = re.compile(r"<h1(?:\s[^>]*)?>(.*?)</h1>", re.DOTALL | re.IGNORECASE)
TAG = re.compile(r"<[^>]+>")
LINE_BREAK = re.compile(r"\s*\n\s*")
WRITTEN_LINE_BREAK = re.compile(r"<br(?:[\s/][^>]*)?>", re.IGNORECASE)
ANY_HEADING = re.compile(r"<h1[\s>]", re.IGNORECASE)


def heading_text(content) -> str:
    shown = re.sub(COMMENT, "", content, flags=re.DOTALL)
    found = HEADING_FROM_MARKDOWN.search(shown) or ANY_OTHER_HEADING.search(shown)
    return _without_markup(found.group(1)) if found else ""


def _without_markup(heading) -> str:
    text = TAG.sub("", WRITTEN_LINE_BREAK.sub("\n", heading))
    return unescape(LINE_BREAK.sub(" ", text)).strip()


def heading_apart(page) -> dict:
    content = page["content"]
    first = FIRST_HEADING.match(content)
    if first:
        comments, heading = first.groups()
        return {"page_heading": heading, "content_without_heading": comments.lstrip() + content[first.end():]}
    has_heading = ANY_HEADING.search(re.sub(COMMENT, "", content, flags=re.DOTALL))
    return {"page_heading": "" if has_heading else escape(page.get("title") or ""), "content_without_heading": content}
