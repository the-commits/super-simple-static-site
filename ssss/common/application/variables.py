# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""The default values of ssss, and the files that come with it.

The files are in ``ssss/scaffold``. Those in ``shared`` are used by every site that has no file of its own with the same name,
and those in ``content`` are copied once, to a new site. ``agents`` has the template of the skill for AI agents.
"""

import importlib.metadata
from datetime import date
from pathlib import Path


def scaffold_directory() -> Path:
    """Find the files that come with ssss.

    Returns:
        The path of the directory ``scaffold``, where ssss is installed.
    """
    return Path(__file__).parent.parent.parent / "scaffold"


def shared_directory() -> Path:
    """Find the templates and stylesheets that every site can use.

    Returns:
        The path of the directory ``shared``, where ssss is installed.
    """
    return scaffold_directory() / "shared"


def shared_files() -> list[str]:
    """List the templates and stylesheets that every site can use.

    Returns:
        Their names from the shared directory, such as ``_templates/base.html``, in alphabetical order. A site that has a file
        with the same name in its source uses its own.
    """
    return _files_in(shared_directory())


def shared_static_files() -> list[str]:
    """List the shared files that aren't templates: the stylesheets.

    Returns:
        Their names from the shared directory, such as ``static/css/theme.css``, in alphabetical order.
    """
    return [name for name in shared_files() if not name.startswith(application_default_template_path())]


def read_shared_file(name) -> str:
    """Read a template or stylesheet that every site can use.

    Args:
        name: Its name, as in ``shared_files``.

    Returns:
        The text of the file.

    Raises:
        FileNotFoundError: If ssss has no such file.
    """
    return read_scaffold_file("shared/" + name)


def content_of_a_new_site() -> dict:
    """Read the first pages of a new site.

    Returns:
        The text of each page, by its name in the source, such as ``blog/first-post.md``. The first post has the date of today.
    """
    today = date.today().isoformat()
    names = _files_in(scaffold_directory() / "content")
    return {name: read_scaffold_file("content/" + name).replace("__SCAFFOLD_DATE__", today) for name in names}


def _files_in(directory) -> list[str]:
    """List the files in a directory, at any depth.

    Args:
        directory: The directory, as a ``Path``.

    Returns:
        Their names from the directory, with ``/`` on every system, in alphabetical order.
    """
    return sorted(path.relative_to(directory).as_posix() for path in directory.rglob("*") if path.is_file())


def read_scaffold_file(filename) -> str:
    """Read one of the files that come with ssss.

    Args:
        filename: Its name from the directory ``scaffold``, such as ``content/index.md``.

    Returns:
        The text of the file.

    Raises:
        FileNotFoundError: If ssss has no such file.
    """
    return (scaffold_directory() / filename).read_text(encoding="utf-8")


def application_name() -> str:
    """Name the program. The command, ``ssss.yml`` and ``~/.ssss`` have their names from it.

    Returns:
        The name.
    """
    return "ssss"


def application_description() -> str:
    """Say what the program is, for ``--help``.

    Returns:
        The name of the program and what it stands for.
    """
    return application_name() + " - Super Simple Static Site"


def application_version() -> str:
    """Say which version is installed, for ``--version``.

    Returns:
        The name of the program and the version, with a space between.

    Raises:
        importlib.metadata.PackageNotFoundError: If ssss is run from its source without being installed.
    """
    return application_name() + " " + importlib.metadata.version(application_name())


def application_default_template_path() -> str:
    """Name the directory for templates, in the source and among the shared files.

    Returns:
        The name, with a slash at the end so that the name of a template can follow it.
    """
    return "_templates/"


def application_default_template_name() -> str:
    """Name the layout of a page that has no layout of its own.

    Returns:
        The name, without directory and extension.
    """
    return "default"


def application_default_template_extension() -> str:
    """Give the extension of layouts.

    Returns:
        The extension, with its dot.
    """
    return ".j2"


def application_default_output_extension() -> str:
    """Give the extension of built pages.

    Returns:
        The extension, with its dot.
    """
    return ".html"


def application_special_files() -> tuple:
    """Name the files at the top of the site that ssss writes itself, so that a blog doesn't get the address of one.

    Returns:
        The names. ``rss.xml`` and ``feed.xml`` are the same feed.
    """
    return "sitemap.xml", "rss.xml", "feed.xml", "llms.txt", "robots.txt"


def application_default_encoding() -> str:
    """Name the encoding of the source and the built pages when ``ssss.yml`` has no ``encoding``.

    Returns:
        The name, as Python knows it.
    """
    return "utf8"


def application_default_data() -> str:
    """Say which files become pages when ``ssss.yml`` has no ``data``.

    Returns:
        A regular expression for the name of a file in the source, with its directories.
    """
    return r".*\.md$"


def application_default_output() -> str:
    """Say where the site is built when ``ssss.yml`` has no ``output``.

    Returns:
        The path, from the directory where ssss is run.
    """
    return "site/build"


def application_default_source() -> str:
    """Say where the pages are when ``ssss.yml`` has no ``source``.

    Returns:
        The path, from the directory where ssss is run.
    """
    return "site/source"


def application_default_widths() -> list[int]:
    """Give the widths of the smaller copies of images, for ``sizes: yes``.

    Returns:
        The widths in pixels: about those of a phone, a tablet and a computer.
    """
    return [480, 960, 1600]


def application_default_followlinks() -> bool:
    """Say if symbolic links to directories in the source are followed when ``ssss.yml`` has no ``followlinks``.

    Returns:
        True, they are.
    """
    return True


def application_default_blog_directory() -> str:
    """Name the directory in the source where the posts of the blog are.

    Returns:
        The name. It is always the same: ``blog_url`` changes only the address.
    """
    return "blog"


def application_default_blog_url() -> str:
    """Give the address of the blog when ``ssss.yml`` has no ``blog_url``.

    Returns:
        The path, from the root of the site.
    """
    return "/" + application_default_blog_directory()


def application_default_site() -> dict:
    """Give what ``site`` in ``ssss.yml`` has when a site says nothing else.

    Returns:
        The names and their values, in a new dict each time. The address is for a site that is tried on the own computer.
    """
    return {
        "title": "Site Name",
        "description": "",
        "author": "",
        "url": "http://localhost:8000",
        "email": "",
        "blog_url": application_default_blog_url(),
    }


def application_default_template_file() -> str:
    """Name the file with the layout of a page that has no layout of its own.

    Returns:
        The name from the source or the shared directory: directory, name and extension.
    """
    return (
        application_default_template_path()
        + application_default_template_name()
        + application_default_template_extension()
    )


def application_default_theme() -> str:
    """Name the stylesheet with the colours and fonts, which a new site gets a copy of to change.

    Returns:
        The name from the source or the shared directory.
    """
    return "static/css/theme.css"


def application_default_config_data() -> dict:
    """Give the settings that ``ssss.yml`` is laid on top of.

    Returns:
        The settings, with only ``site``. Other settings that are missing get their values when they are used.
    """
    return {
        "site": application_default_site(),
    }


def application_starter_config_data(seo=True) -> dict:
    """Give the settings that a new site gets in its ``ssss.yml``.

    They are more than the defaults, to show what can be set, and they turn on automatic dates.

    Args:
        seo: False adds ``seo: false``, which leaves out the tags for search engines and social media from every build.

    Returns:
        The settings, as they are written in the file.
    """
    return {
        "site": application_default_site()
        | {"description": "Site Description", "author": "developer", "email": "developer@localhost", "language": "en"}
        | {"image": "", "image_alt": "", "twitter": "", "fediverse": "", "breadcrumbs": False}
        | ({} if seo else {"seo": False}),
        "dates": {"published": True, "updated": True},
    }


def application_default_agent_skill_content() -> str:
    """Read the text of the skill that tells AI agents how to read the site.

    Returns:
        A Jinja template, which is filled in when a site is built with ``agent_ready``.
    """
    return read_scaffold_file("agents/read-site.md.j2")
