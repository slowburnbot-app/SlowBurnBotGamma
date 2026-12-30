---
id: 201
title: Full review of the dynamic seed pool
task: 0201-full-review-dynamic-seed-pool
repo: ~/projects/SlowBurnBot
branch: main
status: open
created: 2026-12-30
updated: 2026-12-30
---

## Goal

Do a full review of the "dynamic seed pool" feature (`account_group_mode` = `pool`):

- Examine how it works now.
- Check the results of its use so far.
- Decide if the current system works, or if we should make a new or better system.

The result is a recommendation to the user: keep, tune, or replace. This item does not include the
change to the code.

## Context

The user asked for this review on 2026-12-30, after a check of the run logs. Nothing is changed in
the code. Item #167 (due 2026-12-29, open) checks a part of the same data: the follow-back of the
Similar follows by seed, and the new likers targets.

### Facts from 2026-12-30

- Accounts in pool mode: `marketalleygin`, `theburleybar`, `thistlefinchdistillery`,
  `timeforashifty`, `triagespirits`, and since 2026-12-30 09:37 EST `cardellinospirits` (15 typed
  accounts, before that `manual` with 7). `shotandbottle` is `manual` with an empty account group.
- `theburleybar` does only likes since 2026-12-30, after an Instagram lock on 2026-12-29. It gives
  no new seed data for now.
- Follow-back of the completed follows, `follow_date` from 2026-09-01, by the origin of the seed:

| Account | Action | Seed origin | Completed | Followed back | Rate |
|---|---|---|---|---|---|
| `marketalleygin` | likers | discovered | 1620 | 174 | 10.7 % |
| `marketalleygin` | likers | manual | 54 | 7 | 13.0 % |
| `timeforashifty` | likers | discovered | 77 | 18 | 23.4 % |
| `timeforashifty` | likers | manual | 1303 | 265 | 20.3 % |
| `thistlefinchdistillery` | likers | manual | 230 | 84 | 36.5 % |
| `cardellinospirits` | likers | typed list, no pool | 287 | 72 | 25.1 % |
| `triagespirits` | similar | discovered | 67 | 5 | 7.5 % |
| `triagespirits` | similar | manual | 135 | 31 | 23.0 % |
| `theburleybar` | similar | manual | 119 | 26 | 21.8 % |

- For comparison, `suggested[accounts]` has 61 % to 78 % on each account.
- The pool of `triagespirits` moves off topic. 8 of its 9 first typed seeds rest for 30 days. The
  active discovered seeds include `starfurniturewv` (0 of 37 followed back, the rate rule leaves it
  out), `umparksnrec`, `sevenoaksgrandholland`, and `tasteofpuebla`. Discovery then uses such seeds
  as parents: `puddlerskitchenbridgeport` gave 4 seeds on 2026-12-22.
- The pool of `triagespirits` still finds people: 7 of 8 sessions from 2026-12-23 to 2026-12-30
  reached the follow target of `follow[similar]`.
- Seed rows on 2026-12-30 (active / not active / discovered): `triagespirits` 13 / 20 / 24,
  `marketalleygin` 16 / 18 / 25, `thistlefinchdistillery` 22 / 0 / 0, `timeforashifty`
  18 / 16 / 10, `theburleybar` 12 / 5 / 0.

### How to count follow-back

- Count only rows with `follow_back IS NOT NULL` (the server calls them complete). The other rows
  are skipped candidates or follows with no result yet. A count of all rows gives a rate that is
  much too low (this error occurred on 2026-12-30).
- The result is known only at unfollow time, so the data of a new seed comes about 1 month late.

## Decisions

- The review gives a recommendation first. The user decides before any code change.
- Earlier decisions that the review can question (from #155, 2026-12-15): no topic check for the
  discovered seeds, and no "proven seeds first" feature.

## Dead ends

None.

## Plan

1. [ ] Read how the feature works now: `bot-client/burnBot_seeds.py`, `app/services/follow_seeds.py`, and the seed parts of `docs/bot-client-design.md`. Write a short description of the life cycle: import, selection, rest, rate rule, discovery, delete.
2. [ ] Read the open steps of `.agents/plans/0167-check-similar-and-likers-follow.md`, and use its results if they are there.
3. [ ] Measure the results for each account and action: follow-back by seed and by seed origin, the time from discovery to the first known result, the saturation, and the share of sessions that reach the follow target.
4. [ ] Compare pool mode with the manual list and with `suggested[accounts]`. Compare each account before and after its change to pool mode, where the data permits it.
5. [ ] Check the discovery quality: which discovered seeds are off topic, from which parent they came, and how many generations they are from a typed seed.
6. [ ] Decide if the current system works, with the reasons and the limits of the data.
7. [ ] If it does not work well, compare the options (tune the rules, a topic check, typed or proven seeds as the only parents, a shared seed list for all accounts, a different system) with cost and risk.
8. [ ] Give the user the recommendation, and ask for a decision.

## Key files

- `bot-client/burnBot_seeds.py` (constants, `load_seed_pool`, `pick_seed`, `rate_skip_reason`, `SeedBook`, `maybe_discover_seeds`)
- `bot-client/burnBot_followGroup.py` and `bot-client/burnBot_followEngagers.py` (the 2 users of the pool)
- `bot-client/burnBot_followFilter.py` (the filter of the candidates)
- `app/services/follow_seeds.py` and `app/models/follow_seed.py`
- `docs/bot-client-design.md` (seed pool, seed life cycle, rate rule)
- `docs/run-log-review.md` (run logs and read-only SQL)
- `tests/test_seed_logic.py` and `tests/test_follow_seed_service.py`
