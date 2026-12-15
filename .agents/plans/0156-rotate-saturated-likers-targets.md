---
id: 156
title: Rotate saturated likers targets
task: 0156-rotate-saturated-likers-targets
repo: ~/projects/SlowBurnBot
branch: main
status: open
created: 2026-12-15
updated: 2026-12-15
---

## Goal

Give `thistlefinchdistillery` and `timeforashifty` new targets for the action
`account list [likers]`, so that the action finds new accounts to follow.

## Context

- Found on 2026-12-15 in a review of the run logs of the last 100 hours. `thistlefinchdistillery`
  had saturation warnings for `taproomspringhouse` (82 %), `single_prop`, and `kinseywhiskey`.
  `timeforashifty` had 6 active seeds with a last saturation of 83 % or more: `drinkjimmyjuice`,
  `noble_lee`, `riekerbottleworks`, `beerfridgelanc`, `kinseywhiskey`, `steadfast_screen_printing`.
- Done on 2026-12-15 (about 18:30 EST), in the production table `account_settings`. No deploy or
  client restart is necessary:
  - `thistlefinchdistillery`: in `account_group`, `dipco1978` replaced `taproomspringhouse`,
    `ourtownbrewery` replaced `single_prop`, and `thebreadpedaler` replaced `kinseywhiskey`
    (22 targets). `account_group_mode` changed from `manual` to `pool`.
  - `timeforashifty`: `wackerbrewingco`, `stollandwolfetastingroom`, and `stollandwolfewhiskey`
    added to `account_group` (24 targets). The mode was `pool` before.
- Not checked yet: the bot makes the `follow_seeds` rows from the typed targets at the next run
  of each account (from 2026-12-16). Nobody checked that the 6 new targets still post with
  visible like counts.
- Not done: the check after 1 week (step 4).
- No uncommitted changes for this item.

## Decisions

- 2026-12-15 (the user): the new targets come from our follow-back data. Follow-back when they
  were measured: `dipco1978` 48 %, `ourtownbrewery` 43 %, `thebreadpedaler` 37 % (on
  `theburleybar`); `wackerbrewingco` 57 %, `stollandwolfetastingroom` 56 %,
  `stollandwolfewhiskey` 46 % (on `thistlefinchdistillery`). Some of the data is from 2025 and
  from followers mining.
- 2026-12-15 (the user): the 3 targets for `timeforashifty` are also targets of
  `thistlefinchdistillery`. Some people can get a follow from both accounts. The alternatives
  with no overlap were `libertypolespirits`, `lancasterdistilleries`, and `pourmansbrewingco`
  (34 to 35 %).
- 2026-12-15 (the user): `thistlefinchdistillery` moves to the seed pool, because the pool rests a
  saturated seed for 30 days by itself.

## Dead ends

None.

## Plan

1. [x] Replace `taproomspringhouse`, `single_prop`, and `kinseywhiskey` in the likers targets of `thistlefinchdistillery`. Done 2026-12-15.
2. [x] Add new targets for `timeforashifty`. Done 2026-12-15.
3. [x] Find why `thistlefinchdistillery` has no rows in `follow_seeds`, and decide if it moves to the seed pool. Done 2026-12-15: it was in `manual` mode; it is in `pool` mode now.
4. [ ] After 1 week (2026-12-22), check both accounts in the run logs and in `follow_seeds`: the typed targets became seeds (22 rows for `thistlefinchdistillery`), discovery did not add unexpected seeds, each of the 6 new targets gave likers follows (no "no likes dialog" or "no likes link" on every post), and the saturation is lower. Replace a new target that gives nothing.

## Key files

- `bot-client/burnBot_seeds.py` (`load_seed_pool`, the rest rules)
- `bot-client/burnBot_followEngagers.py` (`group_mode`, about line 293)
- `docs/run-log-review.md` (fetch the run logs and run SQL)
