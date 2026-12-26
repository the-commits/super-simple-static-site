# Plugins

A plugin is Python code that adds something to your site, or changes how it is built: a function for your pages, a filter, more in Markdown,
extra files. Nothing is loaded until you write it in `ssss.yml`.

**This is a beta.** What a plugin can do may change until 3.11.0, and the changes are told in the release notes.

**A plugin can do everything that you can do on your computer.** Only use those that you have written or read yourself, or that come from
someone you trust.

## Your first plugin

Make the directory `plugins` beside `ssss.yml`, and save this in it as `plugins/gallery.py`:

```python
def plugin(add, settings):

    @add.function
    def gallery(folder):
        photos = sorted((add.source / folder).glob("*.jpg"))
        images = ['<img src="/' + folder + "/" + photo.name + '" alt="">' for photo in photos]
        return '<div style="columns: ' + str(settings["columns"]) + '">' + "".join(images) + "</div>"
```

Turn it on in `ssss.yml`:

```yaml
plugins:
  production:
    gallery:
      columns: 3
```

Now a page can say `{{ gallery("photos") }}`, and shows every photo in `site/source/photos`.

The file has one function, `plugin`. ssss calls it before each build. `add` is where you say what the plugin has, and `settings` is what is written below its
name in `ssss.yml`. A plugin without settings has only its name and a colon, and gets an empty `settings`. So write `settings.get("columns", 3)` for a setting that can be
left out. `settings["columns"]` stops the build if it is missing.

## Use one that others have made

A plugin can also be a package. It is called `ssss-` and its name, and its module `ssss_` and its name. Install it together with ssss:

```bash
uvx --with ssss-gallery ssss
```

In `ssss.yml` it is only `gallery`. A file of that name in `plugins/` is used instead of the package.

## The settings

```yaml
plugins:
  hooks: yes
  events: yes
  production:
    gallery:
      columns: 3
    spaces:
  dev:
    timing:
```

| Setting | Without it | What it does |
|---|---|---|
| `production` | none | The plugins that are used in every build and with `--serve`, in the order that they are written |
| `dev` | none | Plugins that are only used with `--serve`. They may only listen to events, so that you always see what will be published |
| `hooks` | `no` | `yes` lets plugins change the steps of a build |
| `events` | `no` | `yes` lets plugins listen to them |

You choose if a plugin is for `production` or `dev`, not the plugin. A normal build never loads those in `dev`, so a build server doesn't need them.

## What a plugin can add

| In `plugin` | What it does | In a page or template |
|---|---|---|
| `@add.function` | A function | `{{ gallery("photos") }}` |
| `@add.filter` | A filter. It gets what is before the `\|` | `{{ content \| minutes }}` |
| `@add.variables` | More values for `site`. The function gets the settings under `site` | `{{ site.year }}` or `{{ year }}` |
| `add.markdown("toc")` | An extension to [Python-Markdown](https://python-markdown.github.io/extensions/). Its settings come after the name: `add.markdown("toc", permalink=True)` | `[TOC]` |
| `@add.files` | Extra files in the built site. The function gets all pages | |
| `@add.hook("html")` | Changes a [step of the build](how-it-works.md#the-steps-of-a-build). Needs `hooks: yes` | |
| `@add.event("html")` | Is told when a step is done, or every step with `"*"`. Needs `events: yes` | |

Functions and filters work in every text file: pages, layouts, macros, your own `rss.xml.j2`, and files such as `words.json`. Pages and layouts don't escape
what a function returns, so escape text that others have written, with `html.escape`.

Inside these functions, a plugin can also use:

| | What it is |
|---|---|
| `add.source` | The directory with your pages, as a [`Path`](https://docs.python.org/3/library/pathlib.html). The files are as you wrote them: tags such as `{{ title }}` aren't filled in |
| `add.posts("blog")` | The posts in a directory, newest first, as [in a page](pages.md) |
| `add.all_topics()` | The [topics](topics.md) of the blog |

They only work inside a function, since no page is read yet when `plugin` is called. The two lists can be used in functions, filters, files, and hooks for
`layout` and `write`, but not in other hooks, in events or in an extension to Markdown, since the lists may not be ready there.

## Examples

### Reading time

`plugins/reading.py` is a filter for a layout. `{{ content | minutes }}` gives a number:

```python
import re

def plugin(add, settings):

    @add.filter
    def minutes(html):
        words = re.sub(r"<[^>]+>", " ", html).split()
        return len(words) // settings.get("words_per_minute", 200) + 1
```

### A year that is always right

`plugins/year.py` lets every page and template write `{{ year }}`:

```python
from datetime import date

def plugin(add, settings):

    @add.variables
    def variables(site):
        return {"year": date.today().year}
```

### Links from headings

`plugins/headings.py` gives each heading an address of its own, and shows a list of them where a page says `[TOC]`:

```python
def plugin(add, settings):
    add.markdown("toc", permalink="#")
```

The sign is left out where the heading is used as a title, such as in lists and the feed. ssss knows it by its class, `headerlink`, so keep that one if you
set `permalink_class`.

### Change the HTML of some pages

`plugins/spaces.py` keeps a number and its unit on the same line, but only in the blog. A hook gets the value of the step and the name of the page, and
returns the new value. It needs `hooks: yes`:

```python
import re

def plugin(add, settings):

    @add.hook("html")
    def keep_together(html, page):
        if not page.startswith("blog/"):
            return html
        return re.sub(r"(\d) (kg|km|%)", r"\1&nbsp;\2", html)
```

The step `html` is the text of the page before it is put in its layout. So the change is seen in `content` and `content_without_heading`, but not in the
[Markdown copy](agent-ready.md) of the page.

### A file with all titles

`plugins/titles.py` writes `/data/titles.json`, for a search of your own:

```python
import json

def plugin(add, settings):

    @add.files
    def files(pages):
        titles = [{"title": page["title"], "url": page["page_url"]} for page in pages]
        return {"data/titles.json": json.dumps(titles)}
```

Each page has:

| | What it is |
|---|---|
| `title`, `description`, `date`, `updated`, `topics` | What the page says about itself |
| `page_url` | The address to link to |
| `url` | The same address, but always with `.html` |
| `markdown_url` | The address of the [Markdown copy](agent-ready.md), or `None` |
| `file` | The path in the built site, such as `blog/tea.html` |
| `lastmod`, `changefreq`, `priority` | What the sitemap says |
| `content` | The whole finished page, with its layout. It isn't only the text, as `content` in a layout is. So a search index made from it has the menu and the footer of every page, unless you remove them |

Other lines in the front matter aren't there. For posts, `add.posts("blog")` has them, with the same `page_url`.

Text is written in the [`encoding`](settings.md) of the site.
Give bytes for something else, such as an image, or JSON with letters like `å` on a site that isn't in UTF-8. The files are written last, and aren't in the sitemap. A file that the site already has is kept, and so are
the stylesheets of ssss.

### Which pages are slow

`plugins/timing.py` is for `dev`. It prints how long each page takes to show. It needs `events: yes`:

```python
def plugin(add, settings):

    @add.event("show")
    def slow(event):
        if event.seconds > settings.get("seconds", 0.1):
            print(event.page, round(event.seconds, 2), "s")
```

An event has `step`, `page`, `seconds` and `message`. [How ssss works](how-it-works.md#the-steps-of-a-build) has a list of all steps. The seconds are those of the step
itself, without the steps inside it.

## When two have the same name

**The nearest wins:** first the front matter of the page, then `ssss.yml`, then plugins, and last ssss. Of two plugins, the later one in `ssss.yml` wins. So a new
version of ssss never takes a name that your site uses. You get a warning when a plugin replaces a function or filter of ssss, or when nobody can use
one of its functions.

`site`, `content`, `page_url`, `breadcrumbs` and `markdown_url` always come from ssss. A function can't have the name of a value that ssss uses, such as `title`,
`date` or `image`, since the templates would get the function instead of the value. The message says so.

In your own `rss.xml.j2`, `posts` is the list of posts that ssss gives, also when a plugin has a function called `posts`.

## When something is wrong

A mistake in a plugin or in `plugins:` stops the build before the last one is removed, and says which plugin, file and line. A mistake that comes
later, when a page is made, names the page too:

```text
blog/tea.md, line 3: plugin gallery (gallery.py, line 7): KeyError: 'columns'
```

With `--serve`, the message is shown in the browser. Save the plugin again, and the page comes back.

`--serve` looks for changes in your pages, `ssss.yml` and `plugins/`. If a plugin reads a file somewhere else, reload the page yourself when you have changed that file.

## Good to know

- **A plugin can be a directory** with an `__init__.py`. Plugins can share code: `from .shared import words` gets it from `plugins/shared.py`. A plugin
  that is a directory writes `from ..shared import words`.
- **`plugins/` is beside `ssss.yml`,** also when `--config` names a file somewhere else.
- **`add` is only for `plugin`.** What is added later, inside a function, is refused.
- **Lists ask for headings.** `posts()` reads a page that has no title, so a hook for `html` can be called for a page before its turn. Each page is changed once.
- **Dates from a hook** are shown but never written in your pages.
