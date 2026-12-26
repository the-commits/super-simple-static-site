# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""A whole site: which files it has, which rule each of them follows, and the rendering of them all."""

import logging
import os
from functools import cached_property

from ssss.common.application.variables import application_default_blog_directory, shared_static_files
from ssss.common.fs.kept import KeptFiles, directory_for_kept_files
from ssss.common.md import DescribedImages
from ssss.common.steps import Steps
from ssss.render.blog import Blog
from ssss.render.cache import read_again
from ssss.render.dates import AutomaticDates
from ssss.render.engine import errors_that_name
from ssss.render.images import NAME_OF_A_COPY, ImageFiles, SmallerCopies
from ssss.render.links import is_linked, stylesheets_linked_from_build
from ssss.render.listing import posts
from ssss.render.output import Output
from ssss.render.pages import Converter, PageReader
from ssss.render.rule import CopyRule, MarkdownRule, PlainRule, TopicRule
from ssss.render.sources import names_outside
from ssss.render.specification import Visible
from ssss.render.topics import pages_of, same_topic
from ssss.render.value import Name, OutputName

logger = logging.getLogger(__name__)


class Site:
    """Knows the source files of a site, and renders them.

    What is read is kept, so each file is described once, and lists, pages and special files say the same. Therefore the source
    must not change while a site is in use.

    A page has several names. ``names`` has the paths in the source, ``sources`` finds a source file by where it is published,
    and ``built`` finds it by the file that is built from it.

    Attributes:
        searchpath: The source directory.
        encoding: The encoding of the source files and of the built site.
        variables: The settings that templates can use, by name.
        route: The ``Route`` that decides where pages are published.
        agent_ready: Whether pages get Markdown copies.
        dates: The ``AutomaticDates``, which also knows the dates that are new.
        steps: The ``Steps`` that the build is run in.
        reader: The ``PageReader`` of the source files.
        converter: The ``Converter`` from Markdown to HTML.
        output: The ``Output`` that files are written with.
        blog: The ``Blog``, with posts and topics.
        functions: The functions of plugins, by name. They are in ``variables`` too, unless the settings have the name.
        filters: The filters of plugins, by name.
        extensions: The extensions to Markdown that plugins have added.
    """

    def __init__(self, config, engine, dates=None, remember=read_again):
        """Prepare a site. No page is read yet.

        Args:
            config: The settings: ``searchpath``, ``outpath``, ``encoding``, ``env_globals``, ``route``, ``rules``,
                ``agent_ready`` and ``not_sources``. It can have ``steps``, ``images``, and what plugins offer: ``functions``,
                ``filters``, ``markdown`` with ``in_markdown``, and ``lent``. The rules are asked in their order, and before
                the ones for binary and other files.
            engine: The ``Engine`` that finds the source files and reads the templates.
            dates: The ``AutomaticDates``. Without it, only a page that says ``yes`` gets dates.
            remember: A function that is used as ``FileCache.of_file``. Give the one from a cache if several sites are made of
                the same source, one after the other, with the same encoding.
        """
        self.searchpath = config["searchpath"]
        self.encoding = config["encoding"]
        self.variables = config["env_globals"]
        self.route = config["route"]
        self.agent_ready = config["agent_ready"]
        self.dates = dates or AutomaticDates()
        self.steps = config.get("steps") or Steps()
        self.reader = PageReader(self.searchpath, self.encoding, self.steps, remember)
        self.functions = config.get("functions", {})
        self.filters = config.get("filters", {})
        self.extensions = config.get("markdown", ())
        self.output = Output(config["outpath"], self.encoding, self.steps)
        images = self.__describe_images(**config["images"]) if config.get("images") else None
        self.converter = Converter(self.reader, self.extensions, config.get("in_markdown"), images)
        has_a_blog = os.path.isdir(self.path(application_default_blog_directory()))
        self.blog = Blog(self.__list_posts, has_a_blog, self.route, self.steps)
        config.get("lent", {}).update(self.blog.helpers | {"source": self.searchpath})
        self.__meta = {}
        self.__places_without_sources = config["not_sources"]
        self.__rules = [*config["rules"], CopyRule(self.searchpath, self.encoding), PlainRule()]
        self.__topic_rule = TopicRule()
        self.__engine = engine

    def __describe_images(self, lazy, sizes) -> DescribedImages:
        """Prepare to tell browsers about the images in pages.

        Args:
            lazy: Whether browsers are to wait with images that aren't seen yet.
            sizes: The widths of the smaller copies. Empty for no copies.

        Returns:
            The extension to Markdown that does it.
        """
        kept = KeptFiles(directory_for_kept_files() / "images", NAME_OF_A_COPY)
        copies = SmallerCopies(sizes, kept, self.path, self.output, self.steps)
        files = ImageFiles(self.route, lambda built: self.__built_from_files.get(built), self.reader, copies.make)
        return DescribedImages(files, lazy)

    @cached_property
    def names(self):
        """List the files of the source, also drafts, templates and hidden files.

        Returns:
            The paths, counted from the source. The output, the settings, the older file with dates and older builds aren't
            part of the source, even if they are in the same directory.
        """
        return names_outside(self.__engine.names(), self.searchpath, self.__places_without_sources)

    @cached_property
    def sources(self):
        """Find source files by where they are published.

        Returns:
            The source file for each published path, with the pages of topics too. Drafts and hidden files aren't published.
        """
        return {self.route.published(name): name for name in self.__visible()}

    @cached_property
    def built(self):
        """Find source files by what is built from them.

        Returns:
            The source file for each path in the built site, with the pages of topics too. If two files become the same, it is
            the last one, which is also the one that is written last.
        """
        return {_page(self, name): name for name in self.generated} | self.__built_from_files

    @cached_property
    def __built_from_files(self):
        """Find source files by what is built from them, without the pages of topics.

        It doesn't ask for the topics, because finding those needs the posts, and the posts need this.

        Returns:
            The source file for each path in the built site.
        """
        return {self.__file_rule(name).output(self.route.published(name)).value(): name for name in self.__visible_files()}

    @cached_property
    def generated(self):
        """Decide which pages of topics to make. A page that the site has itself is used instead.

        Returns:
            The topic for each page, by the name that its source file would have. The list of topics has ``None``.

        Raises:
            ValueError: If two topics get the same address.
        """
        pages = pages_of(self.blog.topics)
        generated = {name: topic for name, topic in pages.items() if _page(self, name) not in self.__built_from_files}
        self.__warn_about_names_that_almost_match(generated)
        return generated

    def __warn_about_names_that_almost_match(self, generated):
        """Warn about a file that seems to be meant as the page of a topic, but is spelled in another way, such as ``Rust.md``.

        Args:
            generated: The pages of topics that will be made.
        """
        own = {same_topic(built): name for built, name in self.__built_from_files.items()}
        for name in generated:
            almost = own.get(same_topic(_page(self, name)))
            if almost:
                logger.warning("%s is not the page of a topic. Call it %s if it should be", almost, name)

    def __list_posts(self, directory):
        """List the posts in a directory, for the blog.

        Args:
            directory: The directory, counted from the source.

        Returns:
            The posts, newest first.

        Raises:
            FileNotFoundError: If there is no such directory.
            ValueError: If the directory is outside the source.
        """
        return posts(self.searchpath, directory, route=self.route, encoding=self.encoding,
                     names=filter(self.__is_listed, self.names), describe=self.__meta_of_file,
                     heading_of=self.converter.heading_of)

    def __is_listed(self, name):
        """Tell if a file can be in a list of posts.

        Args:
            name: The source file.

        Returns:
            True if it is a Markdown page, and no other file takes its place in the built site.
        """
        return self.is_page(name) and self.__built_from_files.get(_page(self, name), name) == name

    def is_page(self, name):
        """Tell if a name is that of a Markdown page.

        Args:
            name: The source file.

        Returns:
            True if it matches the setting ``data``. The file doesn't have to exist.
        """
        return any(isinstance(rule, MarkdownRule) and rule.is_satisfied_by(name) for rule in self.__rules)

    def heading_of(self, name):
        """Find the first heading of a page, for one that has no title.

        Args:
            name: The source file.

        Returns:
            The heading as plain text. Empty if there is none, if the page has tags, if it is the page of a topic, or if it
            isn't a Markdown page. Also empty if the encoding of the site doesn't fit, see ``Converter.heading_of``.
        """
        has_a_heading = self.is_page(name) and name not in self.generated
        return self.converter.heading_of(name) if has_a_heading else ""

    def path(self, name):
        """Find the full path of a source file.

        Args:
            name: Its path, counted from the source.

        Returns:
            The full path.
        """
        return os.path.join(self.searchpath, name)

    def meta(self, name):
        """Read what a page says about itself.

        Args:
            name: The source file, or the name of a page in ``generated``.

        Returns:
            The front matter with keys in lower case, and with automatic dates. Empty for a file that isn't a page. The same
            dict is given every time, so don't change it.

        Raises:
            UnicodeError: If the file has another encoding than the site.
        """
        return self.__meta_from(self.__rule, name)

    def __meta_of_file(self, name):
        """Read what a page says about itself, for a list of posts.

        It doesn't ask whether the page is that of a topic, because the topics aren't known until the posts are listed.

        Args:
            name: The source file.

        Returns:
            The same as ``meta``.
        """
        return self.__meta_from(self.__file_rule, name)

    def __meta_from(self, rule_of, name):
        """Read the front matter of a page the first time, and remember it.

        Args:
            rule_of: The function that finds the rule of a file.
            name: The source file.

        Returns:
            The front matter.
        """
        if name not in self.__meta:
            self.__meta[name] = rule_of(name).meta(self, name)
        return self.__meta[name]

    def meta_of_built(self, built):
        """Read what a built page says about itself, for the sitemap, the feed and ``llms.txt``.

        Args:
            built: The path in the built site, such as ``blog/first.html``.

        Returns:
            The front matter, with ``topics`` as a list that is spelled as in the blog.

        Raises:
            KeyError: If the page isn't built from the source.
        """
        meta = self.meta(self.built[built])
        return meta | {"topics": self.blog.spelled(meta.get("topics"))}

    def render(self):
        """Write every page and file of the site, and the shared stylesheets that they link to.

        The output isn't emptied first.

        Raises:
            FileNotFoundError: If a template is missing.
            ValueError: If a page or a template has an error. The message says where.
            OSError: If a file can't be read or written.
        """
        for name in self.__visible():
            logger.info("Rendering %s...", name)
            self.__render(name)
            self.__warn_if_replaced(name)
        self.__write_shared_files_that_pages_link_to()

    def render_one(self, built) -> bool:
        """Write one page or file of the site, and nothing else but its Markdown copy.

        Args:
            built: Its path in the built site, such as ``blog/first.html``.

        Returns:
            True if it is written. False if the site has no such file, or if it is one of those that are made of the whole
            site, such as the feed. A shared stylesheet is written even if no page links to it.

        Raises:
            FileNotFoundError: If a template is missing. The other errors are also the same as those of ``render``.
        """
        if built in self.built:
            self.__render(self.built[built])
            return True
        if built in shared_static_files():
            self.__write_shared_file(built)
            return True
        return False

    def __render(self, name):
        """Write what becomes of one source file. Errors say in which file they are.

        Args:
            name: The source file, or the name of a page in ``generated``.
        """
        with errors_that_name(name):
            self.__rule(name).render(self, name)

    def __write_shared_file(self, name):
        """Write a shared stylesheet.

        Args:
            name: Its name, as in ``shared_static_files``.
        """
        self.write(Name(name), self.get_template(name), {})

    def get_template(self, name):
        """Read a file as a template.

        Args:
            name: Its path, counted from the source. If the source lacks it, the shared one is used.

        Returns:
            The template. The errors are those of ``Engine.get``.
        """
        return self.__engine.get(name)

    def write(self, name, template, context):
        """Fill in a template and write the result.

        Args:
            name: The path in the built site, as a ``Value``.
            template: The template.
            context: What the template can use besides the settings of the site, by name. It wins over the settings.

        Raises:
            OSError: If the file can't be written.
            UnicodeEncodeError: If the encoding of the site lacks a letter. Errors in the template come as Jinja raises them.
        """
        self.output.write(name, lambda: template.render(context))

    def __write_shared_files_that_pages_link_to(self):
        """Write the shared stylesheets that the built site links to and has no file of its own for.

        A site with its own templates may not use them, and then it doesn't get them.
        """
        links = stylesheets_linked_from_build(self.output.directory, self.encoding)
        for name in shared_static_files():
            if name not in self.sources and is_linked(name, links):
                self.__write_shared_file(name)

    def __warn_if_replaced(self, name):
        """Warn if two source files become the same file, since only one of them is seen.

        Args:
            name: The source file that was just rendered.
        """
        built = self.__rule(name).output(self.route.published(name)).value()
        used = self.built[built]
        if used != name:
            logger.warning("%s and %s both become %s: %s is used", name, used, built, used)

    def __visible(self):
        """List everything that is published.

        Returns:
            The source files, and then the pages of topics.
        """
        return [*self.__visible_files(), *self.generated]

    def __visible_files(self):
        """List the source files that are published.

        Returns:
            The files that aren't drafts, templates or hidden. They can only be gone through once.
        """
        return filter(Visible().is_satisfied_by, self.names)

    def __rule(self, name):
        """Find the rule of a page or a file.

        Args:
            name: The source file, or the name of a page in ``generated``.

        Returns:
            The rule.
        """
        return self.__topic_rule if name in self.generated else self.__file_rule(name)

    def __file_rule(self, name):
        """Find the rule of a source file.

        Args:
            name: The source file.

        Returns:
            The first rule that is satisfied by it. There is always one, since the last rule takes any file.
        """
        return next(rule for rule in self.__rules if rule.is_satisfied_by(name))


def _page(site, name) -> str:
    """Find where a page is built, if it is a page.

    Args:
        site: The ``Site``.
        name: The source file.

    Returns:
        The path in the built site, with ``.html``.
    """
    return OutputName(site.route.published(name)).value()
