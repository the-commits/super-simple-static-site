# Commands

`ssss` builds the site that `ssss.yml` in the same directory describes. It can also be called `ssss.yaml`. If there is none, ssss
looks in `~/.ssss/`. `ssss --help` shows the flags.

| Flag | What it does |
|---|---|
| `--scaffold` | Create config, directories, and starter files, then build |
| `--init` | Create config and directories only |
| `--serve [PORT]` | [Show the site while you write](getting-started.md#look-at-it-while-you-write), at <http://localhost:8000> or another port, without building it |
| `--config`, `-c` | Path to a configuration file |
| `--read-only` | Build without writing [dates](dates.md) in the pages, for a server that builds what others commit |
| `--agent-ready` | (beta) Also write [files for AI agents](agent-ready.md) |
| `--convert-dates` | Move the [dates](dates.md) that ssss 3.7.0 kept in `ssss.dates.yml` to the pages, without building |
| `--customize [FILE]` | Copy one of ssss's [templates](templates.md) to the site, to change it. Without a name: list them |
| `--no-seo` | Omit SEO meta tags ([older sites](templates.md#sites-made-before-360) need a change). With `--scaffold`, also from later builds (`seo: false` in `ssss.yml`) |
| `--no-llm` | Omit `llms.txt` |
| `--no-feed` | Omit the RSS feed |
| `--no-sitemap` | Omit `sitemap.xml` |
| `--version`, `-v` | Print the version and exit |
| `--help`, `-h` | Show help and exit |

With another name or place for the settings: `ssss --config path/to/custom.yml`. Paths in it are still counted from the directory where you
run ssss.

## Files that every build writes

| File | What it is |
|---|---|
| `sitemap.xml` | The pages of the site, with `changefreq` and `priority` for each |
| `rss.xml`, `feed.xml` | The feed of the posts: the pages directly in `blog/`, and others with a `Date`. The two files are the same |
| `llms.txt` | A summary of the site for AI models. It starts with a byte order mark, so that browsers show it as UTF-8 |
| `robots.txt` | Says that everything may be read, and where the sitemap is |

A file of your own with one of these names in `site/source/` is used instead.
