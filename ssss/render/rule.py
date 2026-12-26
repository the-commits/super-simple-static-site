# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""The rules: what becomes of a Markdown page, the page of a topic, a binary file, and any other file."""

from pathlib import Path

from ssss.common.application.variables import application_default_template_path
from ssss.common.md import front_matter, iso_moment, meta_of, read_text, title_from_name, without_front_matter
from ssss.render.breadcrumbs import breadcrumbs
from ssss.render.contract import Rule
from ssss.render.heading import heading_apart, heading_text
from ssss.render.page import find_template, markdown_text
from ssss.render.specification import Binary, Matching
from ssss.render.value import MarkdownName, MarkdownUrl, Name, OutputName


ALWAYS_FROM_SSSS = ("site", "content", "page_url", "breadcrumbs", "markdown_url")
FUNCTIONS_OF_SSSS = ("posts", "all_topics")
VALUES_IN_TEMPLATES = (
    "author", "blog_url", "charset", "content_without_heading", "date", "description", "email", "fediverse", "image",
    "image_alt", "image_height", "image_width", "language", "locale", "me", "no_feed", "no_llm", "no_sitemap", "page_heading",
    "page_heading_id", "page_topics", "pages", "title", "topic", "twitter", "updated", "url")


class _PageRule(Rule):
    """What all pages made of Markdown have in common: they become HTML in a layout, and can get a Markdown copy.

    A subclass must have ``meta``, and also ``text``, which takes the site and the source file and gives the whole page as
    Markdown, with its tags filled in.
    """

    def output(self, published):
        """Find which file the page is written to.

        Args:
            published: The path where the source file is published.

        Returns:
            The same path with ``.html``, as an ``OutputName``.
        """
        return OutputName(published)

    def render(self, site, name):
        """Put the page in its layout and write it, and write its Markdown copy if the site is agent-ready.

        The layout gets the front matter, the settings of the site, and what ssss offers, such as ``posts``. If a name is used
        twice, the front matter wins, and then the settings, so that a new name in ssss doesn't change a site that already uses
        it. ``content``, ``page_url`` and ``breadcrumbs`` are always those of ssss, and so is ``markdown_url`` when a copy is
        written.

        Args:
            site: The ``Site``.
            name: The source file.

        Raises:
            ValueError: If ``breadcrumbs`` is something else than yes or no.
            OSError: If a file can't be read or written. Errors in the page or its layout come as Jinja raises them.
        """
        published = site.route.published(name)
        trail = site.steps.run("breadcrumbs", name, lambda: breadcrumbs(site, name, site.meta(name)))
        converted = site.converter.convert(name, lambda: self.text(site, name))
        needed = {"content": converted.html, "page_url": site.route.page_url(published), "breadcrumbs": trail}
        page = site.steps.run("layout", name, lambda: site.meta(name) | needed)
        _refuse_missing(needed, page)
        parts = heading_apart(page, can_have_id=bool(site.extensions))
        offered = site.blog.helpers | parts | {"page_topics": site.blog.topics_of_page(name)}
        context = _without(site.variables, offered) | page
        is_shown = site.built.get(self.output(published).value()) == name
        if site.agent_ready and is_shown and not self.__is_taken(MarkdownName(published), site, name):
            context["markdown_url"] = MarkdownUrl(published).value()
            copy = _described(published, context, site) + "\n" + without_front_matter(converted.markdown)
            site.output.write_copy(MarkdownName(published), copy)
        site.write(self.output(published), site.get_template(find_template(site, name)), context)

    def __is_taken(self, copy, site, name):
        """Tell if the site has a file of its own where the Markdown copy would be. That file is kept.

        Args:
            copy: The path of the copy, as a ``MarkdownName``.
            site: The ``Site``.
            name: The source file of the page.

        Returns:
            True if another file is published there as it is. A Markdown page isn't, since it becomes HTML.
        """
        source = site.sources.get(copy.value(), name)
        return source != name and not site.is_page(source)


class MarkdownRule(Matching, _PageRule):
    """The rule for Markdown pages. It is made with the setting ``data``, the pattern that their names match."""

    def meta(self, site, name):
        """Read the front matter of a page, and fill in its automatic dates.

        Args:
            site: The ``Site``.
            name: The source file.

        Returns:
            The front matter, with keys in lower case. A date that a hook has changed is as the hook wants it.

        Raises:
            UnicodeError: If the file has another encoding than the site.
        """
        shown = site.steps.run("meta", name, lambda: site.reader.front_matter(name))
        said = site.reader.front_matter_in_file(name) if site.steps.changes("read", "meta") else shown
        return site.dates.dated(name, said, lambda: read_text(site.path(name), site.encoding), shown)

    def text(self, site, name):
        """Read a page and fill in its tags.

        Args:
            site: The ``Site``.
            name: The source file.

        Returns:
            The whole page as Markdown, with its front matter.

        Raises:
            UnicodeError: If the file has another encoding than the site. Errors in the tags come as Jinja raises them.
        """
        return markdown_text(site.reader.text(name), site.meta(name), site.variables, _own_helpers(site), site.filters)


class TopicRule(_PageRule):
    """The rule for the pages of topics, which have no source file. Their text comes from a template.

    ``Site`` knows which pages these are, so the rule can't be asked with ``is_satisfied_by``.
    """

    def __init__(self):
        """Start without any texts."""
        super().__init__()
        self.__texts = {}

    def meta(self, site, name):
        """Read the front matter in the text of a topic's page.

        Args:
            site: The ``Site``.
            name: The name that the source file would have.

        Returns:
            The front matter, with keys in lower case. It gets no automatic dates.
        """
        return site.steps.run("meta", name, lambda: meta_of(self.text(site, name)))

    def text(self, site, name):
        """Write the text of a topic's page, with ``topic.md``, or that of the list of topics, with ``topics.md``.

        It is made once, since both the front matter and the page need it.

        Args:
            site: The ``Site``.
            name: The name that the source file would have.

        Returns:
            The whole page as Markdown, with its front matter.
        """
        if name not in self.__texts:
            topic = site.generated[name]
            template = site.get_template(application_default_template_path() + ("topic.md" if topic else "topics.md"))
            self.__texts[name] = template.render(_own_helpers(site) | {"topic": topic})
        return self.__texts[name]


def _own_helpers(site) -> dict:
    """Find the functions of ssss that win over the front matter and the settings in the text of a page.

    A page may say ``Posts: 5`` and list its posts too. Functions of plugins never win in this way, so a new one can't break a
    page that already uses the name.

    Args:
        site: The ``Site``.

    Returns:
        The functions, by name. One that a plugin has replaced is left out.
    """
    return _without(site.functions, site.blog.helpers)


def _refuse_missing(needed, page):
    """Stop if a hook has taken away something that every layout can count on, or made something else of it.

    Args:
        needed: What must be there, by name.
        page: What the layout gets.

    Raises:
        ValueError: If something is missing, or is of another type.
    """
    for name, value in needed.items():
        if not isinstance(page.get(name), type(value)):
            raise ValueError("a hook for layout must keep " + name + ", as " + type(value).__name__)


def _without(taken, offered) -> dict:
    """Leave out the names that are already used.

    Args:
        taken: What has the names already.
        offered: The values to choose from, by name.

    Returns:
        The values whose names aren't in ``taken``.

    Example:
        >>> _without({"posts": "mine"}, {"posts": 1, "all_topics": 2})
        {'all_topics': 2}
    """
    return {name: value for name, value in offered.items() if name not in taken}


def _described(name, page, site) -> str:
    """Write the front matter of a Markdown copy.

    One who reads only the copy learns from it what the page is, and where it comes from.

    Args:
        name: The path where the source file is published.
        page: What the layout gets. ``content`` and ``page_url`` must be there.
        site: The ``Site``.

    Returns:
        The title, description, dates and full address. What is empty is left out. Without a title, the first heading is used,
        or else the name of the file. A page that says nothing about its description gets that of the site.
    """
    return front_matter({
        "title": page.get("title") or heading_text(page["content"], bool(site.extensions)) or title_from_name(Path(name).stem),
        "description": page.get("description", site.variables.get("description")),
        "date": iso_moment(page.get("date")),
        "updated": iso_moment(page.get("updated")),
        "url": site.variables["url"].rstrip("/") + page["page_url"],
    }, site.encoding)


class _KeptRule(Rule):
    """What all files that aren't pages have in common: they keep their names, and have no front matter."""

    def output(self, published):
        """Find which file it is written to.

        Args:
            published: The path where the source file is published.

        Returns:
            The same path, as a ``Name``.
        """
        return Name(published)

    def meta(self, site, name):
        """Say that the file has no front matter.

        Args:
            site: The ``Site``. It isn't used.
            name: The source file. It isn't used.

        Returns:
            An empty dict.
        """
        return {}


class CopyRule(Binary, _KeptRule):
    """The rule for binary files, such as images. They are copied as they are."""

    def render(self, site, name):
        """Copy the file to where it is published.

        Args:
            site: The ``Site``.
            name: The source file.

        Raises:
            OSError: If the file can't be read or written.
        """
        site.steps.run("copy", name, lambda: site.output.copy(site.path(name), self.output(site.route.published(name))))


class PlainRule(_KeptRule):
    """The rule for every other file, such as stylesheets and HTML. Each is a template of its own, without a layout."""

    def is_satisfied_by(self, name):
        """Accept any file. That is why this rule must come last.

        Args:
            name: The source file.

        Returns:
            True.
        """
        return True

    def render(self, site, name):
        """Fill in the tags in the file and write it.

        It gets the settings of the site, and what ssss offers under names that the settings don't use. It has no breadcrumbs.

        Args:
            site: The ``Site``.
            name: The source file.

        Raises:
            UnicodeError: If the file has another encoding than the site. Errors in the tags come as Jinja raises them.
        """
        context = _without(site.variables, site.blog.helpers) | {"breadcrumbs": []}
        site.write(self.output(site.route.published(name)), site.get_template(name), context)
