# Browsers

A new site from `--scaffold` works in every browser version that its vendor still gives security updates. The oldest
ones are listed in [`.browserslistrc`](../.browserslistrc).

| Browser | Versions |
|---|---|
| Chrome, Edge, Opera, Vivaldi | The current ones, also on Android |
| Firefox, Zen | The current ones, and Firefox ESR 115 for older Windows and macOS |
| Safari and other WebKit browsers | 15.6 and later, also on iOS |
| Ladybird | The current alpha |
| Lynx | The current one, as text |

[Blades CSS](https://github.com/open-sveti/blades) itself is written for browsers from mid-2024. The scaffold's copy is
rewritten with `scripts/lower-css`, so that the colours, the dark theme and the layout also work in the older ones.

A few things can't be rewritten, and are plainer in Firefox ESR 115. The scaffold doesn't use any of them:

- highlighted borders of search fields and button groups with focus
- floating labels, unless they have the class `has-float-label`
- animated popovers and dialogs
- the pointer over checkbox labels, and links with an icon in an `<i>`

## How it is tested

The workflow `browsers.yml` opens a new site in Chrome (also on Android), Edge, Opera, Firefox, Firefox ESR 115,
Ladybird and Lynx, when the scaffold changes and every week. It also starts `safari.yml`, which does the same in Safari
when GitHub has a Mac to spare. Safari isn't one of the checks of a pull request: look for its result under *Actions*. It uses [Selenium](https://www.selenium.dev), and compares
the colours of both themes, the layout and the headings. Vivaldi and Zen use the same engines as Chrome and Firefox, and
are not tested on their own. Neither are Safari 15 and 16, which can't be installed there: a WebKit from the same time as
Safari 15.4 was tried by hand when the stylesheet was first rewritten.

Check a site of your own the same way. It needs the scaffold's Blades CSS, or another stylesheet with the same theme
colours given with `--stylesheet`, and a `<main>` on every page:

```bash
poetry install --with browsers
poetry run scripts/check-browser --dir site/build --browser firefox
```
