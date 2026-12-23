# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import html
import re
import subprocess


def read_text(binary, url) -> str:
    """A page the way a text browser shows it."""
    command = [binary, "-dump", "-nolist", "-display_charset=UTF-8", url]
    return subprocess.run(command, capture_output=True, encoding="utf-8", check=True).stdout


def heading(page) -> str:
    """The text of the first heading of an HTML page."""
    found = re.search(r"<h1\b[^>]*>(.*?)</h1>", page, re.DOTALL)
    return html.unescape(re.sub(r"<[^>]*>", "", found.group(1))) if found else ""


def shows(text, words) -> bool:
    """Whether the words are in the text, however its lines are broken."""
    return bool(words.split()) and " ".join(words.split()) in " ".join(text.split())
