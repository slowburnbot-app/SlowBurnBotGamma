---
id: 155
title: Similar seed discovery adds unrelated accounts
task: 0155-similar-seed-discovery-adds-unrelated
repo: ~/projects/SlowBurnBot
branch: main
status: open
created: 2026-12-15
updated: 2026-12-15
---

## Goal

Stop the seed discovery of `follow[similar]` from adding accounts that have no relation to the
account. Make `triagespirits` get follows from its Similar targets again.

## Context

- Found on 2026-12-15 in a review of the run logs of the last 100 hours (45 sessions, all
  complete, 0 failure records), from a session in `~/services/slowburn`.
- On 2026-12-11, discovery added 5 seeds to `triagespirits` with the origin
  `similar:bluebirddistilling`: `appletv`, `a24`, `nflonfox`, `mid_atlantic_egg_council`, and
  `marvelstudios`. `starfurniturewv` (origin `similar:faberspirits`, 2026-11-27) is also active.
  The Similar list of Instagram for `bluebirddistilling` gave big media and sports accounts.
- Discovery runs in pool mode when fewer than 10 seeds are active (`POOL_FLOOR = 10`,
  `maybe_discover_seeds` in `bot-client/burnBot_seeds.py`). On 2026-12-15, 9 seeds of
  `triagespirits` rest until 2027-01 (saturated, or no candidates). 13 seeds are active, and 6 of
  them are the unrelated accounts above.
- Result in the run logs: most Similar targets give 0 follows. Examples: `[0/3]` for `nflonfox`
  and `bluebirddistilling` (2026-12-15), `[0/3]` for `marvelstudios` (2026-12-14), and `[0/2]` for
  `a24` (2026-12-11). Most candidates are `in database` or `too_big`.
- `usbgphilly` had "no Similar accounts panel found" on 2026-12-15. It now rests until
  2027-01-14 ("no candidates, 2 uses in a row").
- `timeforashifty` also has seeds from discovery (origin `similar:robertjreed` and
  `similar:steadfast_screen_printing`), for example `theerickfreemanshow` and `oopsmile.cafe`.
- Item #87 (verify the similar follow filter, due 2026-12-18) checks the follow-back of the
  Similar follows. This item is about the choice of the seeds.
- No uncommitted changes in this repo for this item.

## Decisions

None.

## Dead ends

None.

## Plan

1. [ ] Remove or retire the unrelated seeds of `triagespirits` (`appletv`, `a24`, `nflonfox`, `mid_atlantic_egg_council`, `marvelstudios`), and check `starfurniturewv`.
2. [ ] Read `maybe_discover_seeds` in `bot-client/burnBot_seeds.py`, and find why it accepts these accounts from the Similar list.
3. [ ] Decide a rule that a new seed must pass (for example a follower limit for the seed, or a check against the topic of the account), then add it to discovery.
4. [ ] Check the seed pool of `timeforashifty` for the same problem.
5. [ ] After the change, check the run logs: the follow count of `follow[similar]` for `triagespirits`, and the origin of each new seed.

## Key files

- `bot-client/burnBot_seeds.py` (`load_seed_pool`, `maybe_discover_seeds`, `POOL_FLOOR`)
- `bot-client/burnBot_followGroup.py` (the Similar target loop, about line 640)
- `app/models/follow_seed.py` (`origin`, `active`, `cooldown_until`, `retire_reason`)
- `docs/run-log-review.md` (fetch the run logs and run SQL)
