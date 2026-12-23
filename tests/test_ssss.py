# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

import os
import re
import stat
import subprocess
from datetime import date
from html import unescape
from os import unlink
from urllib.parse import unquote, urlsplit

import yaml

from ssss.common.application.variables import (
    application_default_base_html_content,
    application_default_template_file_content,
    application_default_index_md_content,
    application_default_stylesheet_content,
)
from ssss.common.fs import make_empty
from ssss.common.fs.file import touch_if_not_exists


import sys


def run_ssss(*args, stdin=None):
    result = start_ssss(*args, stdin=stdin)
    return result.stdout, result.returncode


def start_ssss(*args, stdin=None):
    return subprocess.run(
        [sys.executable, "-m", "ssss"] + list(args), capture_output=True, text=True, input=stdin
    )


def test_ssss_no_args():
    output, returncode = run_ssss()
    assert returncode == 1
    assert "No configuration file found" in output


def test_ssss_version():
    output, returncode = run_ssss("--version")
    assert returncode == 0
    assert "ssss" in output


def test_ssss_short_version():
    output, returncode = run_ssss("-v")
    assert returncode == 0
    assert "ssss" in output


def test_ssss_no_args_after_init():
    for args in (("--scaffold", "-c", "test.yml"), ("-c", "test.yml")):
        result = start_ssss(*args)
        assert result.returncode == 0
        assert "Looking at: _templates/__index.j2, using default template: _templates/default.j2" in result.stderr
        assert "Looking at" not in result.stdout

    unlink("test.yml")
    make_empty("site", True)


def test_ssss_no_args_after_init_with_empty_config():
    touch_if_not_exists("test.yml")
    output, returncode = run_ssss("-c", "test.yml")

    assert returncode == 1
    assert "Configuration file is empty." in output

    unlink("test.yml")


def test_ssss_help_description():
    output, returncode = run_ssss("--help")
    assert returncode == 0
    assert "ssss - Super Simple Static Site" in output

    output, returncode = run_ssss("-h")
    assert returncode == 0
    assert "-h, --help" in output and "show this help message and exit" in output


def test_ssss_long_help():
    output, returncode = run_ssss("--help")
    assert returncode == 0
    assert "-h, --help" in output and "show this help message and exit" in output


def test_ssss_init():
    output, returncode = run_ssss("--init")
    assert returncode == 0

    with open("ssss.yml", "r") as f:
        actual_contents = f.read()

    with open("tests/data/ssss.yml", "r") as f:
        expected_contents = f.read()

    unlink("ssss.yml")
    make_empty("site", True)

    assert actual_contents == expected_contents


def test_ssss_init_only():
    output, returncode = run_ssss("--init")
    assert returncode == 0

    site_exists = os.path.exists("site")
    source_exists = os.path.exists("site/source")
    templates_exist = os.path.exists("site/source/_templates")
    build_exists = os.path.exists("site/build")
    base_not_written = not os.path.exists("site/source/_templates/base.html")
    template_not_written = not os.path.exists("site/source/_templates/default.j2")
    index_not_written = not os.path.exists("site/source/index.md")

    unlink("ssss.yml")
    make_empty("site", True)

    assert site_exists and source_exists and templates_exist and build_exists
    assert base_not_written and template_not_written and index_not_written


def test_ssss_init_with_config():
    output, returncode = run_ssss("--init", "--config", "custom_config.yaml")
    assert returncode == 0

    with open("custom_config.yaml", "r") as f:
        actual_contents = f.read()

    with open("tests/data/ssss.yml", "r") as f:
        expected_contents = f.read()

    unlink("custom_config.yaml")
    make_empty("site", True)

    assert actual_contents == expected_contents


def test_ssss_scaffold():
    output, returncode = run_ssss("--scaffold")
    assert returncode == 0

    site_exists = os.path.exists("site")
    source_exists = os.path.exists("site/source/index.md")
    template_exists = os.path.exists("site/source/_templates/default.j2")
    base_exists = os.path.exists("site/source/_templates/base.html")
    data_exists = os.path.exists("site/build/index.html")

    with open("site/source/index.md", "r") as f:
        index_md_content = f.read()
    with open("site/source/_templates/default.j2", "r") as f:
        template_content = f.read()
    with open("site/source/_templates/base.html", "r") as f:
        base_html_content = f.read()

    unlink("ssss.yml")
    make_empty("site", True)

    assert (
        site_exists
        and source_exists
        and template_exists
        and base_exists
        and data_exists
    )
    assert index_md_content == application_default_index_md_content()
    assert template_content == application_default_template_file_content()
    assert base_html_content == application_default_base_html_content()


def linked_stylesheet_after_scaffold(*args):
    """The built stylesheet that the scaffold's start page links to."""
    output, returncode = run_ssss("--scaffold", *args)
    assert returncode == 0, output
    try:
        with open("site/build/index.html", "r", encoding="utf-8") as f:
            links = re.findall(r'<link rel="stylesheet" href="/([^"]+)">', f.read())
        assert len(links) == 1
        with open(os.path.join("site/build", links[0]), "r", encoding="utf-8") as f:
            return f.read()
    finally:
        unlink("ssss.yml")
        make_empty("site", True)


def test_ssss_scaffold_builds_the_stylesheet_it_links_to():
    assert linked_stylesheet_after_scaffold() == application_default_stylesheet_content().rstrip("\n")


def test_ssss_scaffold_no_seo_builds_the_stylesheet_it_links_to():
    assert linked_stylesheet_after_scaffold("--no-seo") == application_default_stylesheet_content().rstrip("\n")


def test_ssss_init_no_write_permission():
    locked_dir = "/tmp/ssss_locked_dir"
    os.makedirs(locked_dir, exist_ok=True)
    os.chmod(locked_dir, stat.S_IRUSR | stat.S_IXUSR)
    try:
        output, returncode = run_ssss("--init", "-c", locked_dir + "/ssss.yml")
        assert returncode == 1
        assert "No write permission" in output
    finally:
        os.chmod(locked_dir, stat.S_IRWXU)
        os.rmdir(locked_dir)


def test_ssss_init_twice_does_not_overwrite_config():
    run_ssss("--scaffold")

    with open("ssss.yml", "r") as f:
        original = f.read()

    output, returncode = run_ssss("--init")
    assert returncode == 0

    with open("ssss.yml", "r") as f:
        after = f.read()

    unlink("ssss.yml")
    make_empty("site", True)

    assert original == after


def test_ssss_scaffold_with_dedicated_template():
    run_ssss("--scaffold")

    with open("site/source/_templates/__index.j2", "w") as f:
        f.write(
            '{% extends "_templates/base.html" %}\n'
            "{% block content %}\n"
            "<article>{{ content }}</article>\n"
            "{% endblock %}\n"
        )

    output, returncode = run_ssss()
    assert returncode == 0
    assert os.path.exists("site/build/index.html")

    with open("site/build/index.html", "r") as f:
        html = f.read()

    unlink("ssss.yml")
    make_empty("site", True)

    assert "<article>" in html


def test_ssss_scaffold_with_subdirectory_content():
    run_ssss("--scaffold")

    os.makedirs("site/source/blog", exist_ok=True)
    with open("site/source/blog/post.md", "w") as f:
        f.write("# Post\n\nHello from blog.\n")

    output, returncode = run_ssss()
    assert returncode == 0
    assert os.path.exists("site/build/blog/post.html")

    unlink("ssss.yml")
    make_empty("site", True)


def test_ssss_scaffold_blog_uses_current_date_and_lists_posts():
    # The scaffold may run across midnight; accept either day.
    before = date.today().isoformat()
    run_ssss("--scaffold")
    after = date.today().isoformat()

    with open("site/source/blog/first-post.md", "r", encoding="utf-8") as f:
        first_post = f.read()

    with open("site/source/blog/second.md", "w", encoding="utf-8") as f:
        f.write("Title: Second\nDate: 2000-01-01\n\n# Second\n")

    output, returncode = run_ssss()

    with open("site/build/blog/index.html", "r", encoding="utf-8") as f:
        listing = f.read()

    unlink("ssss.yml")
    make_empty("site", True)

    assert returncode == 0
    scaffold_date = first_post.split("Date: ", 1)[1].split("\n", 1)[0]
    assert scaffold_date in (before, after)
    assert '<a href="/blog/first-post.html">Hello, World!</a> — ' + scaffold_date in listing
    assert '<a href="/blog/second.html">Second</a> — 2000-01-01' in listing
    assert listing.index("first-post.html") < listing.index("second.html")


def test_ssss_posts_lists_only_rendered_pages():
    run_ssss("--scaffold")

    with open("ssss.yml", "a", encoding="utf-8") as f:
        f.write("data: '(index|blog/index|blog/first-post)\\.md'\n")
    with open("site/source/blog/not-rendered.md", "w", encoding="utf-8") as f:
        f.write("Title: Not rendered\nDate: 2000-01-01\n\n# Not rendered\n")

    output, returncode = run_ssss()

    with open("site/build/blog/index.html", "r", encoding="utf-8") as f:
        listing = f.read()
    rendered = os.path.exists("site/build/blog/not-rendered.html")

    unlink("ssss.yml")
    make_empty("site", True)

    assert returncode == 0
    assert not rendered
    assert "first-post.html" in listing
    assert "not-rendered" not in listing

def test_ssss_build_reports_missing_posts_directory():
    run_ssss("--scaffold")

    with open("site/source/blog/index.md", "r", encoding="utf-8") as f:
        index = f.read()
    with open("site/source/blog/index.md", "w", encoding="utf-8") as f:
        f.write(index.replace('posts("blog")', 'posts("blgo")'))

    output, returncode = run_ssss()

    unlink("ssss.yml")
    make_empty("site", True)

    assert returncode == 1
    assert "posts() directory not found:" in output
    assert "Traceback" not in output


def test_ssss_scaffold_listing_escapes_post_titles():
    run_ssss("--scaffold")

    with open("site/source/blog/arrays.md", "w", encoding="utf-8") as f:
        f.write("Title: Arrays [part 1] *draft*\nDate: 2000-01-01\n\n# Arrays\n")

    output, returncode = run_ssss()

    with open("site/build/blog/index.html", "r", encoding="utf-8") as f:
        listing = f.read()

    unlink("ssss.yml")
    make_empty("site", True)

    assert returncode == 0
    assert '<a href="/blog/arrays.html">Arrays [part 1] *draft*</a> — 2000-01-01' in listing


def test_ssss_scaffold_writes_sitemap_and_rss_and_llms():
    output, returncode = run_ssss("--scaffold", "-c", "test.yml")
    assert returncode == 0

    assert os.path.exists("site/source/_templates/sitemap.xml.j2")
    assert os.path.exists("site/source/_templates/rss.xml.j2")
    assert os.path.exists("site/source/_templates/llms.txt.j2")
    assert os.path.exists("site/build/sitemap.xml")
    assert os.path.exists("site/build/rss.xml")
    assert os.path.exists("site/build/feed.xml")
    assert os.path.exists("site/build/llms.txt")
    assert os.path.exists("site/build/robots.txt")

    unlink("test.yml")
    make_empty("site", True)


def test_ssss_scaffold_no_sitemap_skips_sitemap():
    output, returncode = run_ssss("--scaffold", "--no-sitemap", "-c", "test.yml")
    assert returncode == 0
    assert not os.path.exists("site/source/_templates/sitemap.xml.j2")
    assert not os.path.exists("site/build/sitemap.xml")
    assert os.path.exists("site/source/_templates/rss.xml.j2")
    assert os.path.exists("site/build/rss.xml")

    unlink("test.yml")
    make_empty("site", True)


def test_ssss_scaffold_no_feed_skips_rss():
    output, returncode = run_ssss("--scaffold", "--no-feed", "-c", "test.yml")
    assert returncode == 0
    assert not os.path.exists("site/source/_templates/rss.xml.j2")
    assert not os.path.exists("site/build/rss.xml")
    assert not os.path.exists("site/build/feed.xml")
    assert os.path.exists("site/source/_templates/sitemap.xml.j2")
    assert os.path.exists("site/build/sitemap.xml")

    unlink("test.yml")
    make_empty("site", True)


def test_ssss_scaffold_no_llm_skips_llms_txt():
    output, returncode = run_ssss("--scaffold", "--no-llm", "-c", "test.yml")
    assert returncode == 0
    assert not os.path.exists("site/source/_templates/llms.txt.j2")
    assert not os.path.exists("site/build/llms.txt")
    assert os.path.exists("site/source/_templates/sitemap.xml.j2")
    assert os.path.exists("site/build/sitemap.xml")

    unlink("test.yml")
    make_empty("site", True)


def test_ssss_scaffold_no_seo_base_html_omits_og():
    output, returncode = run_ssss("--scaffold", "--no-seo", "-c", "test.yml")
    assert returncode == 0

    with open("site/source/_templates/base.html", "r") as f:
        content = f.read()

    unlink("test.yml")
    make_empty("site", True)

    assert 'property="og:title"' not in content
    assert 'name="twitter:card"' not in content
    assert 'rel="canonical"' not in content


def test_ssss_scaffold_overwrite_yes_replaces_file():
    run_ssss("--scaffold", "-c", "test.yml")

    with open("site/source/_templates/base.html", "w") as f:
        f.write("replaced")

    num_prompts = 6
    output, returncode = run_ssss(
        "--scaffold", "-c", "test.yml", stdin="y\n" * num_prompts
    )
    assert returncode == 0

    with open("site/source/_templates/base.html", "r") as f:
        content = f.read()

    unlink("test.yml")
    make_empty("site", True)

    assert "replaced" not in content
    assert "<!doctype html>" in content


def test_ssss_build_renders_other_files_as_themselves():
    run_ssss("--scaffold")

    os.makedirs("site/source/static/css", exist_ok=True)
    with open("site/source/static/css/style.css", "w", encoding="utf-8") as f:
        f.write("/* {{ title }} */\nbody { color: red; }\n")

    output, returncode = run_ssss()

    with open("site/build/static/css/style.css", "r", encoding="utf-8") as f:
        css = f.read()

    unlink("ssss.yml")
    make_empty("site", True)

    assert returncode == 0
    assert css == "/* Site Name */\nbody { color: red; }"


def test_ssss_build_skips_partial_and_hidden_files():
    run_ssss("--scaffold")

    os.makedirs("site/source/_parts")
    os.makedirs("site/source/.hidden")
    for path in ("_draft.md", ".secret.md", "_parts/part.md", ".hidden/page.md", "blog/_draft.md"):
        with open("site/source/" + path, "w", encoding="utf-8") as f:
            f.write("# Not rendered\n")

    output, returncode = run_ssss()

    built = sorted(os.path.join(root, name) for root, _, names in os.walk("site/build") for name in names)

    unlink("ssss.yml")
    make_empty("site", True)

    assert returncode == 0
    assert built == [
        "site/build/blog/first-post.html",
        "site/build/blog/index.html",
        "site/build/feed.xml",
        "site/build/index.html",
        "site/build/llms.txt",
        "site/build/robots.txt",
        "site/build/rss.xml",
        "site/build/sitemap.xml",
        "site/build/static/css/blades.min.css",
    ]


def test_ssss_build_renders_nested_directories():
    run_ssss("--scaffold")

    os.makedirs("site/source/docs/guide")
    for path in ("docs/guide/index.md", "docs/guide/start.md"):
        with open("site/source/" + path, "w", encoding="utf-8") as f:
            f.write("# " + path + "\n")

    result = start_ssss()

    with open("site/build/docs/guide/index.html", "r", encoding="utf-8") as f:
        index = f.read()
    with open("site/build/docs/guide/start.html", "r", encoding="utf-8") as f:
        start = f.read()

    unlink("ssss.yml")
    make_empty("site", True)

    assert result.returncode == 0
    assert "Looking at: _templates/docs/guide/__start.j2, _templates/docs/guide.j2, using default template: " \
        "_templates/default.j2" in result.stderr
    assert '<link rel="canonical" href="http://localhost:8000/docs/guide">' in index
    assert '<link rel="canonical" href="http://localhost:8000/docs/guide/start.html">' in start


def test_ssss_build_copies_binary_files():
    run_ssss("--scaffold")

    image = b"\x89PNG\r\n\x1a\n\x00\x00{{ title }}\n"
    os.makedirs("site/source/static", exist_ok=True)
    with open("site/source/static/icon.png", "wb") as f:
        f.write(image)

    output, returncode = run_ssss()

    with open("site/build/static/icon.png", "rb") as f:
        built = f.read()

    unlink("ssss.yml")
    make_empty("site", True)

    assert returncode == 0
    assert built == image


def test_ssss_build_reports_undecodable_file():
    run_ssss("--scaffold")

    with open("site/source/image.png", "wb") as f:
        f.write(b"\x89PNG\xff\xfe")

    output, returncode = run_ssss()

    unlink("ssss.yml")
    make_empty("site", True)

    assert returncode == 1
    assert "Unable to decode image.png" in output
    assert "Traceback" not in output


def test_ssss_build_reports_each_file_on_stderr():
    run_ssss("--scaffold")

    result = start_ssss()

    unlink("ssss.yml")
    make_empty("site", True)

    assert result.returncode == 0
    assert result.stderr.splitlines() == [
        "Rendering blog/first-post.md...",
        "Rendering blog/index.md...",
        "Rendering index.md...",
        "No template found for index.md",
        "Looking at: _templates/__index.j2, using default template: _templates/default.j2",
        "Rendering static/css/blades.min.css...",
    ]


def test_ssss_build_gives_site_variables_to_templates_and_content():
    run_ssss("--scaffold")

    with open("site/source/_templates/default.j2", "w", encoding="utf-8") as f:
        f.write("{{ site.title }} | {{ title }} | {{ content }}")
    with open("site/source/index.md", "w", encoding="utf-8") as f:
        f.write("Title: Home\n\n{{ site.title }}, {{ title }}, {{ author }}\n")

    output, returncode = run_ssss()

    with open("site/build/index.html", "r", encoding="utf-8") as f:
        html = f.read()

    unlink("ssss.yml")
    make_empty("site", True)

    assert returncode == 0
    assert html == "Site Name | Home | <p>Site Name, Home, developer</p>"


def test_ssss_scaffold_describes_a_post_to_social_media():
    run_ssss("--scaffold")

    with open("site/source/blog/tricky.md", "w", encoding="utf-8") as f:
        f.write('Title: Say "hi" & <bye>\nDate: 2026-01-02\nDescription: First "line"\n    second line\n'
                "Image: /static/a.png\n\n# Hi\n")
    with open("site/source/blog/remote.md", "w", encoding="utf-8") as f:
        f.write("Title: Remote\nImage: https://example.com/b.png\n\n# Remote\n")

    output, returncode = run_ssss()

    built = {}
    for name in ("index", "blog/tricky", "blog/remote"):
        with open("site/build/" + name + ".html", "r", encoding="utf-8") as f:
            built[name] = f.read()

    unlink("ssss.yml")
    make_empty("site", True)

    assert returncode == 0
    for start in ("<title>", '<meta property="og:title" content="', '<meta name="twitter:title" content="'):
        assert start + "Say &#34;hi&#34; &amp; &lt;bye&gt;" in built["blog/tricky"]
    for name in ('name="description"', 'property="og:description"', 'name="twitter:description"'):
        assert "<meta " + name + ' content="First &#34;line&#34; second line">' in built["blog/tricky"]
    for name in ('property="og:image"', 'name="twitter:image"'):
        assert "<meta " + name + ' content="http://localhost:8000/static/a.png">' in built["blog/tricky"]
        assert "<meta " + name + ' content="https://example.com/b.png">' in built["blog/remote"]
        assert name not in built["index"]
    assert '<meta property="og:type" content="article">' in built["blog/tricky"]
    assert '<meta property="og:type" content="website">' in built["index"]
    assert '<meta property="og:locale" content="en_US">' in built["index"]


def test_ssss_scaffold_takes_social_media_defaults_from_the_site():
    run_ssss("--scaffold")

    with open("ssss.yml", "a", encoding="utf-8") as f:
        f.write("  image: /static/site.png\n  image_alt: A red \"door\"\n  image_width: 1200\n  image_height: 630\n"
                "  twitter: someone\n  fediverse: someone@example.social\n"
                "  me: https://example.social/@someone\n  language: sv\n")
    with open("site/source/blog/own.md", "w", encoding="utf-8") as f:
        f.write("Title: Own\nImage: /static/own.png\nLocale: sv_SE\nFediverse: @other@example.org\n\n# Own\n")

    output, returncode = run_ssss()

    with open("site/build/index.html", "r", encoding="utf-8") as f:
        index = f.read()
    with open("site/build/blog/own.html", "r", encoding="utf-8") as f:
        own = f.read()

    unlink("ssss.yml")
    make_empty("site", True)

    assert returncode == 0
    for tag in ('property="og:image" content="http://localhost:8000/static/site.png"',
                'property="og:image:width" content="1200"', 'property="og:image:height" content="630"',
                'property="og:image:alt" content="A red &#34;door&#34;"',
                'name="twitter:image:alt" content="A red &#34;door&#34;"',
                'name="twitter:card" content="summary_large_image"', 'name="twitter:site" content="@someone"'):
        assert "<meta " + tag + ">" in index
    assert '<meta name="fediverse:creator" content="@someone@example.social">' in index
    assert '<meta name="fediverse:creator" content="@other@example.org">' in own
    assert '<link rel="me" href="https://example.social/@someone">' in index
    assert "og:locale" not in index
    assert '<meta property="og:locale" content="sv_SE">' in own
    assert "http://localhost:8000/static/own.png" in own
    assert "image:alt" not in own


def test_ssss_scaffold_names_no_fediverse_account_until_there_is_one():
    output, returncode = run_ssss("--scaffold")

    with open("site/build/index.html", "r", encoding="utf-8") as f:
        html = f.read()

    unlink("ssss.yml")
    make_empty("site", True)

    assert returncode == 0
    assert "fediverse" not in html
    assert 'rel="me"' not in html


def test_ssss_scaffold_links_to_every_profile_of_the_owner():
    run_ssss("--scaffold", "--no-seo")

    with open("ssss.yml", "a", encoding="utf-8") as f:
        f.write("  me:\n    - https://example.social/@someone\n    - https://example.com/a?b&c\n")

    output, returncode = run_ssss()

    with open("site/build/index.html", "r", encoding="utf-8") as f:
        html = f.read()

    unlink("ssss.yml")
    make_empty("site", True)

    assert returncode == 0
    assert '<link rel="me" href="https://example.social/@someone">' in html
    assert '<link rel="me" href="https://example.com/a?b&amp;c">' in html


def test_ssss_scaffold_names_the_site_on_pages_with_their_own_title():
    output, returncode = run_ssss("--scaffold")

    with open("site/build/blog/first-post.html", "r", encoding="utf-8") as f:
        html = f.read()

    unlink("ssss.yml")
    make_empty("site", True)

    assert returncode == 0
    assert '<meta property="og:title" content="Hello, World!">' in html
    assert '<meta property="og:site_name" content="Site Name">' in html
    assert 'title="Site Name RSS Feed"' in html


def canonical_addresses():
    """The address each built page names as its own, without the site's."""
    found = {}
    for root, _, names in os.walk("site/build"):
        for name in names:
            if name.endswith(".html"):
                with open(os.path.join(root, name), "r", encoding="utf-8") as f:
                    html = f.read()
                canonical = re.search(r'<link rel="canonical" href="http://localhost:8000([^"]*)">', html).group(1)
                assert '<meta property="og:url" content="http://localhost:8000' + canonical + '">' in html
                found[os.path.relpath(os.path.join(root, name), "site/build")] = canonical
    return found


def test_ssss_build_names_addresses_that_any_web_server_has():
    run_ssss("--scaffold")
    pages = canonical_addresses()
    exists = {page: os.path.exists("site/build" + (address if address.endswith(".html") else address + "/index.html"))
              for page, address in pages.items()}

    with open("ssss.yml", "a", encoding="utf-8") as f:
        f.write("clean_urls: true\n")
    output, returncode = run_ssss()
    clean = canonical_addresses()

    unlink("ssss.yml")
    make_empty("site", True)

    assert returncode == 0
    assert pages == {"index.html": "/", "blog/index.html": "/blog", "blog/first-post.html": "/blog/first-post.html"}
    assert all(exists.values())
    assert clean == pages | {"blog/first-post.html": "/blog/first-post"}


def test_ssss_build_gives_the_same_address_to_listings_and_special_files():
    run_ssss("--scaffold")
    with open("site/source/blog/index.md", "a", encoding="utf-8") as f:
        f.write("\n{% for post in posts('blog') %}listed={{ post.page_url }};{% endfor %}\n")
    for name in ("sitemap.xml", "rss.xml", "llms.txt"):
        with open("site/source/_templates/" + name + ".j2", "w", encoding="utf-8") as f:
            f.write("{% for page in pages %}listed={{ page.page_url }};{% endfor %}")

    found = []
    for setting in ("clean_urls: false\n", "clean_urls: true\n"):
        with open("ssss.yml", "r", encoding="utf-8") as f:
            config = f.read().replace("clean_urls: false\n", "")
        with open("ssss.yml", "w", encoding="utf-8") as f:
            f.write(config + setting)
        output, returncode = run_ssss()
        assert returncode == 0, output
        addresses = {}
        for name in ("blog/index.html", "sitemap.xml", "rss.xml", "feed.xml", "llms.txt"):
            with open("site/build/" + name, "r", encoding="utf-8") as f:
                addresses[name] = set(re.findall("listed=([^;]*);", f.read()))
        found.append(addresses)

    unlink("ssss.yml")
    make_empty("site", True)

    for addresses, post in zip(found, ("/blog/first-post.html", "/blog/first-post")):
        assert addresses.pop("blog/index.html") == {post}
        for name, listed in addresses.items():
            assert listed == {"/", "/blog", post}, name


def built_file(address):
    """The file a web server has at an address of the site, or None."""
    parts = urlsplit(unescape(address))
    path = "site/build" + unquote(parts.path)
    if os.path.isdir(path):
        path = os.path.join(path, "index.html")
    return None if parts.query or parts.fragment or not os.path.isfile(path) else os.path.relpath(path, "site/build")


def test_ssss_build_gives_pages_with_any_name_an_address_that_works():
    run_ssss("--scaffold")
    odd = ["what?", "c#1", "100%", "å b", 'R&D "x"', "it's <new>"]
    for name in odd:
        with open("site/source/blog/" + name + ".md", "w", encoding="utf-8") as f:
            f.write("Title: Odd\n\n# Odd\n")
    with open("site/source/blog/index.md", "a", encoding="utf-8") as f:
        f.write("\n{% for post in posts('blog') %}<i>{{ post.url }}</i><b>{{ post.page_url }}</b>{% endfor %}\n")
    output, returncode = run_ssss()

    pages = {"blog/" + name + ".html" for name in [*odd, "index", "first-post"]} | {"index.html"}
    own = {page: built_file(address) for page, address in canonical_addresses().items()}
    listed = {}
    for name, pattern in (("sitemap.xml", "<loc>http://localhost:8000(.*?)</loc>"),
                          ("rss.xml", "<link>http://localhost:8000(/.*?)</link>"),
                          ("llms.txt", r"\]\(http://localhost:8000(.*?)\)\n")):
        with open("site/build/" + name, "r", encoding="utf-8") as f:
            listed[name] = {built_file(address) for address in re.findall(pattern, f.read())}
    with open("site/build/blog/index.html", "r", encoding="utf-8") as f:
        html = f.read()
    posts = [{built_file(address) for address in re.findall(pattern, html)} for pattern in ("<i>(.*?)</i>", "<b>(.*?)</b>")]

    unlink("ssss.yml")
    make_empty("site", True)

    assert returncode == 0, output
    assert posts == [pages - {"index.html", "blog/index.html"}] * 2
    assert own == {page: page for page in pages}
    for name, found in listed.items():
        assert found == pages, name


def test_ssss_build_accepts_directories_named_like_pages():
    run_ssss("--scaffold")
    set_blog_url("/news.html")
    os.makedirs("site/source/old.html")
    with open("site/source/old.html/page.md", "w", encoding="utf-8") as f:
        f.write("# Page\n")
    for flags in ((), ("--agent-ready",)):
        output, returncode = run_ssss(*flags)
        assert returncode == 0, output
        with open("site/build/sitemap.xml", "r", encoding="utf-8") as f:
            found = set(re.findall("<loc>http://localhost:8000(.*?)</loc>", f.read()))
        assert found == {"/index.html", "/news.html/index.html", "/news.html/first-post.html", "/old.html/page.html"}

    unlink("ssss.yml")
    make_empty("site", True)


def set_blog_url(url):
    with open("ssss.yml", "r", encoding="utf-8") as f:
        config = f.read()
    with open("ssss.yml", "w", encoding="utf-8") as f:
        f.write(config.replace("blog_url: /blog", "blog_url: " + url))


def test_ssss_build_publishes_the_blog_under_its_url():
    run_ssss("--scaffold")
    set_blog_url("/articles")

    output, returncode = run_ssss()

    built = {}
    for path in ("index.html", "articles/index.html", "articles/first-post.html", "sitemap.xml", "rss.xml"):
        with open("site/build/" + path, "r", encoding="utf-8") as f:
            built[path] = f.read()
    old_directory_built = os.path.exists("site/build/blog")

    unlink("ssss.yml")
    make_empty("site", True)

    assert returncode == 0
    assert not old_directory_built
    assert '<a href="/articles">Blog</a>' in built["index.html"]
    assert '<a href="/articles/first-post.html">Hello, World!</a>' in built["articles/index.html"]
    assert '<link rel="canonical" href="http://localhost:8000/articles">' in built["articles/index.html"]
    assert '<a href="/articles">← Back to blog</a>' in built["articles/first-post.html"]
    assert "<loc>http://localhost:8000/articles/index.html</loc>" in built["sitemap.xml"]
    assert "<changefreq>weekly</changefreq>" in built["sitemap.xml"]
    assert "<title>Hello, World!</title>" in built["rss.xml"]
    assert all('"/blog' not in html for html in built.values())


def test_ssss_build_without_blog_url_uses_the_default():
    run_ssss("--scaffold")
    set_blog_url("")

    output, returncode = run_ssss()
    built = os.path.exists("site/build/blog/first-post.html")

    unlink("ssss.yml")
    make_empty("site", True)

    assert returncode == 0
    assert built


def test_ssss_build_refuses_an_unusable_blog_url():
    run_ssss("--scaffold")

    set_blog_url("https://example.com/blog")
    not_a_path = run_ssss()

    unlink("ssss.yml")
    run_ssss("--init")
    os.makedirs("site/source/docs")
    set_blog_url("/docs")
    taken = run_ssss()

    unlink("ssss.yml")
    make_empty("site", True)

    assert not_a_path == ("blog_url must be a path like /blog: https://example.com/blog\n", 1)
    assert taken[1] == 1
    assert "blog_url /docs is taken by the source directory" in taken[0]


def test_ssss_build_accepts_any_frontmatter_key():
    run_ssss("--scaffold")

    with open("site/source/index.md", "w", encoding="utf-8") as f:
        f.write("Title: Home\nSite: mine\nData: yours\n\n# {{ site }} and {{ data }}\n")

    output, returncode = run_ssss()

    with open("site/build/index.html", "r", encoding="utf-8") as f:
        html = f.read()

    unlink("ssss.yml")
    make_empty("site", True)

    assert returncode == 0
    assert "<h1>mine and yours</h1>" in html


def test_ssss_build_reads_and_writes_in_the_configured_encoding():
    run_ssss("--scaffold")

    with open("ssss.yml", "a", encoding="utf-8") as f:
        f.write("encoding: latin-1\n")
    with open("site/source/blog/page.md", "w", encoding="latin-1") as f:
        f.write("Title: Räksmörgås\nDescription: Smörgås\n\n# Å i {{ title }}\n")
    with open("site/source/llms.txt.j2", "w", encoding="latin-1") as f:
        f.write("Översikt{% for page in pages %} {{ page.title }}{% endfor %}\n")

    output, returncode = run_ssss()

    built = {}
    for name, encoding in (("blog/page.html", "latin-1"), ("blog/index.html", "latin-1"),
                           ("llms.txt", "utf-8"), ("rss.xml", "utf-8")):
        with open("site/build/" + name, "rb") as f:
            built[name] = f.read().decode(encoding)

    unlink("ssss.yml")
    make_empty("site", True)

    assert returncode == 0, output
    assert "<h1>Å i Räksmörgås</h1>" in built["blog/page.html"]
    assert "Räksmörgås" in built["blog/index.html"]
    assert "Översikt" in built["llms.txt"]
    assert "Räksmörgås" in built["llms.txt"]
    assert "Smörgås" in built["rss.xml"]


def test_ssss_build_follows_links_unless_configured_not_to():
    run_ssss("--scaffold")

    os.makedirs("site/linked")
    with open("site/linked/page.md", "w", encoding="utf-8") as f:
        f.write("# Linked\n")
    os.symlink("../linked", "site/source/link")

    run_ssss()
    followed = os.path.exists("site/build/link/page.html")

    with open("ssss.yml", "a", encoding="utf-8") as f:
        f.write("followlinks: false\n")
    output, returncode = run_ssss()
    followed_when_off = os.path.exists("site/build/link/page.html")

    unlink("site/source/link")
    unlink("ssss.yml")
    make_empty("site", True)

    assert returncode == 0
    assert followed
    assert not followed_when_off

def build_scaffold(config="", pages=None):
    """Scaffold a site, add to its ``site`` settings and pages, build it and return the built html by name."""
    run_ssss("--scaffold")
    with open("ssss.yml", "r", encoding="utf-8") as f:
        settings = yaml.safe_load(f)
    settings["site"].update(yaml.safe_load(config) or {})
    with open("ssss.yml", "w", encoding="utf-8") as f:
        yaml.dump(settings, f)
    for name, content in (pages or {}).items():
        with open("site/source/" + name + ".md", "w", encoding="utf-8") as f:
            f.write(content)

    output, returncode = run_ssss()

    built = {}
    for name in ("index", "blog/first-post", *(pages or {})):
        with open("site/build/" + name + ".html", "r", encoding="utf-8") as f:
            built[name] = f.read()

    unlink("ssss.yml")
    make_empty("site", True)

    assert returncode == 0, output
    return built


def test_ssss_scaffold_asks_for_a_large_preview_only_with_an_image():
    built = build_scaffold(pages={"pic": "Title: Pic\nImage: /static/a.png\n\n# Pic\n"})

    assert '<meta name="twitter:card" content="summary">' in built["index"]
    assert '<meta name="twitter:card" content="summary_large_image">' in built["pic"]


def test_ssss_scaffold_writes_full_addresses():
    built = build_scaffold("url: https://example.com/", {
        "relative": "Title: A\nImage: static/a.png\n\n# A\n",
        "absolute": "Title: B\nImage: /static/b.png\n\n# B\n",
        "remote": "Title: C\nImage: //cdn.example.com/c.png\n\n# C\n",
    })

    for name, image in (("relative", "https://example.com/static/a.png"), ("absolute", "https://example.com/static/b.png"),
                        ("remote", "https://cdn.example.com/c.png")):
        assert '<meta property="og:image" content="' + image + '">' in built[name]
        assert '<meta property="og:url" content="https://example.com/' + name + '.html">' in built[name]
        assert '<link rel="canonical" href="https://example.com/' + name + '.html">' in built[name]
    assert "example.com//" not in "".join(built.values())


def test_ssss_scaffold_keeps_the_size_of_the_sites_image_off_other_images():
    built = build_scaffold("{image: /static/site.png, image_width: 1200, image_height: 630}", {
        "own": "Title: Own\nImage: /static/own.png\n\n# Own\n",
        "sized": "Title: Sized\nImage: /static/own.png\nImage_width: 800\nImage_height: 630\n\n# Sized\n",
    })

    assert '<meta property="og:image:width" content="1200">' in built["index"]
    assert "og:image:width" not in built["own"]
    assert '<meta property="og:image:width" content="800">' in built["sized"]
    assert '<meta property="og:image:height" content="630">' in built["sized"]


def test_ssss_scaffold_tells_when_an_article_was_published():
    built = build_scaffold(pages={
        "blog/named": "Title: Named\nDate: July 9, 2026\n\n# Named\n",
        "blog/undated": "Title: Undated\nDate: some day\n\n# Undated\n",
    })

    assert '<meta property="article:published_time" content="2026-07-09">' in built["blog/named"]
    assert '<meta property="article:published_time" content="' + date.today().isoformat() + '">' in built["blog/first-post"]
    assert "article:published_time" not in built["blog/undated"]
    assert "article:published_time" not in built["index"]


def test_ssss_scaffold_page_title_ends_with_the_site():
    built = build_scaffold()

    assert "<title>Site Name</title>" in built["index"]
    assert "<title>Hello, World! — Site Name</title>" in built["blog/first-post"]


def test_ssss_scaffold_links_the_icons_the_site_has():
    without = build_scaffold()["index"]
    index = build_scaffold("{icon: /static/icon.svg, touch_icon: /static/icon.png}")["index"]
    sized = build_scaffold("{icon: /static/icon.png, icon_sizes: 32x32}")["index"]

    assert "icon" not in without
    assert '<link rel="icon" href="/static/icon.svg">' in index
    assert '<link rel="icon" sizes="32x32" href="/static/icon.png">' in sized
    assert '<link rel="apple-touch-icon" href="/static/icon.png">' in index
