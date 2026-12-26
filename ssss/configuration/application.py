# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import os
from pathlib import Path

from ssss.common.application import application_default_config_data
from ssss.common.fs import find_config
from ssss.common.fs.directory import create_directory_if_not_exists
from ssss.configuration.arguments import read_arguments
from ssss.configuration.checks import refuse_missing_source
from ssss.configuration.default import config_file_path
from ssss.configuration.settings import build_config, read_settings, with_defaults
from ssss.configuration.starter import create_content, create_structure, customize, write_starter_settings


class Application:
    def __init__(self):
        self.config = {}
        self.data = application_default_config_data()
        self.__arguments = read_arguments()
        self.__settings_file = _chosen_file(self.__arguments.config)

        if self.__starts_a_site():
            self.init_config()
        if self.__settings_file is None:
            self.__settings_file = Path(find_config())
        self.load_config()

    def __getitem__(self, item):
        return self.config[item]

    def init_config(self):
        self.__settings_file = self.__settings_file or config_file_path().absolute()
        write_starter_settings(self.__settings_file, seo=not self.__arguments.no_seo)

    def load_config(self):
        self.data = with_defaults(self.data, read_settings(self.__settings_file))
        self.config = build_config(self.data, self.__arguments, self.__settings_file)
        if not self.__starts_a_site():
            refuse_missing_source(self.config["searchpath"])
        if not self.only_customizes() and not self.only_converts_dates():
            self.__make_directories()
        if self.__arguments.scaffold:
            create_content(self.config)
        if self.__arguments.customize is not None:
            customize(self.config, self.__arguments.customize)

    def only_creates_structure(self):
        return self.__arguments.init and not self.__arguments.scaffold

    def only_customizes(self):
        return self.__arguments.customize is not None and not self.__arguments.scaffold

    def only_converts_dates(self):
        return self.__arguments.convert_dates and not self.__starts_a_site()

    def __make_directories(self):
        if self.config["read_only"] and not self.__starts_a_site():
            create_directory_if_not_exists(self.config["outpath"])
        else:
            create_structure(self.config)

    def __starts_a_site(self):
        return self.__arguments.init or self.__arguments.scaffold


def _chosen_file(path) -> Path | None:
    if path is None:
        return None
    path = path or "."
    if path.endswith("/") or os.path.isdir(path):
        raise IsADirectoryError(path + " is a directory. Name a file in it, such as " + os.path.join(path, "ssss.yml"))
    return Path(os.path.abspath(path) if os.path.isfile(path) else os.path.join(os.getcwd(), path))
