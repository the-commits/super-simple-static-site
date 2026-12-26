# How ssss works

This is for those who want to change ssss, or build something on it. To make a site, start with [getting started](getting-started.md).

## From settings to a finished site

A build has five parts. `ssss/configuration/` does the first, and then `build` in `ssss/generate/site.py` runs the others in this order:

1. **Read the settings.** `ssss.yml`, the flags, the defaults and what the [plugins](plugins.md) offer become one dictionary, `config`. Everything that can be wrong in them is checked here.
   A mistake that is found later would leave the person without a site.
2. **Empty the output,** but only if ssss built what is in it.
3. **Render the sources.** Every file in `site/source` becomes a file in `site/build`.
4. **Write the special files:** the sitemap, the feed, `llms.txt` and `robots.txt`. They are made from the pages that were just built. Plugins
   add their files last.
5. **Write dates in the posts,** if the site wants that. It comes last, so that nothing is written when a build fails.

## From a Markdown file to a page

This happens to `site/source/blog/my-post.md`:

| Step | What happens | Where |
|---|---|---|
| Choose a rule | A Markdown file becomes a page. A binary file is copied. All other files are templates of their own | `render/rule.py` |
| Read the front matter | `Title: My Post` becomes `{"title": "My Post"}`. Dates that are missing are filled in | `common/md/`, `render/dates.py` |
| Render the text | The text is a Jinja template, so `{{ author }}` and `posts("blog")` work in it | `render/page.py` |
| Make HTML | Markdown becomes HTML | `render/page.py` |
| Find the layout | The page's own, its directory's, or the default | `render/page.py` |
| Render the layout | The HTML is `content` in it | `render/engine.py` |
| Write the file | `site/build/blog/my-post.html` | `render/output.py` |

So a page is rendered twice: first its text, then its layout. Pages and layouts don't escape anything by themselves, so a template must write
`{{ title | e }}`. Only the XML files are escaped.

A page can list other pages, and a topic page has no file at all. So `render/site.py` first finds out what the site holds, and only as much as
somebody asks for. `render/blog.py` does the same for posts and topics.

## The steps of a build

What makes or changes text in a build is a step with a name. `Steps` in `ssss/common/steps.py` runs it. A **hook** gets a copy of the value of a step and the name of the page, and
returns the value to use instead. A **listener** gets an `Event` when a step is done, with the step, the page, a message if there is one, and the seconds it took. Time in other steps
inside it isn't counted. [Plugins](plugins.md) are what brings hooks and listeners. Without them nothing is changed, and a step costs less than a microsecond.

These can be changed, and are run in this order for a page:

| Step | The value |
|---|---|
| `settings` | What `ssss.yml` says, before it is checked |
| `read` | The whole page as it is written |
| `meta` | Its front matter, before ssss fills in dates |
| `markdown` | Its text after Jinja, without the front matter |
| `html` | Its text as HTML, also when only the heading is needed for a list |
| `layout` | What the page gives the layout: the front matter, `content`, `page_url` and `breadcrumbs` |
| `write` | The finished text of any file. The name is that of the file in the built site |

Everything that shows a page follows from them. A title that is changed in `meta` is the same on the page, in lists, breadcrumbs, topics, the feed and the sitemap. A date from a hook
is shown but never written in the page, and ssss doesn't fill in another one. The dates in the page itself decide what ssss writes there. Only if it has none, and a hook gives one, is `Date` not written, and
`Updated` is written if the text has changed after the date of the hook.

These can only be watched, since they follow from the ones above:

| Step | When it is done |
|---|---|
| `build` | The whole site is built |
| `posts` | The posts in a directory are listed. The name is that of the directory |
| `topics` | The topics of the blog are found |
| `breadcrumbs` | The breadcrumbs of a page are made |
| `copy` | A binary file is copied |
| `resize` | The smaller copies of an image are written |
| `sitemap` | `sitemap.xml` is written |
| `feed` | `rss.xml` and `feed.xml` are written |
| `llms` | `llms.txt` is written |
| `robots` | `robots.txt` is written |
| `agent_files` | The files for AI agents are written |
| `files` | The files of plugins are written |
| `dates` | New dates are written in the pages |
| `warning` | ssss warns about something. The message is the warning |
| `change` | A file is saved while `--serve` runs |
| `show` | `--serve` has made a file for the browser, or found that the site has no such file |
| `reload` | The browsers are told to reload. The message is `styles` if only the stylesheets are replaced |

## The site in the browser while you write

`ssss --serve` uses the same code as a build, but asks for one page at a time. `Preview` in `ssss/serve/preview.py` makes a new `Site` after each change and
renders only what the browser asks for, in a temporary directory. The front matter and the headings of all other pages are kept in
`render/cache.py` until their files change. So a page is always the same as in a build, and nobody has to know which pages depend on which.

## The names of a page

| Name | For example | With `blog_url: /articles` and `clean_urls: yes` |
|---|---|---|
| Source | `blog/my-post.md` | `blog/my-post.md` |
| Published | `blog/my-post.md` | `articles/my-post.md` |
| Output | `blog/my-post.html` | `articles/my-post.html` |
| `page_url` | `/blog/my-post.html` | `/articles/my-post` |

`render/route.py` and `render/value.py` translate between them. Use them, and never put an address together yourself.

## The parts of the code

| Package | What it does | Knows |
|---|---|---|
| `ssss/common/` | Files, front matter, dates in text, and defaults | nobody else |
| `ssss/render/` | Pages, templates, topics and breadcrumbs | `common` |
| `ssss/plugins/` | Finds plugins, and collects what they offer | `common` |
| `ssss/configuration/` | Settings and flags, and new sites | the three above, and one check in `generate` |
| `ssss/generate/` | A whole build, and the special files | `common` and `render` |
| `ssss/serve/` | The site in the browser while you write | `common`, `configuration`, `render` and `generate` |
| `ssss/scaffold/` | The templates and stylesheets, and the first pages of a new site | |

Only `render/engine.py` knows Jinja. Only `ssss/__init__.py` prints an error and exits. All other code raises `ValueError` or an `OSError`, with a text that
says what to do. `tests/test_architecture.py` checks who knows whom.

## What must stay the same

People run new versions on old sites. So these are promises:

- **What a template can use:** variables, functions, filters, blocks and the names of the files. Old sites have copies of the templates.
- **`ssss/scaffold/shared/`** is used by every site that doesn't have its own file of that name. A change there changes those sites.
- **The addresses** of pages, and `guid` in the feed. If it changes, feed readers show every old post as new.
- **What people wrote.** ssss only writes `Date` and `Updated` in a page, and only when it is asked to.

[CONTRIBUTING.md](../CONTRIBUTING.md) has the rules for changing the code, and how to test it.
