# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""What the browser gets for an address: a page, a file, or an explanation."""

import re
from html import escape
from mimetypes import MimeTypes
from pathlib import PurePosixPath
from typing import NamedTuple
from urllib.parse import quote
from zlib import crc32

from ssss.common.io import html_charset
from ssss.generate.special_files import is_special

SCRIPT_ADDRESS = "/.ssss/reload.js"
PAGE = "text/html"
NEWER_TYPES = {
    ".avif": "image/avif", ".js": "text/javascript", ".md": "text/markdown", ".mjs": "text/javascript", ".webp": "image/webp",
    ".webmanifest": "application/manifest+json", ".woff": "font/woff", ".woff2": "font/woff2",
}
DOCTYPE = re.compile(r"(?is)(\ufeff|\u00ef\u00bb\u00bf)?((\s*(<!--((?!-->).)*-->|<\?[^>]*>))*\s*<!doctype[^>]*>)?")
PART = re.compile(r"bytes=(\d{0,18})-(\d{0,18})")
EXPLANATION = """<!DOCTYPE html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width">
<title>{title}</title>
<style>
:root {{ color-scheme: light dark; font: 1.1rem/1.5 system-ui, sans-serif }}
body {{ margin: 10vh auto; max-width: 45rem; padding: 0 1rem }}
pre {{ white-space: pre-wrap; overflow-wrap: anywhere }}
</style>
<h1>{title}</h1>
<pre>{text}</pre>
<p>{next}</p>
</html>
"""


class Answer(NamedTuple):
    """What to send to the browser.

    Attributes:
        status: The code, such as 200.
        headers: The headers that are special for this answer, by name.
        body: The content.
    """

    status: int
    headers: dict[str, str]
    body: bytes


def answer(preview, address, version) -> Answer:
    """Find what an address leads to, as a web server would that has the built site.

    Args:
        preview: The ``Preview``.
        address: The address from the root of the site, decoded, and without what comes after ``?``.
        version: The version of the site, which the page tells when it asks for changes.

    Returns:
        The file. Pages have the script that reloads them. If the file is missing, or can't be made because of a mistake in the
        site, it is a page that says so, and that is replaced when the file can be shown.
    """
    name = address.removeprefix("/")
    try:
        found = _file_at(preview, name)
        if found:
            return _with_script(200, *found, version)
        if name and not name.endswith("/") and preview.show(name + "/index.html") is not None:
            return Answer(302, {"Location": "/" + _quoted(name) + "/"}, b"")
        own = preview.show("404.html")
        if own is not None:
            return _with_script(404, own, *_kind("404.html", preview.config), version)
        return _explained(404, "No page here", address, "It will be shown when it is written.", version)
    except (OSError, ValueError) as e:
        return _explained(500, "This can't be shown", str(e), "The page will be back when it is corrected.", version)


def _file_at(preview, name) -> tuple | None:
    """Find a file, also by an address without its extension or without ``index.html``, if the site has such addresses.

    Args:
        preview: The ``Preview``.
        name: The address without the first slash.

    Returns:
        What the file holds, its type and its encoding. ``None`` if there is no such file.
    """
    for file in (name, name + "index.html", name + ".html"):
        content = preview.show(file)
        if content is not None and (file == name or preview.config["route"].page_url(file) == "/" + _quoted(name)):
            return content, *_kind(file, preview.config)
    return None


def _quoted(name) -> str:
    """Encode a path for an address.

    Args:
        name: The path. It can have bytes that aren't text.

    Returns:
        The path as it is in an address.
    """
    return quote(name, errors="surrogateescape")


def _kind(name, config) -> tuple[str, str]:
    """Tell what kind of file it is.

    Args:
        name: Its path in the built site.
        config: The settings, with ``encoding``.

    Returns:
        Its type, and its encoding for Python. Special files are always in UTF-8.
    """
    extension = PurePosixPath(name).suffix.lower()
    kind = NEWER_TYPES.get(extension) or MimeTypes().types_map[True].get(extension, "application/octet-stream")
    return kind, "utf-8" if is_special(name) else config["encoding"]


def _with_script(status, content, kind, encoding, version) -> Answer:
    """Make the answer for a file, and add the script that reloads it if it is a page.

    It tells which page this is, so that the browser can see whether a change concerns it.

    Args:
        status: The code.
        content: What the file holds.
        kind: Its type.
        encoding: Its encoding.
        version: The version of the site.

    Returns:
        The answer.
    """
    if kind.startswith("text/") and kind != "text/xml":
        headers = {"Content-Type": kind + "; charset=" + html_charset(encoding)}
    else:
        headers = {"Content-Type": kind}
    if kind == PAGE:
        script = ('<script src="' + SCRIPT_ADDRESS + '" data-page="' + format(crc32(content), "x") + '" data-version="'
                  + version + '"></script>')
        content = with_script_first(content, script, encoding)
    return Answer(status, headers, content)


def with_script_first(page, script, encoding) -> bytes:
    """Put a script before everything that can hide it, such as a tag without an end.

    It comes after the doctype, since the browser would lay out the page in another way without one.

    Args:
        page: The page.
        script: The tag of the script, in ASCII.
        encoding: The encoding of the page.

    Returns:
        The page with the script. Everything else in it is as it was.

    Example:
        >>> with_script_first(b"<!DOCTYPE html><textarea>", "<script></script>", "utf-8")
        b'<!DOCTYPE html><script></script><textarea>'
    """
    has_a_byte_for_each_letter = "a".encode(encoding) == b"a"
    readable_as = "latin-1" if has_a_byte_for_each_letter else encoding
    text = page.decode(readable_as)
    start = DOCTYPE.match(text).end()
    return (text[:start] + script + text[start:]).encode(readable_as)


def _explained(status, title, text, next_step, version) -> Answer:
    """Make a page that explains why there is nothing else to show.

    Args:
        status: The code.
        title: What has happened.
        text: The details. They are shown as they are written.
        next_step: What will happen next.
        version: The version of the site.

    Returns:
        The answer.
    """
    page = EXPLANATION.format(title=escape(title), text=escape(text), next=escape(next_step))
    return _with_script(status, page.encode("utf-8", "backslashreplace"), PAGE, "utf-8", version)


def part_of(whole, asked) -> Answer:
    """Give only a part of a file, which browsers ask for when they play sound and video.

    Args:
        whole: The answer with the whole file.
        asked: The header ``Range``, such as ``bytes=0-1``, or ``None``.

    Returns:
        The part, or the whole answer if no part is asked for in a way that ssss understands.

    Example:
        >>> part_of(Answer(200, {}, b"abcdef"), "bytes=1-3")
        Answer(status=206, headers={'Content-Range': 'bytes 1-3/6'}, body=b'bcd')
    """
    found = PART.fullmatch(asked or "")
    if not found or found.group() == "bytes=-" or whole.status != 200:
        return whole
    size = len(whole.body)
    first, last = found.groups()
    start = int(first) if first else max(size - int(last), 0)
    end = min(int(last), size - 1) if first and last else size - 1
    if start > end:
        return Answer(416, {"Content-Range": "bytes */" + str(size)}, b"")
    said = {"Content-Range": "bytes " + str(start) + "-" + str(end) + "/" + str(size)}
    return Answer(206, whole.headers | said, whole.body[start:end + 1])
