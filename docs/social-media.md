# Social media previews

The [template](templates.md) `base.html` writes the Open Graph and Twitter tags that decide how a shared link looks. Title,
description, address and site name are filled in already. The image is not: a site without one gets a small, plain
preview. `ssss.yml` has empty settings for it to fill in.

Set the defaults for the whole site in `ssss.yml`:

```yaml
site:
  image: /static/preview.png
  image_alt: A red door in a white wall
  image_width: 1200
  image_height: 630
  locale: en_US
  twitter: yourhandle
  fediverse: you@example.social
  me: https://example.social/@you
  icon: /static/icon.svg
  touch_icon: /static/icon.png
```

A page can replace any of them except the icons in its [front matter](pages.md#front-matter):

```markdown
Title: My Post
Image: /static/my-post.png
Image_alt: Three horses by a river
```

| Key | Notes |
|---|---|
| `image` | A path in the site or a full address. JPG or PNG, 1200 x 630 pixels, preferably under 1 MB |
| `image_alt` | What the image shows, under 125 characters. The site's text is not used for a page's own image |
| `image_width`, `image_height` | The size of the image in pixels. The site's size is not used for a page's own image |
| `locale` | Language and region. `en_US` unless `language` is set to something else than `en` |
| `twitter` | The site's account on X, with or without `@`. With it, use quotes: `"@me"` |
| `fediverse` | The author's account on Mastodon, `name@server`. Mastodon names the author under links to the page |
| `me` | The address of the owner's profile, or a list of them. Lets Mastodon verify the link to the site in the profile |
| `icon` | The icon in browser tabs, preferably SVG |
| `icon_sizes` | The size of an icon that isn't SVG, e.g. `32x32` |
| `touch_icon` | The icon on a phone's home screen, a PNG of 180 x 180 pixels |

A page with a `Date` is described as an article with that publishing date, and with its `Updated` date. All others are part
of a website. The filter `iso_moment` writes [dates](dates.md) the way the tags need them. Good lengths are 50-60
characters for a title and 110-160 for a description.

Mastodon only names the author when the site is on the list under *Preferences, Public profile, Verification*. It verifies
`me` when the site is added, or removed and added again, as a link in the profile.

`url` must be the site's public address, since previews need full addresses. `--no-seo` leaves out all of
these tags except the icons and `me`.
