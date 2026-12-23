# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import importlib.metadata
from datetime import date
from pathlib import Path


def scaffold_directory() -> Path:
    return Path(__file__).parent.parent.parent / "scaffold"


def shared_directory() -> Path:
    return scaffold_directory() / "shared"


def shared_files() -> list[str]:
    return _files_in(shared_directory())


def shared_static_files() -> list[str]:
    return [name for name in shared_files() if not name.startswith(application_default_template_path())]


def read_shared_file(name) -> str:
    return read_scaffold_file("shared/" + name)


def content_of_a_new_site() -> dict:
    today = date.today().isoformat()
    names = _files_in(scaffold_directory() / "content")
    return {name: read_scaffold_file("content/" + name).replace("__SCAFFOLD_DATE__", today) for name in names}


def _files_in(directory) -> list[str]:
    return sorted(path.relative_to(directory).as_posix() for path in directory.rglob("*") if path.is_file())


def read_scaffold_file(filename) -> str:
    return (scaffold_directory() / filename).read_text(encoding="utf-8")


def application_name() -> str:
    return "ssss"


def application_description() -> str:
    return application_name() + " - Super Simple Static Site"


def application_version() -> str:
    return application_name() + " " + importlib.metadata.version(application_name())


def application_default_template_path() -> str:
    return "_templates/"


def application_default_template_name() -> str:
    return "default"


def application_default_template_extension() -> str:
    return ".j2"


def application_default_output_extension() -> str:
    return ".html"


def application_special_files() -> tuple:
    return "sitemap.xml", "rss.xml", "feed.xml", "llms.txt", "robots.txt"


def application_default_encoding() -> str:
    return "utf8"


def application_default_data() -> str:
    return r".*\.md$"


def application_default_output() -> str:
    return "site/build"


def application_default_source() -> str:
    return "site/source"


def application_default_followlinks() -> bool:
    return True


def application_default_filters() -> dict:
    return {}


def application_default_blog_directory() -> str:
    return "blog"


def application_default_blog_url() -> str:
    return "/" + application_default_blog_directory()


def application_default_site() -> dict:
    return {
        "title": "Site Name",
        "description": "Site Description",
        "author": "developer",
        "url": "http://localhost:8000",
        "email": "developer@localhost",
        "blog_url": application_default_blog_url(),
    }


def application_default_template_file() -> str:
    return (
        application_default_template_path()
        + application_default_template_name()
        + application_default_template_extension()
    )


def application_default_theme() -> str:
    return "static/css/theme.css"


def application_default_config_data() -> dict:
    return {
        "site": application_default_site(),
    }


def application_starter_config_data(seo=True) -> dict:
    """The default settings, plus the ones a new site may want to fill in or turn on."""
    return {
        "site": application_default_site()
        | {"image": "", "image_alt": "", "twitter": "", "fediverse": "", "breadcrumbs": False}
        | ({} if seo else {"seo": False}),
    }


def application_default_agent_skill_content() -> str:
    return read_scaffold_file("agents/read-site.md.j2")
