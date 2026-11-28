# D10: Hostname sentence in the Apple TV install section

Status: done in docs. Not checked against a real Apple TV.

## What was done

- docs/apple-tv.md, "Install from the server": the sentence about a refused pairing said a hostname change can cause it, which is too broad now. It now says a hostname change can cause a refusal only for a pairing made by an earlier SideDrop, one that did not store `host_identifier` in the pairing record, and that pairing again stores it.

## Checked

- tvpair.keep_host_identifier adds host_identifier to the record only if it is missing, and pair_child calls it after pairing.
- The B33 journal (journal/2026-11-28-B33-host-identifier/README.md) says the same: records paired before B33 lack host_identifier, and new pairings get it.

## Failed attempts

None.

## Not verified

- Behaviour on a real Apple TV: a hostname change after a fresh pairing, or a refusal of an older record as the new wording describes it. This needs the physical Apple TV, the same gap B33 recorded.
