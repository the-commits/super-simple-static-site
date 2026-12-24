# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import re
from html import escape, unescape

COMMENT = r"<!--(?:(?!-->).)*-->"
FIRST_HEADING = re.compile(r"((?:\s|" + COMMENT + r")*)<h1>(.*?)</h1>\s*", re.DOTALL | re.IGNORECASE)
HEADING_FROM_MARKDOWN = re.compile(r"<h1>(.*?)</h1>", re.DOTALL)
HEADING_WITH_ATTRIBUTES = re.compile(r"<h1\s[^>]*>(.*?)</h1>", re.DOTALL)
TAG = re.compile(r"<[^>]+>")
LINE_BREAK = re.compile(r"\s*\n\s*")
ANY_HEADING = re.compile(r"<h1[\s>]", re.IGNORECASE)


def heading_text(content) -> str:
    found = HEADING_FROM_MARKDOWN.search(content) or HEADING_WITH_ATTRIBUTES.search(content)
    return unescape(LINE_BREAK.sub(" ", TAG.sub("", found.group(1))).strip()) if found else ""


def heading_apart(page) -> dict:
    content = page["content"]
    first = FIRST_HEADING.match(content)
    if first:
        comments, heading = first.groups()
        return {"page_heading": heading, "content_without_heading": comments.lstrip() + content[first.end():]}
    has_heading = ANY_HEADING.search(re.sub(COMMENT, "", content, flags=re.DOTALL))
    return {"page_heading": "" if has_heading else escape(page.get("title") or ""), "content_without_heading": content}
