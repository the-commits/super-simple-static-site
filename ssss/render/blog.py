# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2023-2026 Magnus Åberg (The Commits) <himself@magnusaberg.me>

from functools import cached_property

from ssss.common.application.variables import application_default_blog_directory
from ssss.render.topics import posts_by_topic, same_topic, topic_titles, topics_of
from ssss.render.value import Url


class Blog:
    def __init__(self, list_posts, has_a_blog, route):
        super().__init__()
        self.__list_posts = list_posts
        self.__has_a_blog = has_a_blog
        self.__route = route
        self.__posts = {}

    def posts(self, directory, topic=None):
        if directory not in self.__posts:
            posts = self.__list_posts(directory)
            self.__posts[directory] = posts, posts_by_topic(posts)
        posts, by_topic = self.__posts[directory]
        chosen = posts if topic is None else by_topic.get(same_topic(topic), [])
        return [dict(post) for post in chosen]

    @cached_property
    def topics(self):
        return topics_of(self.__own_posts, lambda source: self.__route.page_url(self.__route.published(source)))

    @cached_property
    def helpers(self):
        return {"posts": self.posts, "all_topics": lambda: self.topics}

    def topics_of_page(self, name):
        post = self.__post_at.get(Url(self.__route.published(name)).value(), {})
        return [self.__topic_called[same_topic(title)] for title in topic_titles(post.get("topics"))]

    def spelled(self, titles):
        return [self.__topic_called.get(same_topic(title), {"title": title})["title"] for title in topic_titles(titles)]

    @cached_property
    def __own_posts(self):
        return self.posts(application_default_blog_directory()) if self.__has_a_blog else []

    @cached_property
    def __post_at(self):
        return {post["url"]: post for post in self.__own_posts}

    @cached_property
    def __topic_called(self):
        return {same_topic(topic["title"]): topic for topic in self.topics}
