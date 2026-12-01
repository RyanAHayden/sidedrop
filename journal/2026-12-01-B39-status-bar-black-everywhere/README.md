# B39 Status bar black in a Safari tab too

Next: none.

## What I did
- `THEME_BOOT` in app.py: theme() now sets theme-color to `#000` always; dropped the B37 standalone branch and the
  `THEME_COLORS` table it read.
- Static `<meta name=theme-color>` in `PAGE` (home page head) and `PREVIEW_PAGE` (the invite preview head) changed
  from `#4f698b` to `#000`.
- The palettes' third field (top-bar colour) is now unused; left in place with a comment saying so, so no other
  task's palette edits clash. It could be removed in a tidy-up.
- test_app.py: the node boot-script cases now expect `#000` in a Safari tab for every palette (the B37 standalone
  cases still expect `#000`); a new static check asserts every theme-color tag in PAGE, PREVIEW_PAGE and the served
  home page is `#000`, and the boot script has no THEME_COLORS, no standalone check and no palette colour.

## Tried and failed
- Nothing.

## Not verified
- Safari on an iPhone (tab and Home Screen app): not checked on a device in this run; the test runs the boot
  script in node with a fake `navigator.standalone` / display-mode match instead.
