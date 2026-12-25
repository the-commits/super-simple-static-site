# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import os
import shutil

from ssss.common.fs.directory import create_directory_if_not_exists


class Output:
    def __init__(self, directory, encoding):
        super().__init__()
        self.directory = directory
        self.copies = set()
        self.__encoding = encoding

    def write(self, name, text):
        with open(self.__path(name), "w", encoding=self.__encoding, newline="") as file:
            file.write(text)

    def write_copy(self, name, text):
        self.copies.add(name.value())
        self.write(name, text)

    def copy(self, file, name):
        shutil.copyfile(file, self.__path(name))

    def __path(self, name):
        path = os.path.join(self.directory, name.value())
        create_directory_if_not_exists(os.path.dirname(path))
        return path
