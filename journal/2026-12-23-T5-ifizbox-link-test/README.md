# T5 Run the check F55 skipped: test asserting the iFizBox link in GET steps

## What I did

- F55 asked to replace the Apps tab's DOWNLOAD buttons for app files with iFizBox links.
- F55 found that iFizBox has no URL that saves a file from a URL, so the link could not be built.
- The person answered "No, keep DOWNLOAD: the download buttons work as they do now" (commits b44b1b1 and c86e182).
- So no iFizBox link exists in the GET steps. A test asserting one would assert behaviour that was decided against.
- T5 adds no code and no test. It ends as not-possible.

## What failed / tried

None.

## Not verified

None. Nothing to verify: the check's subject was not built.
