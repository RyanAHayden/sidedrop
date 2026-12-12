# Merge health, 2026-12-12 (R4)

The run's check (09:54) found three things off. None is in sidedrop (its run: 0 landed, no repairs).

| Where | Off | Recommended | Decision |
|---|---|---|---|
| iFizBox | 2 failures got past the picked tests | `[run] full_gate_every = 5` | Not queued. The 34 repairs are gate failures the gate caught, so a fuller gate would not cut them. Revisit if misses recur. |
| iFizBox | 34 repairs, 8 evictions in a day | Look at why merges fail the gate | **Chosen.** |
| lumen | Run stopped with B5 finished and waiting 17 h | Start the run again | Not a task: a person starts it (`agent-runner` in lumen). |

## What iFizBox's run.log shows (2026-12-12, 00:47 to 04:54)

Repairs come from parallel tasks colliding on shared limits, not from flaky tests:

- the startup module cap (124): B629, B631 each added a module;
- compiled shared assets (`AssetsLite.car`): T125 dropped F528's sets;
- tests pinning old CSS or layout (B41 padding, B630 `.qr-retry`, B627 dark tokens);
- batches of 7 to 8 tasks failing together, each repaired in turn.

## Follow-up to queue in iFizBox

`agent-runner plan add` refuses from this slot (it only writes to sidedrop), so the task is not filed. Text for it:

R (normal, files plan/merge-causes.md): Merge health on iFizBox: group the day's repairs and evictions from run.log by cause and name the changes that stop parallel tasks colliding (module cap headroom, one owner for compiled assets, tests that pin looks); queue each.
