# B35: Pair Apple TV page shows its PIN form and empty message box before pairing

## What was done

- The Pair Apple TV page (/admin/apple-tvs/pair) showed two things before any pairing started: a Pair button for the
  PIN form, and an empty white message box. Both should be hidden until the pairing reaches that step.
- Cause: the PIN form (`<form class="c mg" data-pin hidden>`) and the message box (`<p class=c data-msg hidden>`) have
  the hidden attribute. The shared page CSS rule `.c{...display:flex...}` in app.py overrode the browser's default
  `[hidden]{display:none}`, so both showed.
- Fix: one rule, `.c[hidden]{display:none}`, right after the `.c{...}` rule in the shared CSS in app.py. Any `.c` card
  with the hidden attribute is now hidden. Its specificity is higher than `.c` and `.mg`.
- The page's script already toggles `pin.hidden` and `msg.hidden`, so nothing else changed.
- Screenshot: pair-after.png in this folder. It is headless Chromium at 402x874 (2x), admin logged in, nothing paired.
  The page shows only the instructions card, Find Apple TVs, Paired ("No Apple TVs paired yet.") and Manage Apple TVs.
  The computed display of the PIN form and the message box is `none` for both.

## Tried and changed

- Chose `.c[hidden]` over a global `[hidden]{display:none!important}`. The rule is smaller, and a global !important
  rule could change other elements that animate out before they are hidden, such as layers closed with an animation.
- The screenshot came from a throwaway script in the session scratchpad. The app ran locally with a temporary data
  folder and App Store Connect stubbed. The script is not kept in the repo.

## Tests

test_app.py asserts that the Pair page has both hidden elements, that it has the `.c[hidden]{display:none}` rule, and
that the rule comes after the `.c{padding` rule. The gate passes (to be run by `done`).

## Not verified

- The page on a real iPhone Safari. No device was used. The rule is plain CSS, so Safari should behave the same.
- The PIN form appearing once a pairing reaches the PIN step. It was not clicked through in the browser, as that needs
  an Apple TV on the network. The test client covers the state machine.
