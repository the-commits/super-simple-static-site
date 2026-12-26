# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Find the code of a plugin: a file beside the settings, or an installed package."""

import importlib
import sys
from importlib.machinery import FileFinder, SourceFileLoader
from importlib.util import find_spec
from pathlib import Path
from types import ModuleType

from ssss.plugins.mistakes import INSTALLED, Origin

PACKAGE = "ssss_plugins_of_the_site"


class _Loader(SourceFileLoader):
    """Reads Python code as it is now.

    Python keeps the compiled code in ``__pycache__``, and doesn't always notice when a file is saved twice in a second. Then
    ``--serve`` would show the site with old code. The directory would also be made among what a person has written.
    """

    def get_code(self, fullname):
        """Compile a module. Python calls it.

        Args:
            fullname: The name of the module.

        Returns:
            The code.
        """
        path = self.get_filename(fullname)
        return self.source_to_code(self.get_data(path), path)


class _Finder:
    """Finds the modules in the directory of plugins. Python asks it for every module, and it answers only for those."""

    @staticmethod
    def find_spec(fullname, path=None, target=None):
        """Find a module. Python calls it.

        Args:
            fullname: The name of the module, with those of its packages.
            path: Where the package of the module is. ``None`` for a module at the top.
            target: Not used.

        Returns:
            How to load the module, or ``None`` if it isn't in the directory of plugins.
        """
        if not fullname.startswith(PACKAGE + "."):
            return None
        specs = (FileFinder(place, (_Loader, [".py"])).find_spec(fullname) for place in path)
        return next((spec for spec in specs if spec and spec.loader), None)


def open_directory(directory):
    """Let plugins be found in a directory, and forget those from before, so that they are read again.

    The directory is a package of its own. So a plugin called ``calendar`` doesn't hide the module of Python, and plugins can
    use code of each other with ``from .shared import tea``.

    Args:
        directory: The full path. It may be missing.
    """
    for name in [name for name in sys.modules if name.partition(".")[0] == PACKAGE]:
        del sys.modules[name]
    package = ModuleType(PACKAGE)
    package.__path__ = [str(directory)]
    sys.modules[PACKAGE] = package
    if _Finder not in sys.meta_path:
        sys.meta_path.insert(0, _Finder)


def find_plugin(name, directory) -> tuple:
    """Find a plugin, and run the file that it is in.

    Args:
        name: The name of the plugin.
        directory: The full path of the directory with the plugins of the site, that ``open_directory`` got.

    Returns:
        The function ``plugin``, and the ``Origin`` of the plugin.

    Raises:
        ValueError: If there is no such plugin, or if its file can't be run. The message says what to do.
    """
    directory = Path(directory)
    own = [place for place in (directory / name / "__init__.py", directory / (name + ".py")) if place.is_file()]
    if own:
        module, origin = PACKAGE + "." + name, Origin(name, directory)
    else:
        module, origin = INSTALLED + name, Origin(name, _place_of_installed(name, directory))
    try:
        function = getattr(importlib.import_module(module), "plugin", None)
    except (Exception, SystemExit) as e:
        raise origin.mistake(e, where=own[0].relative_to(directory).as_posix() if own else "") from e
    if not callable(function):
        raise ValueError(str(origin) + " has no function called plugin. It must have def plugin(add, settings):")
    return function, origin


def _place_of_installed(name, directory) -> Path:
    """Find where an installed plugin is.

    Args:
        name: The name of the plugin.
        directory: Where the plugins of the site are, for the message.

    Returns:
        The file, or the directory of a package.

    Raises:
        ValueError: If it isn't installed.
    """
    spec = find_spec(INSTALLED + name)
    if spec is None or spec.origin is None:
        raise ValueError(
            "plugin " + name + " is missing. It is " + directory.name + "/" + name + ".py beside the settings, "
            "or an installed package, such as with uvx --with ssss-" + name.replace("_", "-") + " ssss")
    place = Path(spec.origin)
    return place.parent if place.name == "__init__.py" else place
