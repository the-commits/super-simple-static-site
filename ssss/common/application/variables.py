# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import importlib.metadata
from datetime import date
from pathlib import Path


def scaffold_directory() -> Path:
    return Path(__file__).parent.parent.parent / "scaffold"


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


def application_default_base_html() -> str:
    return application_default_template_path() + "base.html"


def application_default_breadcrumbs_template() -> str:
    return application_default_template_path() + "breadcrumbs.html"


def application_default_stylesheet() -> str:
    return "static/css/blades.min.css"


def application_default_config_data() -> dict:
    return {
        "site": application_default_site(),
    }


def application_starter_config_data() -> dict:
    """The default settings, plus the ones a new site may want to fill in or turn on."""
    return {
        "site": application_default_site()
        | {"image": "", "image_alt": "", "twitter": "", "fediverse": "", "breadcrumbs": False},
    }


def application_default_base_html_content() -> str:
    return read_scaffold_file("base.html")


def application_default_base_html_no_seo_content() -> str:
    content = read_scaffold_file("base.html")
    return strip_seo_blocks(content)


def strip_seo_blocks(content) -> str:
    import re

    pattern = r"    <!-- (?:Canonical|Open Graph|Twitter Card|Crawler content hints) -->.*?(?=\n    <!--|\n    <link rel=\"stylesheet\"|\Z)"
    return re.sub(pattern, "", content, flags=re.DOTALL)


def application_default_breadcrumbs_template_content() -> str:
    return read_scaffold_file("breadcrumbs.html")


def application_default_template_file_content() -> str:
    return read_scaffold_file("default.j2")


def application_default_stylesheet_content() -> str:
    return read_scaffold_file("blades.min.css")


def application_default_index_md_content() -> str:
    return read_scaffold_file("index.md")


def application_default_sitemap_content() -> str:
    return read_scaffold_file("sitemap.xml.j2")


def application_default_rss_content() -> str:
    return read_scaffold_file("rss.xml.j2")


def application_default_llms_txt_content() -> str:
    return read_scaffold_file("llms.txt.j2")


def application_default_agent_skill_content() -> str:
    return read_scaffold_file("agents/read-site.md.j2")


def application_default_blog_template_content() -> str:
    return read_scaffold_file("blog.j2")


def application_default_blog_index_content() -> str:
    return read_scaffold_file("blog/index.md")


def application_default_blog_first_post_content() -> str:
    return read_scaffold_file("blog/first-post.md").replace(
        "__SCAFFOLD_DATE__", date.today().isoformat()
    )
