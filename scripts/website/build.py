# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""Make a site of the README, the guides and the code, with ssss itself."""

import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path
from urllib.parse import urlsplit

import yaml

from ssss.generate.output import empty_output
from website.documents import page, page_of
from website.links import broken_links, in_directory, with_anchors
from website.reference import has_something_public, reference_of, summary_of


def build(project, target):
    """Build the whole site.

    The pages are written to a temporary directory. The old site is replaced only when the new one is finished and all its
    links lead somewhere.

    Args:
        project: The repository, as a ``Path``.
        target: Where the site is written, as a ``Path``. Only a directory that ssss has built, or an empty one, is replaced.

    Raises:
        subprocess.CalledProcessError: If ssss can't build the pages.
        ValueError: If a link leads nowhere, a document has no heading, or the target holds something else.
        OSError: If something can't be read or written.
    """
    with tempfile.TemporaryDirectory() as temporary:
        place = Path(temporary, "website")
        shutil.copytree(project / "website", place, ignore=shutil.ignore_patterns("build"))
        address = _settings(place)["url"]
        _write_pages(project, place / "source", _settings(place)["repository"])
        subprocess.run([sys.executable, "-m", "ssss", "--no-feed"], cwd=place, check=True, capture_output=True, text=True)
        _finish(place / "build", address)
        target.mkdir(parents=True, exist_ok=True)
        empty_output(str(target), str(project / "website" / "source"))
        shutil.copytree(place / "build", target, dirs_exist_ok=True)


def _settings(place) -> dict:
    """Read what the site says about itself.

    Args:
        place: The directory with ``ssss.yml``.

    Returns:
        What is under ``site``.
    """
    return yaml.safe_load((place / "ssss.yml").read_text(encoding="utf-8"))["site"]


def _write_pages(project, source, repository):
    """Write the source of every page.

    Args:
        project: The repository.
        source: Where the pages are written.
        repository: The address of the repository.
    """
    _write(source / "index.md", page_of((project / "README.md").read_text(encoding="utf-8"), repository))
    for document in (project / "docs").glob("*.md"):
        _write(source / "docs" / document.name, page_of(document.read_text(encoding="utf-8"), repository))
    version = tomllib.loads((project / "pyproject.toml").read_text(encoding="utf-8"))["tool"]["poetry"]["version"]
    modules = _modules(project)
    for name, (path, text) in modules.items():
        _write(source / "reference" / (name + ".md"), reference_of(name, text, repository + "/blob/v" + version + "/" + path))
    _write(source / "reference/index.md", _list_of(modules, version))


def _modules(project) -> dict:
    """Find the code that others can use.

    Args:
        project: The repository.

    Returns:
        The path and the text of each module that has something public, by its name, such as ``ssss.render.route``.
    """
    texts = {path.relative_to(project): path.read_text(encoding="utf-8") for path in sorted((project / "ssss").rglob("*.py"))}
    return {".".join(path.with_suffix("").parts).removesuffix(".__init__"): (path.as_posix(), text)
            for path, text in texts.items() if has_something_public(text)}


def _list_of(modules, version) -> str:
    """Write the first page of the reference.

    Args:
        modules: The modules, as from ``_modules``.
        version: The version of ssss.

    Returns:
        The page, with a link to each module and the first line that it says about itself.
    """
    lines = ["- [`" + name + "`](/reference/" + name + ".html)" + (": " + summary_of(text) if summary_of(text) else "")
             for name, (_, text) in modules.items()]
    return page("Reference", "The modules, classes and functions of ssss",
                "# Reference\n\nThe code of ssss " + version + ", for those who change it. To build a site, read the "
                "[documentation](/docs/).\n\n" + "\n".join(lines))


def _finish(built, address):
    """Prepare the built pages for their address, and follow all links in them.

    Args:
        built: The built site.
        address: Where it will be published. It can have a directory after the host.

    Raises:
        ValueError: If a link leads nowhere.
    """
    for path in built.rglob("*.html"):
        _write(path, in_directory(with_anchors(path.read_text(encoding="utf-8")), urlsplit(address).path))
    broken = broken_links(built, address)
    if broken:
        raise ValueError("links that lead nowhere:\n" + "\n".join(broken))


def _write(path, text):
    """Write a file, and make its directory first if needed.

    Args:
        path: The file.
        text: What it will hold.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
