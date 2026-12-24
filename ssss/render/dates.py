# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import hashlib
import os
from datetime import date, datetime
from pathlib import Path, PurePosixPath

from ssss.common.application.variables import application_default_blog_directory
from ssss.common.md import one_line, parse_date, parse_moment, yes_or_no

KEYS = {"published": "date", "updated": "updated"}


class AutomaticDates:
    def __init__(self, known=None, chosen=None, searchpath="", now=None):
        self.__known = dict(known or {})
        self.__chosen = chosen or {}
        self.__searchpath = Path(searchpath)
        self.__current = {}
        self.__now = (now or datetime.now().astimezone()).isoformat(" ", "minutes")

    def dated(self, name, meta, read_words):
        automatic = [field for field in KEYS if self.__is_automatic(field, name, meta)]
        written = {key: "" if _is_a_choice(key, value) else value for key, value in meta.items()}
        if not automatic:
            return written
        entry = self.__current[name] = self.__entry(name, written, "published" in automatic, _mark(meta, read_words()))
        dates = written | {KEYS[field]: entry[field] for field in automatic if field in entry}
        is_too_early = "updated" in automatic and not _is_on_a_later_day(dates.get("updated"), dates.get("date"))
        return dates | {"updated": ""} if is_too_early else dates

    def kept(self):
        return self.__known | self.__current

    def __is_automatic(self, field, name, meta):
        said = meta.get(KEYS[field])
        return yes_or_no(said) is True or (not said and self.__chosen.get(field, False) and _is_post(name))

    def __entry(self, name, written, is_published_automatically, mark):
        known = self.__known.get(name) or self.__taken_from_moved_page(mark)
        entry = ({"published": self.__now} if is_published_automatically else {}) | known | {"text": mark}
        published = entry["published"] if is_published_automatically else written.get("date")
        is_updated = known and known["text"] != mark and _is_on_a_later_day(self.__now, published)
        return entry | {"updated": self.__now} if is_updated else entry

    def __taken_from_moved_page(self, mark):
        moved = (name for name, entry in self.__known.items() if entry["text"] == mark and not self.__is_there(name))
        return self.__known.pop(next(moved, None), {})

    def __is_there(self, name):
        file = self.__searchpath / name
        return file.exists() and file.name in os.listdir(file.parent)


def _is_a_choice(key, value) -> bool:
    return key in KEYS.values() and yes_or_no(value) is not None


def _is_on_a_later_day(written, published) -> bool:
    moment, first = parse_moment(written), parse_moment(published)
    if moment and first and moment.tzinfo and first.tzinfo:
        return first.astimezone(moment.tzinfo).date() < moment.date()
    return not parse_date(published) or parse_date(published) < (parse_date(written) or date.max)


def _is_post(name) -> bool:
    file = PurePosixPath(name)
    return file.parent.as_posix() == application_default_blog_directory() and file.stem != "index"


def _mark(meta, words) -> str:
    texts = (str(one_line(meta.get("title")) or ""), str(one_line(meta.get("description")) or ""), words.strip())
    return hashlib.sha256("\n".join(texts).encode("utf-8")).hexdigest()[:16]
