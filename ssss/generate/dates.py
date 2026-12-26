# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Write automatic dates in the front matter of the pages.

These are files that people have written, so everything else in them must stay the same, byte for byte. A page where that can't
be done is left alone.
"""

import codecs
import logging
from pathlib import Path

from ssss.common.fs.file import overwrite_file
from ssss.common.md import read_meta, unreadable_part, with_front_matter

logger = logging.getLogger(__name__)

HOW_TO_WRITE_IT = ": %s. Write it as 2026-12-24 or 2026-12-24 18:00"
UNREADABLE = {"date": "%s: %s can't be read, so it doesn't count",
              "time": "%s: the time in %s can't be read as it is written"}


def write_dates(searchpath, encoding, new):
    """Write the new dates of a build in the pages, and tell which pages got any.

    A page that can't be written doesn't stop the others. It is told as a warning, since the site is already built.

    Args:
        searchpath: The source directory.
        encoding: The encoding of the pages.
        new: The dates for each source file: a ``Change`` by ``Date`` or ``Updated``, as in ``AutomaticDates.new``.
    """
    for name, dates in new.items():
        keys = " and ".join(dates)
        try:
            _write(Path(searchpath, name), encoding, dates)
            logger.info("Wrote %s in %s. Commit it with the page", keys, name)
        except (OSError, ValueError) as e:
            logger.warning("%s is not saved in %s, and becomes new again in the next build: %s", keys, name, e)


def warn_about_unsaved_dates(new):
    """Warn about posts that got the date of today in a build that may not write it.

    Such a post would be new again in every build. ``Updated`` isn't mentioned, because only a page that differs from its last
    commit gets it.

    Args:
        new: The dates for each source file, as in ``AutomaticDates.new``.
    """
    for name in (name for name, dates in new.items() if "Date" in dates):
        logger.warning("%s has no Date of its own, and is new in every build. "
                       "Run a plain ssss where you write, and commit the page", name)


def warn_about_what_is_not_committed(new, moving, older_file):
    """Warn about dates that are shown but that no commit has, for a build that shall be the same every time.

    Args:
        new: The dates for each source file, as in ``AutomaticDates.new``.
        moving: The dates that a version before 3.8.0 kept in a file of its own, if they aren't in the pages.
        older_file: The path of that file.
    """
    if moving:
        logger.warning("%s has dates that aren't in the pages. Run a plain ssss where you write, and commit what it changes",
                       older_file.name)
    for name in (name for name, dates in new.items() if "Updated" in dates):
        logger.warning("%s was changed after the last commit, so its Updated is new in every build. "
                       "Run a plain ssss where you write, and commit the page", name)


def warn_about_unreadable_dates(site):
    """Warn about each date of a page that isn't a date, or that has a time that isn't read as it is written.

    The site is already built. Readers see the date as it is written, but lists, the feed and the sitemap don't understand it.

    Args:
        site: The rendered ``Site``. Only the pages that it publishes are looked at.
    """
    for name in site.built.values():
        meta = site.meta(name) if site.is_page(name) and name not in site.generated else {}
        for key in ("Date", "Updated"):
            unreadable = unreadable_part(meta.get(key.lower()))
            if unreadable:
                logger.warning(UNREADABLE[unreadable] + HOW_TO_WRITE_IT, name, key, meta[key.lower()])


def change_dates(searchpath, encoding, changes) -> dict:
    """Write dates in pages, and tell which pages couldn't be written.

    Two names can lead to the same file, for example with a symbolic link. Then the file is written once, with the dates of the
    first name.

    Args:
        searchpath: The source directory.
        encoding: The encoding of the pages.
        changes: The dates for each source file: a ``Change`` by ``Date`` or ``Updated``.

    Returns:
        The error for each source file that wasn't written. Empty if all went well.
    """
    reasons = {}
    page_called = {name: _page_at(Path(searchpath, name)) for name in changes}
    for name, page in page_called.items():
        if page not in reasons:
            reasons[page] = _reason_not_to_write(Path(searchpath, name), encoding, changes[name])
    return {name: reasons[page] for name, page in page_called.items() if reasons[page]}


def _page_at(path) -> object:
    """Find something that is the same for all names of a file.

    Args:
        path: The path of the file, as a ``Path``.

    Returns:
        The disk and the number of the file on it. The path itself if there is no such file.
    """
    try:
        page = path.stat()
        return page.st_dev, page.st_ino
    except OSError:
        return path


def _reason_not_to_write(path, encoding, dates) -> Exception | None:
    """Write dates in a page, and give the error instead of raising it.

    Args:
        path: The page, as a ``Path``.
        encoding: Its encoding.
        dates: A ``Change`` by ``Date`` or ``Updated``.

    Returns:
        The error, or ``None`` if the dates are in the page now.
    """
    try:
        return _write(path, encoding, dates)
    except (OSError, ValueError) as e:
        return e


def _write(path, encoding, dates):
    """Write dates in a page, unless someone has written others there during the build.

    Args:
        path: The page, as a ``Path``.
        encoding: Its encoding.
        dates: A ``Change`` by ``Date`` or ``Updated``. Those that the page already has are skipped.

    Raises:
        ValueError: If the page says something else than before the build, or can't be changed safely.
        OSError: If the page can't be read or written.
    """
    meta = read_meta(path, encoding)
    unsaved = {key: change for key, change in dates.items() if meta.get(key.lower()) != change.after}
    if any(meta.get(key.lower()) != change.before for key, change in unsaved.items()):
        raise ValueError("someone wrote another date during the build")
    if unsaved:
        _write_lines(path, encoding, unsaved)


def _write_lines(path, encoding, dates):
    """Write a line for each date in the front matter of a page.

    The page is only written if it can be read and written back without any other change.

    Args:
        path: The page, as a ``Path``.
        encoding: Its encoding.
        dates: A ``Change`` by ``Date`` or ``Updated``.

    Raises:
        UnicodeError: If the page has another encoding, or if its bytes would become others.
        ValueError: If its front matter comes after a Jinja tag, see ``with_front_matter``.
        OSError: If the page can't be read or written.
    """
    before = path.read_bytes()
    encoding = _without_a_mark_of_its_own(encoding) if not before.startswith(codecs.BOM_UTF8) else encoding
    text = before.decode(encoding)
    if text.encode(encoding) != before:
        raise UnicodeError("the page would not stay the same in " + encoding)
    for key, change in dates.items():
        text = with_front_matter(text, key, change.after)
    overwrite_file(path, text.encode(encoding))


def _without_a_mark_of_its_own(encoding) -> str:
    """Find the encoding for a page that has no byte order mark, so that it doesn't get one.

    Args:
        encoding: The name of the encoding of the site.

    Returns:
        ``utf-8`` for UTF-8 with a mark. Any other name is given back as it is.

    Raises:
        LookupError: If Python doesn't know the encoding.

    Example:
        >>> _without_a_mark_of_its_own("utf-8-sig"), _without_a_mark_of_its_own("latin-1")
        ('utf-8', 'latin-1')
    """
    return "utf-8" if codecs.lookup(encoding).name == "utf-8-sig" else encoding
