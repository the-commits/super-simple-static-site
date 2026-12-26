![example workflow](https://github.com/the-commits/super-simple-static-site/actions/workflows/python-package.yml/badge.svg)
[![codecov](https://codecov.io/gh/the-commits/super-simple-static-site/graph/badge.svg)](https://codecov.io/gh/the-commits/super-simple-static-site)
# Super Simple Static Site (ssss)

ssss is a static site generator that uses Jinja2 and Markdown to build fast, lightweight static HTML sites.
Scaffold a new site in seconds and run it anywhere.

## Installation

### Using uv / uvx (Recommended)

Run `ssss` instantly without manual installation via [uvx](https://docs.astral.sh/uv/):

```bash
uvx ssss --scaffold
```

Or install `ssss` globally as a tool using `uv`:

```bash
uv tool install ssss
```

### Using pipx

Install `ssss` in an isolated environment via [pipx](https://pipx.pypa.io):

```bash
pipx install ssss
```

On Arch Linux, install pipx first if needed:

```bash
sudo pacman -S python-pipx
```

### Using pip

Alternatively, if you are in an active virtual environment:

```bash
pip install ssss
```

## Usage

### Quick start

Run `--scaffold` to initialize a new project, write starter content, and build the site in one step:

```bash
ssss --scaffold
```

This creates:

```
ssss.yml                          # configuration file
site/
  source/
    index.md                      # starter content
    blog/
      index.md                    # blog listing
      first-post.md               # sample blog post
    _templates/                   # for templates of your own
    static/css/theme.css          # your colors and fonts
  build/
    index.html                    # generated homepage
    blog/
      index.html                  # generated blog listing
      first-post.html             # generated blog post
    sitemap.xml                   # automatically generated
    rss.xml                       # automatically generated
    feed.xml                      # RSS alias
    llms.txt                      # LLM-friendly summary
    robots.txt                    # robots directives
    .ssss                         # says that ssss built this
    static/css/                   # blades.min.css, ssss.css and theme.css
```

### Init only

Use `--init` if you only want to create the configuration file and directory structure, without writing any content files:

```bash
ssss --init
```

### Build an existing site

Once a configuration file exists, run ssss without any flags to build:

```bash
ssss
```

The output directory, `site/build`, is emptied first, also of files that you have added to a build. Put such files in
`site/source` instead, for example `CNAME`. Only `.git` is kept. A build is known by the files `.ssss` and
`robots.txt` in it. A directory with other files is refused, and left as it is. The first time after an
upgrade, that can also be an `output` of your own that an older ssss built: empty it once.

### Use a custom config file

```bash
ssss --config path/to/custom.yml
```

## Configuration

Configure your site via `ssss.yml`, see [all settings](https://github.com/the-commits/super-simple-static-site/blob/main/docs/settings.md). The `site` section defines site-wide variables accessible in all templates and content files:

```yaml
site:
  title: My Site
  description: A site built with ssss.
  author: Your Name
  url: https://example.com
  email: your@email.com
  language: en
  blog_url: /blog
```

`language` is the language of the pages, as a [code](https://www.w3.org/International/questions/qa-choosing-language-tags)
such as `sv`, for screen readers and translation. Write `"no"` in quotes: without them, YAML reads it as false.
`url` is the address of the site. It must be the root of its host: the templates don't work in a subdirectory.

`blog_url` is where the blog is published. With `blog_url: /articles`, `site/source/blog/my-post.md` becomes
`/articles/my-post.html`; the files stay in `site/source/blog/`. Link to the blog with `{{ blog_url }}/`, not `/blog/`.

### Per-page frontmatter

Markdown files can include metadata via the Python-Markdown `meta` extension:

```markdown
Title: My Post
Date: 2026-07-29
Description: A short summary.
changefreq: yearly
priority: 0.7
```

These variables are available in templates as `{{ title }}`, `{{ date }}`, `{{ description }}`, etc.
`page_url` (e.g. `/blog/my-post.html`) is automatically passed for canonical URLs. If your web server also answers without
`.html`, `clean_urls: true` at the top level of `ssss.yml` leaves it out: `/blog/my-post`. The address of an `index.md` is its
directory: `/blog/`.

## Templates

The templates come from ssss and are written in [Jinja2](https://jinja.palletsprojects.com). A file of the same name in
`site/source/_templates/` is used instead: `ssss --customize blog.j2` copies one there. See [Templates](https://github.com/the-commits/super-simple-static-site/blob/main/docs/templates.md).

- `base.html` — base HTML layout, extended by Jinja2 templates
- `default.j2` — default template, applied to all Markdown files without a dedicated template
- `<directory>.j2` — template applied to all Markdown files in that directory, e.g. `blog.j2` or `docs/guide.j2`
- `__<stem>.j2` — template applied only to the content file with the matching stem, e.g. `__index.j2` for `index.md`
  and `blog/__index.j2` for `blog/index.md`

The most specific template wins: the page's own, then its directory's, then the default. Yours come before those of ssss.

Every file in `site/source/` is built. Markdown files become pages; any other text file, e.g. a stylesheet, is rendered
through Jinja2 and keeps its name. Images and other binary files are copied unchanged.
Files and directories prefixed with `_` or `.` are skipped. Put code that contains `{{`, `{%` or `{#` between
`{% raw %}` and `{% endraw %}`. If a page exists both as Markdown and as HTML, the Markdown is used, and ssss says so.
Set `followlinks: false` in `ssss.yml` to leave out symlinked directories, also from `posts()`.
Files are read and pages written in UTF-8, or in the `encoding` in `ssss.yml`, e.g. `latin-1`.

ssss has a local copy of [Blades CSS](https://github.com/open-sveti/blades). It works in all [maintained browsers](https://github.com/the-commits/super-simple-static-site/blob/main/docs/browsers.md).
ssss can [date the posts](https://github.com/the-commits/super-simple-static-site/blob/main/docs/dates.md#automatic-dates) in their front matter.
[Breadcrumbs](https://github.com/the-commits/super-simple-static-site/blob/main/docs/breadcrumbs.md) can be turned on for the whole site, and off for single pages.
Posts with `Topics: Rust, The web` in their front matter get [pages that list each topic](https://github.com/the-commits/super-simple-static-site/blob/main/docs/topics.md).

### Template variables

Each page receives the following variables during rendering:

| Variable | Source | Description |
|---|---|---|
| `content` | Markdown body | Converted HTML content |
| `title` | Frontmatter `Title` or `site.title` | Page title |
| `description` | Frontmatter or `site.description` | Meta description |
| `date`, `updated` | Frontmatter `Date`, `Updated` | When it was published and changed, see [dates](https://github.com/the-commits/super-simple-static-site/blob/main/docs/dates.md) |
| `image` | Frontmatter `Image` or `site.image` | Preview image, see [social media previews](https://github.com/the-commits/super-simple-static-site/blob/main/docs/social-media.md) |
| `page_url` | Auto-generated | Canonical path, URL-encoded (e.g. `/blog/my-post.html`) |
| `site` | `ssss.yml` → `site` block | Site-wide variables, e.g. `site.title` |

The keys of the `site` block are also variables of their own, e.g. `author`. Frontmatter with the same key replaces them,
so use `site.title` where a page's `title` would be in the way. Markdown files can use all of these too, except `content`
and `page_url`.

### Listing pages with `posts()`

Markdown files are rendered through Jinja2 before Markdown conversion, and have access to
`posts("<directory>")`. It reads the frontmatter of every page in that directory
(relative to the source directory) and returns them sorted newest first by `Date`.
Dates are compared as dates, not text: ISO (`2026-07-29`, `2026-7-1 10:30+02:00`), RFC 2822 and English month names
(`July 29, 2026`) are understood; posts without a parseable date are listed last.
`index.md` and files prefixed with `_` or `.` are skipped, so `_draft.md` stays out of the list.
Files that don't match the `data` pattern in `ssss.yml` are skipped too, since they are never rendered.

The directory must exist inside the source directory; a typo like `posts("blgo")` or a path such as
`posts("..")` stops the build with an error instead of rendering an empty list.

Each post has its frontmatter keys (lowercased, e.g. `title`, `date`, `description`) plus
`url` (e.g. `/blog/my-post.html`) and `page_url`, the canonical path. Without a `Title`, `title` is the heading of the
post, or the name of its file if the text has no heading, uses Jinja2, or has a letter in the heading that `encoding`
lacks.

```markdown
{% for post in posts("blog") -%}
- [{{ post.title | markdown_escape }}]({{ post.page_url }}){% if post.date %} — {{ post.date | readable_date }}{% endif %}
{% endfor %}
```

Use the `markdown_escape` filter for text placed inside Markdown syntax, so a title like `Arrays [part 1]`
or `Using *args` renders literally instead of breaking the link. `url` and `page_url` are URL-encoded.

The scaffold's `blog/index.md` uses this, so new posts show up in the listing automatically.
`--scaffold` sets the sample post's `Date` to the day you run it.

### Blog template

`blog.j2` is the layout of the blog's first page, which lists the posts, and of every other page in `blog/`, with or without a
`Date`. `ssss --customize blog.j2` copies it to your site.

## Special files

ssss automatically generates the following files during every build:

| File | Purpose |
|---|---|
| `sitemap.xml` | XML sitemap with per-page `changefreq` and `priority` |
| `rss.xml` / `feed.xml` | RSS feed of the posts: the pages directly in `blog/`, and others with a `Date`. The two files are the same |
| `llms.txt` | LLM-friendly site summary (UTF-8 BOM included) |
| `robots.txt` | Robots directives pointing to the sitemap |

A file of your own with one of these names in `site/source/` is used instead.
Use `--no-sitemap`, `--no-feed`, or `--no-llm` to omit them. `--agent-ready` (beta) adds [files for AI agents](https://github.com/the-commits/super-simple-static-site/blob/main/docs/agent-ready.md).

## CLI reference

```
ssss --help
```

| Flag | Description |
|---|---|
| `--scaffold` | Create config, directories, and starter files, then build |
| `--init` | Create config and directories only |
| `--config`, `-c` | Path to a configuration file |
| `--read-only` | Build without writing dates in the pages, for a server that builds what others commit |
| `--agent-ready` | (beta) Also write [files for AI agents](https://github.com/the-commits/super-simple-static-site/blob/main/docs/agent-ready.md) |
| `--convert-dates` | Move the dates that ssss 3.7.0 kept in `ssss.dates.yml` to the pages, without building |
| `--customize [FILE]` | Copy one of ssss's templates to the site, to change it. Without a name: list them |
| `--no-seo` | Omit SEO meta tags ([older sites](https://github.com/the-commits/super-simple-static-site/blob/main/docs/templates.md#sites-made-before-360) need a change). With `--scaffold`, also from later builds (`seo: false` in `ssss.yml`) |
| `--no-llm` | Omit `llms.txt` |
| `--no-feed` | Omit the RSS feed |
| `--no-sitemap` | Omit `sitemap.xml` |
| `--version`, `-v` | Print the version and exit |
| `--help`, `-h` | Show help and exit |

## License

[AGPL-3.0-or-later](https://github.com/the-commits/super-simple-static-site/blob/main/LICENSE) © Magnus "The Commits" Åberg (himself@magnusaberg.me)

