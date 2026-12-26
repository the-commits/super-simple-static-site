# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Join the command line and ``ssss.yml`` into the settings of a build."""

import os
from pathlib import Path

from ssss.common.application import application_default_config_data
from ssss.common.fs import find_config
from ssss.common.fs.directory import create_directory_if_not_exists
from ssss.common.io import warnings_told_in
from ssss.common.steps import Steps
from ssss.configuration.arguments import read_arguments
from ssss.configuration.checks import refuse_missing_source
from ssss.configuration.default import config_file_path
from ssss.configuration.plugins import directory_of_plugins, with_plugins, with_variables
from ssss.configuration.settings import build_config, read_settings, with_defaults
from ssss.configuration.starter import create_content, create_structure, customize, write_starter_settings
from ssss.plugins import chosen_plugins, load_plugins


class Application:
    """What ssss is asked to do, and the settings to do it with.

    To make one reads the command line and the settings, and also does what comes before a build: it makes the files of a new
    site, the directories that are missing, and the copies that ``--customize`` asks for.

    ``config`` has the settings of the build, see ``build_config``, and ``application["outpath"]`` is short for
    ``application.config["outpath"]``. ``data`` has the settings as they are in the file, with default values.
    """

    def __init__(self, steps=None):
        """Read the settings and make what is missing. All choices come from the command line.

        Args:
            steps: The ``Steps`` to read and build in. Without it, nothing is changed and nobody is told.

        Raises:
            OSError: If there are no settings, or a file can't be read or written.
            ValueError: If a setting can't be used.
            SystemExit: If the command line asks for help or the version, or is wrong.
        """
        self.config = {}
        self.__steps = steps or Steps()
        self.data = application_default_config_data()
        self.__arguments = read_arguments()
        self.__settings_file = _chosen_file(self.__arguments.config)

        if self.__starts_a_site():
            self.init_config()
        if self.__settings_file is None:
            self.__settings_file = Path(find_config())
        self.load_config()

    def __getitem__(self, item):
        """Give one of the settings of the build.

        Args:
            item: Its name, such as ``outpath``.

        Returns:
            The setting.

        Raises:
            KeyError: If there is none with that name.
        """
        return self.config[item]

    def init_config(self):
        """Write the settings of a new site.

        The file is the one that ``--config`` names, or else ``ssss.yml`` in the directory where ssss is run. If it exists and
        the person wants to keep it, the site is made with the settings in it.

        Raises:
            OSError: If the file can't be written.
        """
        self.__settings_file = self.__settings_file or config_file_path().absolute()
        write_starter_settings(self.__settings_file, seo=not self.__arguments.no_seo)

    def load_config(self):
        """Read the settings from their file, and do what the command line asks for before a build.

        The settings are checked first, so that nothing is made with settings that can't be used.

        Raises:
            OSError: If a file can't be read or written.
            ValueError: If a setting can't be used, the source is missing, or ``--customize`` names an unknown file.
        """
        self.data, self.config = self.__read(self.data)
        if not self.__starts_a_site():
            refuse_missing_source(self.config["searchpath"])
        only_shows_the_site = self.port() is not None and not self.__starts_a_site()
        if not self.only_customizes() and not self.only_converts_dates() and not only_shows_the_site:
            self.__make_directories()
        if self.__arguments.scaffold:
            create_content(self.config)
        if self.__arguments.customize is not None:
            customize(self.config, self.__arguments.customize)

    def read_config_again(self) -> dict:
        """Read the settings as they are now, with the same choices from the command line. Nothing is made.

        Returns:
            The settings of the build, see ``build_config``.

        Raises:
            OSError: If the file can't be read.
            ValueError: If a setting can't be used, or the source is missing.
        """
        _, config = self.__read(application_default_config_data())
        refuse_missing_source(config["searchpath"])
        return config

    def __read(self, defaults) -> tuple[dict, dict]:
        """Read the settings, in the step ``settings``. All checks are made on what the hooks want them to be.

        The plugins are loaded first, since they can have hooks for that step too.

        Args:
            defaults: The default settings.

        Returns:
            The settings as they are in the file, with default values, and then those of the build, with the ``steps`` and what
            the plugins offer.

        Raises:
            OSError: If the file can't be read.
            ValueError: If a setting or a plugin can't be used.
        """
        written = read_settings(self.__settings_file)
        chosen, directory = chosen_plugins(written.get("plugins")), directory_of_plugins(self.__settings_file)
        offered = load_plugins(chosen, directory, serving=self.port() is not None)
        steps = self.__steps.with_more(offered.hooks, offered.listeners)
        with warnings_told_in(steps):
            said = steps.run("settings", "", lambda: written)
            defaults = with_variables(defaults, with_defaults(defaults, said), offered)
            settings = with_defaults(defaults, said)
            config = build_config(settings, self.__arguments, self.__settings_file) | {"steps": steps}
            return settings, with_plugins(config, offered, directory) if chosen.production or chosen.dev else config

    def port(self) -> int | None:
        """Tell where to show the site while it is written.

        Returns:
            The port after ``--serve``, or ``None`` if the site is to be built instead.
        """
        return self.__arguments.serve

    def only_creates_structure(self):
        """Tell if ssss is done when the settings and the directories are made.

        Returns:
            True for ``--init`` without ``--scaffold``.
        """
        return self.__arguments.init and not self.__arguments.scaffold

    def only_customizes(self):
        """Tell if ssss is done when a shared file is copied, or the names of them are listed.

        Returns:
            True for ``--customize`` without ``--scaffold``. The directories of the site aren't made then, also not with
            ``--init``.
        """
        return self.__arguments.customize is not None and not self.__arguments.scaffold

    def only_converts_dates(self):
        """Tell if ssss only moves the dates that ssss 3.7.0 kept in a file to the pages.

        Returns:
            True for ``--convert-dates``, but not together with ``--init`` or ``--scaffold``, since a new site has no such
            file.
        """
        return self.__arguments.convert_dates and not self.__starts_a_site()

    def __make_directories(self):
        """Make the directories that a build needs. With ``--read-only``, only the output, except for a new site.

        Raises:
            OSError: If a directory can't be made.
        """
        if self.config["read_only"] and not self.__starts_a_site():
            create_directory_if_not_exists(self.config["outpath"])
        else:
            create_structure(self.config)

    def __starts_a_site(self):
        """Tell if a new site is made.

        Returns:
            True for ``--init`` and ``--scaffold``.
        """
        return self.__arguments.init or self.__arguments.scaffold


def _chosen_file(path) -> Path | None:
    """Find the file that ``--config`` names.

    Args:
        path: What is written after ``--config``, or ``None`` if it isn't given.

    Returns:
        The full path, or ``None`` if nothing is chosen. The file may not exist, since ``--init`` can make it.

    Raises:
        IsADirectoryError: If it is a directory, is empty, or ends with a slash.
    """
    if path is None:
        return None
    path = path or "."
    if path.endswith("/") or os.path.isdir(path):
        raise IsADirectoryError(path + " is a directory. Name a file in it, such as " + os.path.join(path, "ssss.yml"))
    return Path(os.path.abspath(path) if os.path.isfile(path) else os.path.join(os.getcwd(), path))
