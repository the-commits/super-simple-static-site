# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## v3.8.0b5 (2026-12-26)

### Feat

- name pages without a title after their heading in breadcrumbs
- move the dates from 3.7.0 to the pages, and build without writing in them
- write the dates of a post in its front matter

### Fix

- replace a date where it stands, also on the line below Updated
- keep a date that is written on the line below Date
- warn also when Updated was removed together with a change
- build a source that nobody may write in, also without its empty directories
- warn about a post that got a new name and a new text in the same commit
- never give a page new readers when its dates are saved
- save the dates of a page through a copy with a name of its own
- never stop a build when git can't say when the last commit was made
- write Updated above Date, and follow a renamed page with a date of its own
- notice a change that was committed without a build, and keep dates that can't be written
- build first, and move the dates from 3.7 to the pages last
- say which letter the encoding lacks, and where it can come from
- write dates in pages that start with a tag, and never leave a page half written

## v3.7.7 (2026-12-25)

### Fix

- read a time zone with more than 59 minutes as a day

## v3.7.6 (2026-12-25)

### Fix

- warn about a yes or no in quotes in the settings
- never stop a build because of a date that is out of range

## v3.7.5 (2026-12-25)

### Fix

- keep a space where a heading has a line break

## v3.7.4 (2026-12-24)

### Fix

- build sites where a heading has letters that the encoding lacks

## v3.7.3 (2026-12-24)

### Fix

- give posts the same order and the same title in feeds as in lists
- say that settings with a slash at the end are a directory

## v3.7.2 (2026-12-24)

### Fix

- list only the file that a page is built from, always with a title
- name the page whose front matter can't be decoded
- keep the time of a post when its offset is in whole hours
- say when the settings are given as a directory, or below a file
- list posts with every extension that the setting data allows
- skip an old build in the source instead of publishing it
- build older sites as before, and say what is wrong where it is found

## v3.7.1 (2026-12-24)

### Fix

- empty only a directory that ssss built, and keep the repository in it

## v3.7.0 (2026-12-24)

### Feat

- fill in when a post was published and updated
- only list posts in the feed, and let a site choose its stylesheets
- keep the time of day of a post, and tell when a page was updated

### Fix

- read a time with a dot, and keep the names of pages below a logo
- print long lines of code to the end
- only publish settings that someone has written, and refuse a language that isn't text
- leave the output and ssss.yml out of the source, and list many topics faster
- keep names, descriptions and addresses of pages right
- link to the address of the page with clean_urls
- refuse encodings that are not for text
- never empty a directory with files from somewhere else

### Refactor

- tell what every function returns, and test the links in the documents
- write down the rules for the code, and follow them

## v3.6.0 (2026-12-23)

### Feat

- topics get a page each
- **scaffold**: parts that can be replaced, and variables for every color
- **scaffold**: templates come from ssss, and yours come first

### Fix

- give a page the same address everywhere
- build what the source says, and never delete anything else
- **scaffold**: keep punctuation with inline code, and wrap long code

### Refactor

- **render**: choose a layout without a loop that never ends
- let names explain the code instead of comments

## v3.5.0 (2026-12-23)

### Feat

- **scaffold**: show breadcrumbs, for the whole site or single pages

## v3.4.2 (2026-12-23)

### Fix

- **render**: encode file names that aren't UTF-8 byte for byte
- **render**: give pages with any name an address that works

## v3.4.1 (2026-12-23)

### Fix

- **render**: name the address of the file a page is built to

## v3.4.0 (2026-12-23)

### Feat

- **scaffold**: name the author and the owner's profiles for Mastodon

## v3.3.0 (2026-12-23)

### Feat

- let agents read a site, as an opt-in beta

### Fix

- **scaffold**: make the stylesheet work in every maintained browser
- **scaffold**: let ssss.yml tell the size of the site's icon

## v3.2.0 (2026-12-23)

### Feat

- **scaffold**: make link previews complete for any site

### Fix

- **scaffold**: update Blades CSS to 3.1.6 and drop the spacing rule it now has

## v3.1.0 (2026-12-23)

### Feat

- **scaffold**: style new sites with a local copy of Blades CSS

## v3.0.0 (2026-12-22)

### BREAKING CHANGE

- the Python API changed; the command line and ssss.yml did not. Application.config has "rules" as a list of render rules and no "contexts", generate.bake() has no reload_on_change, variables() and find_template() moved from common.md to render.page, and posts() moved from common.md.info to render.listing.

### Feat

- **render**: copy images and other binary files unchanged
- **render**: let blog_url choose where the blog is published
- **render**: render sites without staticjinja

### Fix

- **render**: log a missing template instead of printing it
- **render**: use dedicated templates in subdirectories
- **render**: read source files in the configured encoding
- **render**: list only pages that are built
- **scaffold**: give social media correct titles, descriptions, images and types
- **scaffold**: name the site, not the page, in og:site_name and the feed title
- **render**: give templates and content files the site variables
- **configuration**: honour followlinks: false

### Refactor

- **render**: add rules and the site that applies them
- **render**: move pages and listings into the render domain
- **render**: add the Jinja2 engine
- **render**: add specifications for visible and matching names
- **render**: add names and urls as values
- **render**: add the interfaces of the render domain

## v2.0.0 (2026-12-19)

### BREAKING CHANGE

- ssss no longer installs on Python 3.10.

### Feat

- require Python 3.11 or newer

## v1.4.0 (2026-11-17)

### Feat

- **scaffold**: build blog listing from post frontmatter
- **md**: add posts() to list frontmatter of markdown pages

### Fix

- **scaffold**: escape post titles and urls in the blog listing
- **md**: skip posts that don't match the data pattern
- **md**: reject missing or out-of-tree posts() directories
- **md**: raise when posts() cannot find the source directory
- **md**: keep posts() callable when frontmatter has a posts key
- **md**: order posts with the same date by url
- **md**: sort posts by parsed date instead of date text
- **scaffold**: set sample blog post date when scaffolding

### Refactor

- **generate**: read frontmatter with read_meta in generate_special_files

### Perf

- **md**: read only the frontmatter header in read_meta

## v1.3.4 (2026-07-29)

### Fix

- **encoding**: prepend UTF-8 BOM to `llms.txt` to force browser encoding detection
- **encoding**: specify `encoding="utf-8"` explicitly in all remaining file operations (`read_text()` in `info.py`, `variables.py`)

## v1.3.3 (2026-07-29)

### Fix

- **templates**: pass `page_url` to templates for proper per-page canonical URLs and `og:url`
- **data**: pass `date` from markdown frontmatter to sitemap/RSS/llms data for pubDate support
- **scaffold**: add blog template and sample blog post to `--scaffold`
- **encoding**: specify `encoding="utf-8"` explicitly in all file `open()` calls

## v1.3.2 (2026-07-19)

## v1.3.1 (2026-07-19)

## v1.3.0 (2026-07-19)

### Feat

- **build**: automatically generate `sitemap.xml`, `rss.xml`, `feed.xml`, `llms.txt`, and `robots.txt` during build
- **xml**: add Jinja2 XML auto-escaping for `rss.xml`, `feed.xml`, and `sitemap.xml`
- **sitemap**: support per-page `changefreq` and `priority` metadata headers in Markdown files
- **config**: update default site settings (`author: developer`, `email: developer@localhost`, `url: http://localhost:8000`)
- **cli**: add `ssss.__main__` entry point for `python -m ssss` invocation

### Fix

- **md**: resolve double Markdown conversion bug corrupting lists and fenced code blocks
- **build**: filter staticjinja parameters to isolate custom ssss CLI options

### Docs

- **readme**: add `uvx` and `uv tool` installation and execution instructions

### Tests

- **coverage**: achieve 100% statement coverage across all core modules (60 tests)

## v1.2.0 (2026-03-05)

### Feat

- **scaffold**: add --scaffold, --no-seo, --no-sitemap, --no-feed, --no-llm flags
- **scaffold**: add Pico CSS CDN to base.html template
- **cli**: add --version / -v flag
- **ci**: upload coverage to Codecov and add badge to README

### Fix

- **ci**: disable branch ruleset to allow release workflow to push bump commit
- **init**: write starter content into scaffold files on --init
- **ci**: exit gracefully when no commits found for cz bump

## v1.1.0 (2026-03-05)

### Feat

- **ci**: add PyPI publish workflow using Trusted Publishers (OIDC)

### Fix

- **deps**: resolve security vulnerabilities in jinja2 and zipp

## v1.0.0 (2023-04-19)

### Added

- Initial stable release
- CLI entry point `ssss` with `--init` and `--config` flags
- YAML configuration (`ssss.yml` / `ssss.yaml`) with site-wide variables
- Jinja2 template rendering via `staticjinja`
- Markdown content support with meta variable extraction
- Default file structure generation on `--init`
- Config search order: CWD first, then `~/.ssss/`
- Template naming convention: `__<stem>.j2` per content file, `default.j2` as fallback

[v1.3.0]: https://github.com/the-commits/super-simple-static-site/compare/v1.2.0...v1.3.0
[v1.2.0]: https://github.com/the-commits/super-simple-static-site/compare/v1.1.0...v1.2.0
[v1.1.0]: https://github.com/the-commits/super-simple-static-site/compare/v1.0.0...v1.1.0
[v1.0.0]: https://github.com/the-commits/super-simple-static-site/releases/tag/v1.0.0
