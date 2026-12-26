# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import io
import re
from itertools import takewhile
from pathlib import Path

import markdown

from ssss.common.application.variables import application_default_encoding


BYTE_ORDER_MARK = "\ufeff"


def read_text(path, encoding=application_default_encoding()) -> str:
    try:
        return without_byte_order_mark(Path(path).read_text(encoding=encoding))
    except UnicodeError as e:
        raise _unable_to_decode(path, e) from e


def _unable_to_decode(path, reason) -> UnicodeError:
    return UnicodeError("Unable to decode " + str(path) + ": " + str(reason))


def without_byte_order_mark(text) -> str:
    return text.removeprefix(BYTE_ORDER_MARK)


def one_line(value) -> str | None:
    return " ".join(value) if isinstance(value, list) else value


def read_meta(path, encoding=application_default_encoding()) -> dict:
    try:
        return meta_of(_read_header(path, encoding))
    except UnicodeError as e:
        raise _unable_to_decode(path, e) from e


def meta_of(text) -> dict:
    header = "".join(takewhile(str.strip, io.StringIO(text, newline=None)))
    meta_md = markdown.Markdown(extensions=["meta"])
    meta_md.convert(header)

    meta = dict(meta_md.Meta)
    for key, value in meta.items():
        if isinstance(value, list) and len(value) == 1:
            meta[key] = value[0]
    for text in ("title", "description", "image_alt"):
        if text in meta:
            meta[text] = one_line(meta[text])
    for moment in ("date", "updated"):
        if isinstance(meta.get(moment), list):
            meta[moment] = next(filter(str.strip, meta[moment]), "")
    return meta


def _read_header(path, encoding) -> str:
    lines = []
    with open(path, "r", encoding=encoding) as file:
        for line in file:
            if not line.strip():
                break
            lines.append(without_byte_order_mark(line))
    return "".join(lines)


def title_from_name(name) -> str:
    return name.replace("-", " ").title()


def markdown_escape(value) -> str:
    text = str(value).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return re.sub(r"([\\`*_{}\[\]()#+\-.!])", r"\\\1", text)
