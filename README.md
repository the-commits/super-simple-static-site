![example workflow](https://github.com/the-commits/super-simple-static-site/actions/workflows/python-package.yml/badge.svg)
[![codecov](https://codecov.io/gh/the-commits/super-simple-static-site/graph/badge.svg)](https://codecov.io/gh/the-commits/super-simple-static-site)
# Super Simple Static Site (ssss)

ssss is a static site generator that uses Jinja2 and Markdown to build fast, lightweight static HTML sites.
Scaffold a new site in seconds and run it anywhere.

## Start a site

With [uv](https://docs.astral.sh/uv/) nothing needs to be installed first:

```bash
uvx ssss --scaffold
```

Or install it with `uv tool install ssss`, `pipx install ssss` or `pip install ssss`, and run `ssss --scaffold`.

You get a site that is built and ready to publish:

```
ssss.yml                  # the settings of the site
site/
  source/                 # what you write
    index.md              # the start page
    blog/first-post.md    # a post
    _templates/           # for templates of your own
    static/css/theme.css  # your colors and fonts
  build/                  # the finished site: put this on a web server
```

## Write

Set the title and address of the site in `ssss.yml`. Then add a file such as `site/source/blog/my-post.md`:

```markdown
---
Title: My Post
Description: A short summary.
Topics: Rust, The web
---

Text in **Markdown**.
```

See it at <http://localhost:8000>, where it is shown again each time you save:

```bash
ssss --serve
```

Then build the site with `ssss`. The post is at `/blog/my-post.html`, and in the list of posts, the feed and the sitemap.

## Documentation

| Read about | |
|---|---|
| [Getting started](https://github.com/the-commits/super-simple-static-site/blob/main/docs/getting-started.md) | Install, start a site, and build it |
| [Pages](https://github.com/the-commits/super-simple-static-site/blob/main/docs/pages.md) | Front matter, variables, and lists of posts |
| [Settings](https://github.com/the-commits/super-simple-static-site/blob/main/docs/settings.md) and [commands](https://github.com/the-commits/super-simple-static-site/blob/main/docs/commands.md) | Everything in `ssss.yml`, and every flag |
| [Templates](https://github.com/the-commits/super-simple-static-site/blob/main/docs/templates.md) | Change how the site looks |
| [Dates](https://github.com/the-commits/super-simple-static-site/blob/main/docs/dates.md), [topics](https://github.com/the-commits/super-simple-static-site/blob/main/docs/topics.md) and [breadcrumbs](https://github.com/the-commits/super-simple-static-site/blob/main/docs/breadcrumbs.md) | What ssss can do for a blog, and for a large site |
| [Social media](https://github.com/the-commits/super-simple-static-site/blob/main/docs/social-media.md) and [AI agents](https://github.com/the-commits/super-simple-static-site/blob/main/docs/agent-ready.md) | How others show and read the site |
| [Plugins](https://github.com/the-commits/super-simple-static-site/blob/main/docs/plugins.md) | Add functions, filters and files with a little Python (beta) |
| [Browsers](https://github.com/the-commits/super-simple-static-site/blob/main/docs/browsers.md) | Where the pages work |

To change ssss, or build on it, read [how it works](https://github.com/the-commits/super-simple-static-site/blob/main/docs/how-it-works.md) and [CONTRIBUTING.md](https://github.com/the-commits/super-simple-static-site/blob/main/CONTRIBUTING.md).

## License

[AGPL-3.0-or-later](https://github.com/the-commits/super-simple-static-site/blob/main/LICENSE) © Magnus "The Commits" Åberg (himself@magnusaberg.me)
