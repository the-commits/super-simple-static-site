# Getting started

ssss turns Markdown files into a website. The result is plain files, which any web server can show.

## Install

ssss needs Python 3.11 or newer.

| With | Command |
|---|---|
| [uv](https://docs.astral.sh/uv/), without installing | `uvx ssss` |
| uv | `uv tool install ssss` |
| [pipx](https://pipx.pypa.io) | `pipx install ssss` |
| pip, in an active virtual environment | `pip install ssss` |

On Arch Linux, get pipx with `sudo pacman -S python-pipx`. The guides write `ssss`. If you don't install it, write `uvx ssss` instead.

## Start a site

Run this in an empty directory. It writes the settings and a first page and post, and builds the site:

```bash
ssss --scaffold
```

You get:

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

The sample post gets the day you run it as its `Date`. With `ssss --init` you get only `ssss.yml` and the directories, without any
content.

Set `title`, `description`, `author` and `url` in `ssss.yml` before you publish. See [settings](settings.md).

## Look at it while you write

```bash
ssss --serve
```

Then open <http://localhost:8000>. Save a page, a template or `ssss.yml`, and the browser shows it at once. If only stylesheets have changed, they are
replaced without reloading the page. Press Ctrl+C to stop. If the port is taken, choose another one: `ssss --serve 8001`.

- **Nothing is written** in `site/build` or in your pages. A new post shows today's date, but it is written in the post when you build.
- **A mistake** is shown in the browser, with the file and the line. The page comes back when you have corrected it.
- **Links stay on your computer:** `site.url` is `http://localhost:8000` while you look.
- **Only you see it.** It answers this computer only, and it isn't a web server to publish with.
- Only the page that you look at is made, so it is fast also on a large site. `sitemap.xml`, the feed and `llms.txt` need every page, and take as long
  as a build the first time after each change. Other pages wait meanwhile.
- **Two changes don't reload the page by themselves:** one in a file whose name starts with a dot, and any change while you look at a page with a
  `Content-Security-Policy` that stops its scripts or connections.

A built site can be shown with any web server, such as `python3 -m http.server --directory site/build`. A file that is opened directly is
shown without colours and layout, since the pages find their stylesheets from the root of a web server.

## Build it

When you are ready, run ssss without flags in the same directory:

```bash
ssss
```

Then publish what is in `site/build`. [Commands](commands.md) has every flag.

**The output directory is emptied first,** also of files that you have added to a build. Put such files in `site/source` instead, for
example `CNAME`. Only `.git` is kept. A build is known by the files `.ssss` and `robots.txt` in it. A directory with other files is
refused, and left as it is. The first time after an upgrade, that can also be an `output` of your own that an older ssss built:
empty it once.

## Go on

- [Write pages and posts](pages.md)
- [Change the colours, fonts and templates](templates.md)
- [Let ssss date the posts](dates.md#automatic-dates)
