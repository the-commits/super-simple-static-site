# Browsers

A new site from `--scaffold` works in every browser version that its vendor still gives security updates. The oldest
ones are listed in [`.browserslistrc`](../.browserslistrc).

| Browser | Versions |
|---|---|
| Chrome, Edge, Opera, Vivaldi | The current ones, also on Android |
| Firefox, Zen | The current ones, and Firefox ESR 115 for Windows 7 to 8.1 and macOS 10.12 to 10.14, until March 2027 |
| Safari and other WebKit browsers | 15.6 and later, also on iOS: the iPhone 6s and 7 got their last update in 2026 |
| Ladybird | The current alpha |
| Lynx | The current one, as text |

[Blades CSS](https://github.com/open-sveti/blades) itself is written for browsers from mid-2024. The copy in ssss is
rewritten with `scripts/lower-css`, so that the colours, the dark theme and the layout also work in the older ones.

A few things can't be rewritten, and are plainer in Firefox ESR 115. The templates of ssss don't use any of them:

- highlighted borders of search fields and button groups with focus
- floating labels, unless they have the class `has-float-label`
- animated popovers and dialogs
- the pointer over checkbox labels, and links with an icon in an `<i>`

## How it is tested

The workflow `browsers.yml` opens a new site in Chrome (also on Android), Edge, Opera, Firefox, Firefox ESR 115,
Ladybird and Lynx, when the templates change and every week. It also starts `safari.yml`, which does the same in Safari
when GitHub has a Mac to spare: a job that gets none within 15 minutes is cancelled. Safari isn't one of the checks of a
pull request, so look for its result under *Actions*. It uses [Selenium](https://www.selenium.dev), and compares
the colours of both themes, the layout and the headings. Vivaldi and Zen use the same engines as Chrome and Firefox, and
are not tested on their own. Neither are Safari 15 and 16, which can't be installed there: a WebKit from the same time as
Safari 15.4 was tried by hand when the stylesheet was first rewritten.

Check a site of your own the same way, from a copy of the repository of ssss. The site needs the [colour variables](templates.md#colours-sizes-and-fonts) of
ssss, or a stylesheet with Blades' theme colours given with `--stylesheet`, and a `<main>` on every page:

```bash
git clone https://github.com/the-commits/super-simple-static-site.git
cd super-simple-static-site
poetry install --with browsers
poetry run scripts/check-browser --dir PATH_TO_YOUR_SITE/site/build --browser firefox
poetry run scripts/check-serve --browser firefox           # write in a new site while it is shown
```
