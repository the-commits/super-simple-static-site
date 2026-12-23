# Browsers

A new site from `--scaffold` works in every browser version that its vendor still gives security updates. The oldest
ones are listed in [`.browserslistrc`](../.browserslistrc).

| Browser | Versions |
|---|---|
| Chrome, Edge, Opera, Vivaldi | The current ones |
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

Chromium, Firefox, WebKit, Ladybird and Lynx are tested. Edge, Opera, Vivaldi and Zen use the same engines and are not
tested on their own.
