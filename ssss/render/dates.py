# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Automatic dates: when a post was published, and when it was last updated.

A page is new when it has no date, and changed when its words aren't those of the last commit. The dates are only decided
here. They are written in the pages when the whole site is built, so that a build that fails changes no page.
"""

from datetime import date, datetime
from pathlib import PurePosixPath
from typing import NamedTuple

from ssss.common.application.variables import application_default_blog_directory
from ssss.common.md import meta_of, parse_date, parse_moment, without_front_matter, yes_or_no

DATES = ("date", "updated")


class Change(NamedTuple):
    """A date that is to be written in the front matter of a page.

    Attributes:
        before: What the page said, or ``None`` if it said nothing. If the page says something else when the date is written,
            someone has changed it during the build, and it is left alone.
        after: The date to write. One that ssss makes in this build has a time and a time zone.
    """

    before: str | None
    after: str


class AutomaticDates:
    """Fills in the dates that a page lacks, or that it asks for with ``yes``.

    Attributes:
        new: The dates that were filled in, as a ``Change`` by ``Date`` or ``Updated``, for each source file that got any.
        followed: The source files that shall get an ``Updated`` when they change.
    """

    def __init__(self, chosen=None, committed_before_change=lambda name: None, now=None, moving=None):
        """Decide what "now" is, and which dates to fill in.

        Args:
            chosen: The setting ``dates``: True or False for ``published`` and ``updated``. Without it, only a page that says
                ``yes`` gets dates.
            committed_before_change: A function that takes a source file and gives its text in the last commit, or ``None`` if
                the file hasn't changed since then, or if git doesn't know it. Without it, no page counts as changed.
            now: The moment to write, with a time zone. The current one if it is left out.
            moving: Dates that an older version kept in another file, in the same form as ``new``. They are used as if they
                were already written in the pages.
        """
        self.new = {}
        self.followed = set()
        self.__moving = moving or {}
        self.__chosen = chosen or {}
        self.__committed_before_change = committed_before_change
        self.__now = (now or datetime.now().astimezone()).isoformat(" ", "minutes")

    def dated(self, name, said, read_page, shown=None):
        """Give a page its dates, and remember the new ones in ``new``.

        What is written in the page is decided by what the page itself says. A date that a hook has changed is only shown, and
        no new one is written in its place.

        Args:
            name: The source file.
            said: Its front matter. It isn't changed.
            read_page: A function without arguments that gives the whole text of the file. It is only called if the answer is
                needed.
            shown: The front matter as the hooks want it. ``None`` if there are no hooks.

        Returns:
            The front matter with ``date`` and ``updated`` filled in. A page that says ``no``, or that says ``yes`` and has
            nothing to show yet, gets an empty text, which also hides a date in the settings of the site.
        """
        shown = said if shown is None else shown
        from_hooks = {key: _shown(shown.get(key)) for key in DATES if shown.get(key) != said.get(key)}
        said = said | {key.lower(): change.after for key, change in self.__moving.get(name, {}).items()}
        dates = {key: _shown(said[key]) for key in DATES if key in said}
        if "date" not in from_hooks and self.__fills_in("published", name, said.get("date")):
            dates["date"] = self.__write(name, "Date", said.get("date"))
        published = dates.get("date") or from_hooks.get("date")
        if "updated" not in from_hooks and self.__is_updated(name, said.get("updated"), published, read_page):
            dates["updated"] = self.__write(name, "Updated", said.get("updated"))
        return shown | dates | from_hooks

    def __fills_in(self, field, name, said) -> bool:
        """Tell if ssss takes care of a date.

        Args:
            field: ``published`` or ``updated``.
            name: The source file.
            said: What the page says about the date, or ``None``.

        Returns:
            What ``is_automatic`` says, with the choices of this site.
        """
        return is_automatic(self.__chosen, field, name, said)

    def __is_updated(self, name, said, published, read_page) -> bool:
        """Tell if a page shall get a new ``Updated``.

        A change on the day of publishing is no update. Neither is one where someone has written a new date by hand.

        Args:
            name: The source file.
            said: What the page says about ``Updated``, or ``None``. An older date there may be replaced.
            published: When the page was published. ``None`` or an empty text if nobody knows.
            read_page: A function that gives the text of the file.

        Returns:
            True if the title, the description or the text has changed since the last commit, or if ``Updated: yes`` is new.
        """
        is_a_date = parse_date(said) is not None
        if not self.__fills_in("updated", name, None if is_a_date else said):
            return False
        self.followed.add(name)
        if not is_on_a_later_day(self.__now, published):
            return False
        before = self.__committed_before_change(name)
        is_new = before is not None and meta_of(before).get("updated") != said
        if before is None or (is_new and is_a_date):
            return False
        return (is_new and yes_or_no(said) is True) or words_of(before) != words_of(read_page())

    def __write(self, name, key, said) -> str:
        """Remember that a page gets the date of now.

        Args:
            name: The source file.
            key: ``Date`` or ``Updated``.
            said: What the page says now, or ``None``.

        Returns:
            The new date.
        """
        self.new.setdefault(name, {})[key] = Change(said, self.__now)
        return self.__now


def _shown(said) -> str:
    """Tell what to show for a date.

    Args:
        said: What is said about it, or ``None``.

    Returns:
        The same text. Empty for ``yes`` and ``no``, and if nothing is said.

    Example:
        >>> _shown("2026-01-02"), _shown("yes"), _shown(None)
        ('2026-01-02', '', '')
    """
    return "" if said is None or yes_or_no(said) is not None else said


def is_automatic(chosen, field, name, said) -> bool:
    """Tell if ssss shall fill in a date of a page.

    Args:
        chosen: The setting ``dates``: True or False for ``published`` and ``updated``. A missing one counts as False.
        field: ``published`` or ``updated``.
        name: The source file.
        said: What the page says about the date. ``None`` or an empty text if it says nothing.

    Returns:
        True if the page says yes, or if it says nothing, is a post in the blog, and the site has chosen it.

    Example:
        >>> is_automatic({"published": True}, "published", "blog/a.md", None)
        True
        >>> is_automatic({"published": True}, "published", "about.md", None), is_automatic({}, "published", "about.md", "yes")
        (False, True)
        >>> is_automatic({"published": True}, "published", "blog/a.md", "2026-01-02")
        False
    """
    return yes_or_no(said) is True or (not said and chosen.get(field, False) and _is_post(name))


def is_on_a_later_day(written, published) -> bool:
    """Tell if something happened on a later day than the publishing.

    If both have a time zone, both days are counted in the time zone of ``written``. Otherwise the days are compared as they
    are written.

    Args:
        written: When it happened. It must be a date that can be read.
        published: When the page was published. If there is no date, or none that can be read, every day is later.

    Returns:
        True if the day is later. A later time on the same day isn't enough.

    Raises:
        TypeError: If ``written`` can't be read as a date.

    Example:
        >>> is_on_a_later_day("2026-01-02 23:00", "2026-01-02 08:00"), is_on_a_later_day("2026-01-03", "2026-01-02 08:00")
        (False, True)
        >>> is_on_a_later_day("2026-01-02 00:30+01:00", "2026-01-01 23:45+00:00")
        False
        >>> is_on_a_later_day("2026-01-02", None)
        True
    """
    moment, first = parse_moment(written), parse_moment(published)
    if moment and moment.tzinfo and first and first.tzinfo:
        return first.astimezone(moment.tzinfo).date() < moment.date()
    return (parse_date(published) or date.min) < parse_date(written)


def _is_post(name) -> bool:
    """Tell if a file is a post, which can get dates without asking for them.

    Args:
        name: The source file.

    Returns:
        True if it is directly in the directory of the blog, and isn't its index.

    Example:
        >>> _is_post("blog/a.md"), _is_post("blog/index.md"), _is_post("blog/drafts/a.md")
        (True, False, False)
    """
    file = PurePosixPath(name)
    return file.parent.as_posix() == application_default_blog_directory() and file.stem != "index"


def words_of(page) -> tuple:
    r"""Pick out what must change for a page to count as updated.

    Topics, dates and other lines in the front matter aren't part of it.

    Args:
        page: The whole text of a source file.

    Returns:
        The title, the description and the text. The first two are ``None`` if the front matter lacks them.

    Example:
        >>> words_of("Title: Cats\nTopics: Pets\n\nThey purr.\n")
        ('Cats', None, 'They purr.\n')
    """
    meta = meta_of(page)
    return meta.get("title"), meta.get("description"), without_front_matter(page)
