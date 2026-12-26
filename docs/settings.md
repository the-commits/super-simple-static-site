# Settings

`ssss.yml` is for the whole site, and is the only YAML file. What is about one page is said in the
[front matter](pages.md#front-matter) of that page.

The file can't be empty, but every setting can be left out. `site` holds what the templates show, and the rest says how ssss
builds:

```yaml
source: text
output: public
data: .*\.(md|markdown)$
clean_urls: yes
site:
  title: My Site
  url: https://example.com
```

| Setting | Without it | What it does |
|---|---|---|
| `source` | `site/source` | The directory with the pages |
| `output` | `site/build` | The directory where the site is built. It is emptied before every build |
| `data` | `.*\.md$` | Which files become pages, as a [regular expression](https://docs.python.org/3/library/re.html#regular-expression-syntax) for the name with its directories, such as `blog/my-post.md`. The one above also takes `.markdown`. Files that it leaves out keep their names, and are built as any other text |
| `encoding` | `utf8` | The encoding of the files that ssss reads and of the pages it writes, such as `latin-1`. A letter that it lacks stops the build, also when it comes from the name of a page without `Title` in a list |
| `followlinks` | `yes` | `no` leaves out directories that are symbolic links |
| `clean_urls` | `no` | `yes` leaves out `.html` in addresses, for a web server that also answers without it |
| `dates` | off | Which [dates](dates.md#automatic-dates) ssss writes in the posts: `published` and `updated`, with `yes` or `no` for each |
| `agent_ready` | `no` | `yes` adds [files for AI agents](agent-ready.md) to every build, as `--agent-ready` does for one (beta) |
| `plugins` | none | [Plugins](plugins.md) that add to the site or change how it is built (beta) |
| `images` | off | `lazy: yes` lets [images](pages.md#images) wait until they are seen, and `sizes: yes` makes smaller copies of them |
| `site` | | See below |

ssss warns about any other name, such as `folowlinks`, since it does nothing. A name that starts with `x-` gives no warning: it is
for a part that you use in other places in the file, with a YAML anchor.

`source` and `output` start from the directory where you run ssss, also when `--config` names a file somewhere else.

## `site`

| Setting | What it is |
|---|---|
| `title`, `description` | The name of the site and what it is about. A page without its own gets these. Without `title`: *Site Name* |
| `author`, `email` | Who writes it |
| `url` | The address of the site, without a directory after the host. Without it: `http://localhost:8000`, so set it before you publish |
| `language` | The language of the pages, as a [code](https://www.w3.org/International/questions/qa-choosing-language-tags) such as `sv`, for screen readers and translation. Norwegian needs quotes: `"no"`. Without them, YAML reads it as false |
| `blog_url` | Where the blog is published. With `/articles`, `site/source/blog/my-post.md` becomes `/articles/my-post.html`, and the files stay in `blog/`. Link to the blog with `{{ blog_url }}/`. Without it: `/blog` |
| `breadcrumbs` | `yes` shows [breadcrumbs](breadcrumbs.md) |
| `seo` | `no` leaves out the tags for search engines and social media, as `--no-seo` does for one build |
| `image`, `image_alt`, `twitter`, `fediverse`, `icon` and more | [Social media previews](social-media.md) |
| `content_signal` | What [AI agents](agent-ready.md) may use the site for |

Names of your own work too. With `favourite: Tea`, `{{ site.favourite }}` is *Tea* in every page and template.
