# B40 iFizBox tile opens ifizbox.com

The home page's iFizBox tile (next to GitHub) opened the in-app iFizBox page; it now links to https://ifizbox.com
with target=_blank rel=noopener. test_app.py asserts the tile's href and target, and that the tile no longer calls go('ifizbox').

**Not verified**: tapping it on an iPhone (Safari tab or Home Screen app); the test checks the markup only.
