# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

from datetime import date, datetime
from pathlib import PurePosixPath
from typing import NamedTuple

from ssss.common.application.variables import application_default_blog_directory
from ssss.common.md import meta_of, parse_date, parse_moment, without_front_matter, yes_or_no


class Change(NamedTuple):
    before: str | None
    after: str


class AutomaticDates:
    def __init__(self, chosen=None, committed_before_change=lambda name: None, now=None, moving=None):
        self.new = {}
        self.__moving = moving or {}
        self.__chosen = chosen or {}
        self.__committed_before_change = committed_before_change
        self.__now = (now or datetime.now().astimezone()).isoformat(" ", "minutes")

    def dated(self, name, meta, read_page):
        meta = meta | {key.lower(): change.after for key, change in self.__moving.get(name, {}).items()}
        dates = {key: "" if yes_or_no(meta[key]) is not None else meta[key] for key in ("date", "updated") if key in meta}
        if self.__fills_in("published", name, meta.get("date")):
            dates["date"] = self.__write(name, "Date", meta.get("date"))
        if self.__is_updated(name, meta.get("updated"), dates.get("date"), read_page):
            dates["updated"] = self.__write(name, "Updated", meta.get("updated"))
        return meta | dates

    def __fills_in(self, field, name, said) -> bool:
        return is_automatic(self.__chosen, field, name, said)

    def __is_updated(self, name, said, published, read_page) -> bool:
        is_a_date = parse_date(said) is not None
        if not self.__fills_in("updated", name, None if is_a_date else said) or not is_on_a_later_day(self.__now, published):
            return False
        before = self.__committed_before_change(name)
        is_new = before is not None and meta_of(before).get("updated") != said
        if before is None or (is_new and is_a_date):
            return False
        return (is_new and yes_or_no(said) is True) or words_of(before) != words_of(read_page())

    def __write(self, name, key, said) -> str:
        self.new.setdefault(name, {})[key] = Change(said, self.__now)
        return self.__now


def is_automatic(chosen, field, name, said) -> bool:
    return yes_or_no(said) is True or (not said and chosen.get(field, False) and _is_post(name))


def is_on_a_later_day(written, published) -> bool:
    moment, first = parse_moment(written), parse_moment(published)
    if moment and moment.tzinfo and first and first.tzinfo:
        return first.astimezone(moment.tzinfo).date() < moment.date()
    return (parse_date(published) or date.min) < parse_date(written)


def _is_post(name) -> bool:
    file = PurePosixPath(name)
    return file.parent.as_posix() == application_default_blog_directory() and file.stem != "index"


def words_of(page) -> tuple:
    meta = meta_of(page)
    return meta.get("title"), meta.get("description"), without_front_matter(page)
