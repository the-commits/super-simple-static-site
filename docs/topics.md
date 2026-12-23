# Topics

Write what a post is about in its front matter, with commas between:

```markdown
Title: My post
Date: 2026-07-29
Topics: Rust, The web
```

ssss then builds a page for each topic, with its posts, newest first, and a page that lists all topics:

- `/blog/topics/rust.html`
- `/blog/topics/the-web.html`
- `/blog/topics/index.html`

A post links to its topics under the date, and the blog links to the list. The pages are in the sitemap and `llms.txt`, and
have [breadcrumbs](breadcrumbs.md) and [Markdown copies](agent-ready.md) when the site has those. Topics are categories in
the feed. Nothing is built when no post has a topic. Topics belong to the posts directly in `site/source/blog/`.
With `clean_urls`, don't call a post `topics.md`: it would get the address of the list.

## Names

- `rust` and `Rust` are the same topic. The newest post decides how it is spelled.
- `C++`, `C#` and `Åäö` work. In the address, letters are lower case, and spaces and characters that can't be in a file
  name become `-`.
- When two topics get the same address, such as `A/B` and `A B`, ssss stops and says which ones.

## A page of your own

A file such as `site/source/blog/topics/rust.md` is used instead of the generated page, for example to add an
introduction. `posts()` can list one topic:

```markdown
Title: Rust

# Rust

Everything I know about it.

{% for post in posts("blog", topic="Rust") -%}
- [{{ post.title | markdown_escape }}]({{ post.url }})
{% endfor %}
```

To change all of them, for example to translate the word *Topics*, [customize](templates.md) `topic.md` and `topics.md`, which
hold the text, and `blog.j2`, which has the link to the list. `blog/topics.j2` is the layout.

## In templates

| Name | What it is |
|---|---|
| `page_topics` | The topics of the post, each with `title`, `url` and `count` |
| `all_topics()` | All topics, by name. Also works in Markdown |

A site with a `blog.j2` of its own shows the topics of a post with:

```html
{% for topic in page_topics %}<a rel="tag" href="{{ topic.url }}">{{ topic.title | e }}</a>{% endfor %}
```

With an `rss.xml.j2` of its own, `post.topics` has the names.
