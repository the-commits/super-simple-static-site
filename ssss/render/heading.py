# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import re
from html import escape

COMMENT = r"<!--(?:(?!-->).)*-->"
FIRST_HEADING = re.compile(r"((?:\s|" + COMMENT + r")*)<h1>(.*?)</h1>\s*", re.DOTALL | re.IGNORECASE)
ANY_HEADING = re.compile(r"<h1[\s>]", re.IGNORECASE)


def heading_apart(page) -> dict:
    content = page["content"]
    first = FIRST_HEADING.match(content)
    if first:
        comments, heading = first.groups()
        return {"page_heading": heading, "content_without_heading": comments.lstrip() + content[first.end():]}
    has_heading = ANY_HEADING.search(re.sub(COMMENT, "", content, flags=re.DOTALL))
    return {"page_heading": "" if has_heading else escape(page.get("title") or ""), "content_without_heading": content}
