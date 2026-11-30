# B37: Home Screen app status bar is not black

## What was done

- Cause: `theme()` in THEME_BOOT (app.py) set the page's `theme-color` to the palette's colour. iOS 26 tints the
  status bar of a Home Screen app with `theme-color`, even when `apple-mobile-web-app-status-bar-style` is `black`.
  The manifest's `theme_color` was also a blue (#597498).
- iFizBox is a native shell around its web app, so its status bar is painted by the shell. Its manifest and meta
  are not where the black comes from. So the fix is in the page.
- Fix (app.py): `theme()` sets `theme-color` to `#000` when the page runs as the Home Screen app. The test is
  `navigator.standalone` (iOS) or `matchMedia("(display-mode: standalone)")`. In a Safari tab the palette's colour
  stays, so Safari's top bar still matches the theme. `data-palette` is unchanged in both cases.
- The manifest's `theme_color` is now `#000000`.
- test_app.py: the node run of the boot script now takes a third value per case: standalone through
  `navigator`, or through the display-mode media query. Four standalone cases (Classic, Sepia, Gunmetal, Nord) give
  `#000`, and `data-palette` stays the palette. The manifest's `theme_color` is checked as `#000000`. The test gate
  passes.

## Check

`check.py` runs headless Chromium through playwright on the demo data from docs/readme_shots.py.

- Safari tab: Classic gives `#4f698b`, Sepia gives `#7a5c36`, Nord gives `#2e3440`.
- With `navigator.standalone` set to true, the page gives `#000`.

Chromium's CDP `Emulation.setEmulatedMedia` with `display-mode: standalone` did not take. `matchMedia` stayed false
in that run. So the media-query path was checked only by the node test.

No screenshot was taken. A desktop browser draws no iOS status bar, so a picture would not show the change.

## Tried

- Chromium's CDP display-mode emulation did not switch `matchMedia` to standalone. The check uses the
  `navigator.standalone` stub instead, and the node test covers the media query.

## Not verified

- The real status bar on an iOS 26 Home Screen app. The iPhone 7 test phone runs iOS 15.8.8, which does not tint the
  Home Screen app's status bar from `theme-color`. So it cannot show the bug or the fix.
- Next: open SideDrop from the Home Screen on an iOS 26 iPhone and check the status bar is black in every theme.
