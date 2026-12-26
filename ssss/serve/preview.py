# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Make the files of a site one at a time, when they are asked for, exactly as a build would."""

import shutil
from datetime import datetime
from pathlib import Path
from threading import Lock

from ssss.common.io import warnings_told_in
from ssss.common.steps import Steps
from ssss.generate.committed import Committed
from ssss.generate.older_dates import moving_dates
from ssss.generate.site import bake, open_site
from ssss.generate.special_files import is_special
from ssss.render import OutputName
from ssss.render.cache import FileCache
from ssss.render.images import DIRECTORY as RESIZED


class Preview:
    """Gives the files of the built site, without writing anything in the site itself.

    A page is made alone. The feed and the other special files need every page, so the first of them that is asked for makes a
    whole build, which is used until something changes. Only one file is made at a time.

    Attributes:
        config: The settings as they were when they last could be read.
    """

    def __init__(self, read_config, directory, clock=lambda: datetime.now().astimezone()):
        """Prepare the preview, and read the settings. No page is read yet.

        Args:
            read_config: A function without arguments that reads the settings of the build, see ``build_config``. It is called
                again after each change.
            directory: An empty directory outside the site, where the preview may write and remove files.
            clock: A function without arguments that tells the time, with a time zone.

        Raises:
            ValueError: If a setting can't be used.
            OSError: If the settings can't be read.
        """
        self.config = read_config()
        self.__read_config = read_config
        self.__clock = clock
        self.__now = None
        self.__pages = Path(directory, "pages")
        self.__whole = Path(directory, "whole")
        self.__lock = Lock()
        self.__cache = FileCache()
        self.__read_as = None
        self.__site = None
        self.__untold = []

    def forget(self, changed=(), browsers_do=""):
        """Look at the source and the settings again before the next file is made. Call it when something has changed.

        Those who listen to the steps are told when the next file is made, since the settings can choose others to listen.

        Args:
            changed: The names of the files that have changed.
            browsers_do: What the browsers are told to do, ``styles`` or ``reload``. Empty if they aren't told anything.
        """
        with self.__lock:
            self.__site = None
            (self.config.get("steps") or Steps()).forget_warnings()
            self.__untold += [("change", name, "") for name in changed]
            self.__untold += [("reload", "", browsers_do)] * bool(browsers_do)

    def show(self, name) -> bytes | None:
        """Make one file.

        Args:
            name: Its path in the built site, such as ``blog/first.html``.

        Returns:
            What the file holds. ``None`` if a build wouldn't write it.

        Raises:
            ValueError: If the settings, a page or a template has an error. The message says where.
            OSError: If a file can't be read or written, or a template is missing.
        """
        with self.__lock:
            now = self.__clock()
            if self.__site is None or now.date() != self.__now.date():
                self.__now, self.__site = now, None
                self.__site = self.__open()
            steps = self.config.get("steps") or Steps()
            while self.__untold:
                steps.tell(*self.__untold.pop(0))
            with warnings_told_in(steps):
                return steps.run("show", name, lambda: self.__make(name))

    def __make(self, name):
        """Make one file, in the way that is quickest for it.

        Args:
            name: Its path in the built site.

        Returns:
            The same as ``show``, and it raises the same errors.
        """
        if self.__site.render_one(name):
            return (self.__pages / name).read_bytes()
        is_resized = name.startswith(RESIZED + "/")
        if is_resized and (copy := _file_in(self.__pages / RESIZED, name.removeprefix(RESIZED + "/"))):
            return copy
        if is_resized or is_special(name) or self.config.get("more_files"):
            return self.__from_whole_build(name)
        return self.__copy_of_page(name)

    def __open(self):
        """Read the settings, and find the files of the site. What was made before is removed.

        Returns:
            The ``Site``, which writes in the directory of the preview.
        """
        for made_before in (self.__pages, self.__whole):
            shutil.rmtree(made_before, ignore_errors=True)
        self.config = self.__read_config()
        read_as = self.config["encoding"], self.config.get("markdown")
        if read_as != self.__read_as:
            self.__cache, self.__read_as = FileCache(), read_as
        with warnings_told_in(self.config.get("steps") or Steps()):
            return open_site(*self.__what_to_build(self.__pages), self.__cache.of_file)

    def __what_to_build(self, directory):
        """Gather what a build needs.

        Args:
            directory: Where to build.

        Returns:
            The settings, the older versions of the pages, the dates that aren't written in the pages yet, and the moment for
            new dates, which is the same for all files until something changes or a new day comes.
        """
        config = self.config | {"outpath": directory}
        committed = Committed(config["searchpath"], config["encoding"], config["rules"][0].is_satisfied_by)
        return config, committed, moving_dates(config, config["automatic_dates"]).changes, self.__now

    def __from_whole_build(self, name):
        """Find a file that needs every page in a whole build, which is made the first time.

        It is a special file, one from a plugin, or a smaller copy of an image on a page that hasn't been shown lately.

        Args:
            name: The path of the file.

        Returns:
            What it holds. ``None`` if the settings leave it out.
        """
        if not self.__whole.exists():
            unfinished = self.__whole.with_name("unfinished")
            shutil.rmtree(unfinished, ignore_errors=True)
            unfinished.mkdir()
            bake(*self.__what_to_build(unfinished))
            unfinished.rename(self.__whole)
        return _file_in(self.__whole, name)

    def __copy_of_page(self, name):
        """Find the Markdown copy of a page. It is written together with the page.

        Args:
            name: The path of the copy.

        Returns:
            What it holds. ``None`` if there is no such page, or if the site has no copies.
        """
        if name.endswith(".md"):
            self.__site.render_one(OutputName(name).value())
        return (self.__pages / name).read_bytes() if name in self.__site.output.copies else None


def _file_in(directory, name) -> bytes | None:
    """Read a file, but only if it is in a certain directory. The name comes from a browser, and can lead anywhere.

    Args:
        directory: The directory, as a ``Path``.
        name: The path of the file, counted from the directory.

    Returns:
        What the file holds. ``None`` if there is no such file in the directory.
    """
    file = directory / name
    is_in_the_directory = file.is_file() and file.resolve().is_relative_to(directory.resolve())
    return file.read_bytes() if is_in_the_directory else None
