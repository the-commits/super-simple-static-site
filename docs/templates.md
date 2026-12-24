# Templates

A new site has no templates of its own. They come from ssss, so a new version of ssss also brings new features to the
site. **A file of the same name in the site is used instead**, so you only keep the files that you change.

## Change one

```bash
ssss --customize                # list the files
ssss --customize blog.j2        # copy one to site/source/_templates/blog.j2, and change it there
```

| File | What it is |
|---|---|
| `base.html` | The frame around every page: the `<head>`, and `<main>` |
| `default.j2` | The layout of a page |
| `blog.j2` | The layout of a post, and of the list of posts |
| `title.html` | The heading of every page |
| `post-meta.html` | The date and [topics](topics.md) of a post |
| `back.html` | The link from a post to the blog |
| `footer.html` | The author, and a link to the feed |
| `head.html` | Empty. For tags of your own at the end of every `<head>` |
| `breadcrumbs.html` | [Breadcrumbs](breadcrumbs.md) |
| `topic.md`, `topics.md`, `blog/topics.j2` | The pages of [topics](topics.md): their text, and their layout |
| `sitemap.xml.j2`, `rss.xml.j2`, `llms.txt.j2` | The files that are generated in every build |
| `static/css/blades.min.css` | [Blades CSS](https://github.com/open-sveti/blades) |
| `static/css/ssss.css` | The variables, what they set in Blades, and the parts above |
| `static/css/theme.css` | Yours from the start: colours and fonts |

Delete your file to get the one from ssss back. To change the heading of every page, for example, a `title.html` is
enough:

```html
{% if page_heading %}<h1 class="shout">{{ page_heading }}</h1>{% endif %}
```

A file can also build on the one it replaces, with `ssss/` first in the name, and change only a block of it. The rest then
follows new versions. This is `_templates/base.html`:

```html
{% extends "ssss/_templates/base.html" %}
{% block title %}{{ title | e }}{% endblock %}
```

A layout of your own can build on one from ssss. This is `_templates/__index.j2`, only for the start page:

```html
{% extends "_templates/base.html" %}
{% block content %}
<p>Welcome!</p>
{{ content }}
{% endblock %}
```

A layout has everything that is in the page's front matter and in `site`, and:

| Variable | What it is |
|---|---|
| `content` | The page as HTML |
| `page_heading` | The first heading of the page, as HTML, or its `Title`. Empty when the heading comes after other text, or is HTML with attributes |
| `content_without_heading` | The rest of the page |
| `posts("blog")` | The posts in a directory, newest first |
| `page_topics`, `all_topics()` | The [topics](topics.md) of the page, and of the blog |

`base.html` has the blocks `content`, `breadcrumbs`, `footer`, `main_class`, `stylesheets` and `head_end`.

## Dates

`Date` is when a page was published, and `Updated` when it was changed, with or without a time of day and an offset:

```markdown
Date: 2026-12-23 23:19+01:00
Updated: 2026-12-24
```

A post shows both. Lists have the latest day first, as it is written, and the latest time first within a day. `Updated` moves
nothing. It is also `lastmod` in the sitemap, where a time needs an offset; without one, only the day is written. Layouts,
Markdown and the generated files have these filters:

| Filter | `2026-12-23 23:19+01:00` | `2026-12-23` | `July 9, 2026` |
|---|---|---|---|
| `readable_date`, for text | `2026-12-23 23:19` | `2026-12-23` | `July 9, 2026` |
| `iso_moment`, for `datetime=""` and meta tags | `2026-12-23T23:19+01:00` | `2026-12-23` | `2026-07-09` |
| `iso_date`, only the day | `2026-12-23` | `2026-12-23` | `2026-07-09` |

A blog made before 3.7.0 has `{{ post.date }}` in its `blog/index.md`, which shows the date as it is written. Change it to
`{{ post.date | readable_date }}` when a post has a time.

## Colours, sizes and fonts

Change the variables in `static/css/theme.css`. They set the colours of Blades too, and work in light and dark:

| Variable | What it is |
|---|---|
| `--light-ink`, `--light-paper`, `--light-link` | Text, background and links in the light theme |
| `--light-muted`, `--light-border`, `--light-surface`, `--light-on-surface` | Less important text, thin lines, code blocks and the text in them |
| `--dark-ink` and so on | The same in the dark theme |
| `--accent-1`, `--on-accent` | Buttons, and the text on them |
| `--accent-2`, `--accent-3`, `--accent-4` | Bullets in posts, `----` lines, and the edge of quotes |
| `--font-body`, `--font-display`, `--font-code` | Text, headings and code |
| `--text-1` to `--text-4` | The sizes of headings, from `####` to `#` |
| `--space-1` to `--space-7` | Distances |
| `--bullet` | Bullets in posts, e.g. `"\2713  "` for check marks |
| `--longest-line` | How wide a post gets |

In rules of your own, use `--ink`, `--paper`, `--muted`, `--link`, `--border`, `--surface` and `--on-surface`. They follow
the theme. `theme.css` is loaded last, and the rules of ssss have selectors like `.post-meta` or `h1`, so the same selector
in `theme.css` wins.

## Which layout a page gets

1. Yours: the page's own (`__<stem>.j2`), then its directory's (`<directory>.j2`), then your `default.j2`.
2. Those from ssss, in the same order.

So a `default.j2` of your own is the layout of every page that has no other layout of yours, also of the blog. Customize
`blog.j2` too if you want to keep that one.

## Stylesheets

A stylesheet from ssss is written to the build when a page links to it. If the site has a file of the same name, that one
is built.

Text files are rendered through Jinja2, also CSS, SVG and JavaScript. Put `{% raw %}` and `{% endraw %}` around code that
contains `{{`, `{%` or `{#`.

## Sites made before 3.6.0

They have copies of all the templates, and keep using them. One thing changes for them too: the `page_url` of an `index.md`
ends with a slash, so the blog is `/blog/`, where it was `/blog`. A template that compares it, for example to mark the
current page in a menu, needs `page_url == "/docs/"`, or `page_url == blog_url | urlencode + "/"`.

To get the templates from ssss, delete the copies you haven't changed, all of them in `site/source/_templates/` and
`site/source/static/css/blades.min.css`. Then build, and look at the site.

- Keep `blog.j2` if you keep a `default.j2` of your own. Otherwise that becomes the layout of the blog too.
- A site made with `--scaffold --no-seo` also needs `seo: no` under `site:` in `ssss.yml`.
- A `sitemap.xml.j2` of your own should use `page.page_url`, the address that the pages name as their own.
- A `base.html` from before 3.6.0 doesn't know `--no-seo` and `seo: no`. Use the one from ssss if you want them.
