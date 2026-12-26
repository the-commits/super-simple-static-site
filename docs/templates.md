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
| `post-meta.html` | The [dates](dates.md) and [topics](topics.md) of a post |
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
{% include "_templates/title.html" %}
{{ content_without_heading }}
{% endblock %}
```

With `{{ content }}` instead of the last two lines, a page that has a `Title` but no `#` heading is shown without one.

A layout has everything that is in the page's front matter and in `site`, and:

| Variable | What it is |
|---|---|
| `content` | The page as HTML |
| `page_heading` | The first heading of the page, as HTML, or its `Title`. Empty when the heading comes after other text, or is HTML with attributes |
| `page_heading_id` | The `id` of the heading, if a [plugin](plugins.md) for Markdown gives headings one |
| `content_without_heading` | The rest of the page |
| `posts("blog")` | The posts in a directory, newest first |
| `page_topics`, `all_topics()` | The [topics](topics.md) of the page, and of the blog |

The nearest wins if a name is used twice: the front matter of the page, then `ssss.yml`, then [plugins](plugins.md), then ssss. There is one
exception, in the text of a page: `posts` and `all_topics` are always functions there, so that a page can say `Posts: 5` and still list its
posts. Write `{{ site.all_topics }}` for a setting of that name.

`base.html` has these blocks:

| Block | What it holds |
|---|---|
| `title`, `description` | The title in the browser's tab, and the description for search engines |
| `og_title`, `og_description` | The same for [social media](social-media.md) |
| `twitter_title`, `twitter_description` | The same for X |
| `stylesheets` | The links to the three stylesheets |
| `head_end` | `head.html`, last in the `<head>` |
| `main_class` | The class of `<main>`: `container` |
| `breadcrumbs` | The [breadcrumbs](breadcrumbs.md), above the content |
| `content` | The page |
| `footer` | `footer.html` |

A block changes only its own place. A new `title` doesn't change `og_title`, for example.

## Colours, sizes and fonts

Change the variables in `static/css/theme.css`. They set the colours of Blades too, and work in light and dark. The most common ones
are there from the start. Add the others beside them. What they are otherwise is said in `static/css/ssss.css`, in the built site:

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

For example, `__index.j2` is only for `index.md`, and `blog/__index.j2` only for `blog/index.md`. `blog.j2` is for all pages in `blog/`, with or
without a `Date`, and `docs/guide.j2` for those in `docs/guide/`.

So a `default.j2` of your own is the layout of every page that has no other layout of yours, also of the blog. Customize
`blog.j2` too if you want to keep that one.

## Stylesheets

A stylesheet from ssss is written to the build when a page links to it. If the site has a file of the same name, that one
is built.

Text files are rendered through Jinja2, also CSS, SVG and JavaScript. Put `{% raw %}` and `{% endraw %}` around code that
contains `{{`, `{%` or `{#`.

## Sites made before 3.6.0

They have copies of all the templates, and keep using them. These things change for them too:

- **Since 3.7.0, the feed only has posts**: the pages directly in `blog/`, and others with a `Date`. To have every page in it,
  as before, copy `rss.xml.j2` with `ssss --customize` and change `for post in posts` to `for post in pages`.
- **Since 3.6.0, the `page_url` of an `index.md` ends with a slash**, so the blog is `/blog/`, where it was `/blog`.
- **Since 3.4.1, the `page_url` of other pages ends with `.html`**, as the files do. It is the address in canonical links, the
  sitemap and the feed. With `clean_urls: true` in `ssss.yml` it is `/about`, as before.

A template that compares `page_url`, for example to mark the current page in a menu, needs `page_url == "/docs/"`,
`page_url == "/about.html"`, or `page_url == blog_url | urlencode + "/"`.

To get the templates from ssss, delete the copies you haven't changed, all of them in `site/source/_templates/` and
`site/source/static/css/blades.min.css`. Then build, and look at the site.

- Keep `blog.j2` if you keep a `default.j2` of your own. Otherwise that becomes the layout of the blog too.
- A site made with `--scaffold --no-seo` also needs `seo: no` under `site:` in `ssss.yml`.
- A `sitemap.xml.j2` of your own should use `page.page_url`, the address that the pages name as their own.
- A `base.html` from before 3.6.0 doesn't know `--no-seo` and `seo: no`. Use the one from ssss if you want them.
