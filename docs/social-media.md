# Social media previews

The scaffold's `base.html` writes the Open Graph and Twitter tags that decide how a shared link looks. Title,
description, address and site name are filled in already. The image is not: a site without one gets a plain preview.

Set the defaults for the whole site in `ssss.yml`:

```yaml
site:
  image: /static/preview.png
  image_alt: A red door in a white wall
  image_width: 1200
  image_height: 630
  locale: en_US
  twitter: yourhandle
```

A page can replace any of them in its frontmatter:

```markdown
Title: My Post
Image: /static/my-post.png
Image_alt: Three horses by a river
```

| Key | Notes |
|---|---|
| `image` | A path in the site or a full address. JPG or PNG, 1200 x 630 pixels, preferably under 1 MB |
| `image_alt` | What the image shows, under 125 characters. The site's text is not used for a page's own image |
| `image_width`, `image_height` | The size of the image in pixels. Set them again for a page image of another size |
| `locale` | Language and region. `en_US` unless `language` is set to something else than `en` |
| `twitter` | The site's account on X, with or without `@` |

A page with a `Date` is described as an article, all others as part of a website. Good lengths are 50-60 characters for
a title and 110-160 for a description.

`--scaffold --no-seo` leaves all of these tags out.
