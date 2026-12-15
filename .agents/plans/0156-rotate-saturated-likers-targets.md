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

- Found on 2026-12-15 in a review of the run logs of the last 100 hours, from a session in
  `~/services/slowburn`.
- `thistlefinchdistillery`: the run logs warn "consider rotating target accounts" for
  `taproomspringhouse` (82 % saturated, 45 of 55 entries already followed, 2026-12-15),
  `single_prop`, and `kinseywhiskey`. The account has no rows in `follow_seeds`. It looks like it
  uses the manual list, where the bot does not rest a saturated target (see item #87). The bot
  only shows the warning.
- `timeforashifty` uses the seed pool. On 2026-12-15 the bot rested `taproomspringhouse` for 30
  days ("saturated 99% then 100%"). 7 manual seeds rest until 2027-01. Of the active manual seeds,
  6 had a last saturation of 83 % or more: `drinkjimmyjuice` (89), `noble_lee` (90),
  `riekerbottleworks` (98), `beerfridgelanc` (83), `kinseywhiskey` (94), and
  `steadfast_screen_printing` (100).
- The 2 accounts share some targets (`taproomspringhouse`, `kinseywhiskey`).
- No uncommitted changes in this repo for this item.

## Decisions

None.

## Dead ends

None.

## Plan

1. [ ] On the website, add new targets to the likers list of `thistlefinchdistillery`, and replace `taproomspringhouse`, `single_prop`, and `kinseywhiskey`.
2. [ ] On the website, add new manual seeds for `timeforashifty`.
3. [ ] Find why `thistlefinchdistillery` has no rows in `follow_seeds`, and decide if it moves to the seed pool, which rests saturated seeds by itself.
4. [ ] After 1 week, check the saturation warnings of both accounts in the run logs.

## Key files

- `bot-client/burnBot_seeds.py` (`load_seed_pool`, the rest rules)
- `bot-client/burnBot_followEngagers.py` (`group_mode`, about line 293)
- `docs/run-log-review.md` (fetch the run logs and run SQL)
