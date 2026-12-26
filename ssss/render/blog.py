# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

"""The blog as templates see it: ``posts()``, ``all_topics()``, and the topics of a page."""

from functools import cached_property

from ssss.common.application.variables import application_default_blog_directory
from ssss.render.topics import posts_by_topic, same_topic, topic_titles, topics_of
from ssss.render.value import Url


class Blog:
    """Lists the posts of a site, and knows their topics.

    A directory is read once, the first time that someone asks for it. Topics are only for the posts of the blog itself, not
    for pages in other directories.
    """

    def __init__(self, list_posts, has_a_blog, route, steps):
        """Prepare the blog. Nothing is read yet.

        Args:
            list_posts: A function that takes a directory and gives its posts, newest first.
            has_a_blog: Whether the source has a directory for the blog. If not, there are no topics.
            route: The ``Route`` that gives the pages of the topics their addresses.
            steps: The ``Steps`` of the build.
        """
        super().__init__()
        self.__list_posts = list_posts
        self.__has_a_blog = has_a_blog
        self.__route = route
        self.__steps = steps
        self.__posts = {}

    def posts(self, directory, topic=None):
        """List the posts in a directory. Templates call it as ``posts("blog")``.

        Args:
            directory: The directory, counted from the source. Its subdirectories aren't searched.
            topic: Only the posts with this topic, however it is spelled. ``None`` gives all posts.

        Returns:
            The posts, newest first and those without a date last. Empty if no post has the topic. Each post is a copy, so a
            template that changes one doesn't change it for the others.

        Raises:
            FileNotFoundError: If there is no such directory.
            ValueError: If the directory is outside the source.
        """
        if directory not in self.__posts:
            posts = self.__steps.run("posts", str(directory), lambda: self.__list_posts(directory))
            self.__posts[directory] = posts, posts_by_topic(posts)
        posts, by_topic = self.__posts[directory]
        chosen = posts if topic is None else by_topic.get(same_topic(topic), [])
        return [dict(post) for post in chosen]

    @cached_property
    def topics(self):
        """List the topics of the blog. Templates call it as ``all_topics()``.

        Returns:
            A dict with ``title``, ``count`` and ``url`` for each topic, sorted by name. Empty without a blog or topics.
        """
        return self.__steps.run("topics", "", lambda: topics_of(
            self.__own_posts, lambda source: self.__route.page_url(self.__route.published(source))))

    @cached_property
    def helpers(self):
        """Collect the functions that templates and Markdown pages can call.

        Returns:
            ``posts`` and ``all_topics``, by name.
        """
        return {"posts": self.posts, "all_topics": lambda: self.topics}

    def topics_of_page(self, name):
        """Find the topics of a post, with the spelling and address of their pages.

        Args:
            name: The source file.

        Returns:
            The same dicts as in ``topics``, in the order of the post. Empty for a page that isn't a post in the blog, even if
            its front matter has topics.
        """
        post = self.__post_at.get(Url(self.__route.published(name)).value(), {})
        return [self.__topic_called[same_topic(title)] for title in topic_titles(post.get("topics"))]

    def spelled(self, titles):
        """Spell topics as the blog does, so that one topic looks the same everywhere.

        Args:
            titles: What the front matter says: a text with commas, a list of such texts, or ``None``.

        Returns:
            The titles. A topic that no post has keeps its own spelling.
        """
        return [self.__topic_called.get(same_topic(title), {"title": title})["title"] for title in topic_titles(titles)]

    @cached_property
    def __own_posts(self):
        """List the posts of the blog itself, the only ones that give topics.

        Returns:
            The posts, newest first. Empty without a blog.
        """
        return self.posts(application_default_blog_directory()) if self.__has_a_blog else []

    @cached_property
    def __post_at(self):
        """Find a post by its address.

        Returns:
            The posts by ``url``, the address that ends with ``.html``.
        """
        return {post["url"]: post for post in self.__own_posts}

    @cached_property
    def __topic_called(self):
        """Find a topic by its name.

        Returns:
            The topics by what ``same_topic`` makes of their titles.
        """
        return {same_topic(topic["title"]): topic for topic in self.topics}
