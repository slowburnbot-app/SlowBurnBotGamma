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

The result is a recommendation to the user: keep, tune, or replace. From 2026-12-30 the item also
includes the changes that the user approved (see Decisions).

## Context

The user asked for this review on 2026-12-30, after a check of the run logs. The review also did
the open checks of item #167, which is closed since 2026-12-30.

### State at the end of 2026-12-30

- Done: the review, the decision of the user, the code change (bot v1.233, commit `e136c67`), the
  release, the server sync (`current_bot_version` = 1.233), and the settings of `marketalleygin`
  and `triagespirits`.
- All 4 clients on nest started again on 2026-12-30 and run v1.233 (the user asked for the restart).
- The `.venv` on nest has the backend modules since 2026-12-30
  (`uv pip install --python .venv/bin/python -r requirements.txt`): all 160 tests pass.
- Not done: step 12 of the plan, the check of the discovery lines after 2 weeks of v1.233 (from
  about 2027-01-13).
- No uncommitted changes.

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

### Results of the review (2026-12-30, read-only SQL on production and the run logs)

- Supply: each `Follow[...]-Completed` line in the run logs from 2026-08-24 to 2026-12-30 reached its
  target, for all accounts and all seed actions (`likers-accounts`, `similar`). The rest of 30 days
  and the discovery keep the supply.
- Selection: the number of follows that a seed gets has no relation to its follow-back
  (correlation 0.04 for `marketalleygin`, -0.02 for `timeforashifty`, seeds with 20 or more results).
- Rate rule (v1.225): it left out 1 seed in all logs (`starfurniturewv`, 0 of 37, 11 runs in
  2026-12). In a pool with a rate of 10 %, a seed must have about 0 of 55 to sit out. The old rule
  (before v1.222) retired 17 discovered seeds of `marketalleygin` for good.
- Spread between the seeds of 1 account: real, but small. The better half of the seeds, selected
  after the fact, gives 14.4 % against 10.5 % (`marketalleygin`) and 24.9 % against 18.9 %
  (`timeforashifty`).
- Source type has the large effect: `suggested[accounts]` gives 61 % to 84 % each month. When its
  volume went up in 2026-11-23 (`marketalleygin` from about 3.5 to 8 follows for each session), its
  rate stayed (77 % to 72 %).
- Follow-back by generation (0 = typed seed): `marketalleygin` likers 13.0 %, 8.6 %, 8.1 %, 13.6 %,
  15.3 % (generation 0 to 4; generation 0 has 54 results only). `triagespirits` similar 23.0 %
  (generation 0), 8.3 % (generation 1, 5 of 60), no result yet for generation 2 and 3.
  `timeforashifty` likers 20.3 % typed, 23.4 % discovered (77 results).
- Discovery quality of `triagespirits`: about half of generation 1 is off topic
  (`starfurniturewv`, `manna_yorkbakery`, `moheganpacasino`, `caribbeanfishmarketvi`, and the 5
  junk seeds of 2026-12-11). Generation 3 has `umparksnrec` (a township parks department).
  All 25 discovered seeds of `marketalleygin` are Philadelphia food accounts, none is a gin account.
- Before and after pool mode: `timeforashifty` likers 20.4 % before (1290 results), 19.5 % typed and
  23.4 % discovered in the pool. `theburleybar` similar 19.8 % before, 27.3 % in the pool (33
  results). `triagespirits` similar 20.5 % before, 26.9 % typed and 7.5 % discovered in the pool.
  `thistlefinchdistillery` has no result in the pool yet (81 follows from 2026-12-16).
- The time from follow to result (median): 7 days (`cardellinospirits`, `shotandbottle`,
  `triagespirits`), 13 to 14 days (`marketalleygin`, `thistlefinchdistillery`, `timeforashifty`),
  29 days (`theburleybar`). The "about 1 month" in the docs is correct only for `theburleybar`.
- `triagespirits` has `account_group_mode` = `manual` and 19 typed accounts since 2026-12-30
  (`account_settings.updated_at`). The "Facts from 2026-12-30" above say `pool`. In `manual` mode
  no seed rests and the 33 seed rows are not in use.
- `cardellinospirits` (pool since 2026-12-30) has no seed rows yet.

### Results of the checks of item #167

- Similar follow-back (#87): the "old 0 to 7 %" is not in the data. Before 2026-11-20:
  `theburleybar` 13 of 73 (18 %), `triagespirits` 11 of 57 (19 %). From 2026-11-20 to 2026-12-15:
  `theburleybar` 13 of 46 (28 %), `triagespirits` 21 of 125 (17 %). From 2026-12-16:
  `triagespirits` 4 of 20. The filter gave no clear change. `theburleybar` made its last Similar
  follow on 2026-12-05.
- Similar by seed (`triagespirits`): `noble_lee` 13 of 15, `usbgphilly` 8 of 25, `single_prop` 2 of
  38, `kinseywhiskey` 0 of 18, `starfurniturewv` 0 of 37, `penndistilling` 0 of 7.
- Likers targets (#156): `dipco1978` works (8 follows on 2026-12-17; 2 posts with no likes dialog).
  `stollandwolfetastingroom` works for both accounts. The pool did not select `ourtownbrewery` and
  `thebreadpedaler` (`thistlefinchdistillery`) or `wackerbrewingco` and `stollandwolfewhiskey`
  (`timeforashifty`) from 2026-12-16 to 2026-12-30: a new seed has the weight of the pool average,
  and each session uses 1 or 2 of 22 to 24 seeds. No target is known to give nothing.

### How to count follow-back

- Count only rows with `follow_back IS NOT NULL` (the server calls them complete). The other rows
  are skipped candidates or follows with no result yet. A count of all rows gives a rate that is
  much too low (this error occurred on 2026-12-30).
- The result is known only at unfollow time: 7 to 14 days after the follow for 6 accounts, 29 days for `theburleybar`.
- The status `private` is a candidate that the filter skipped, not a follow.

## Decisions

- The review gives a recommendation first. The user decides before any code change.
- 2026-12-30, user: do the recommendation. Keep the pool for rest and supply. Only typed seeds are parents of discovery. Move follows to `suggested users` where the seed rate is low (`marketalleygin` first). No topic check and no "proven seeds first".
- Earlier decisions that the review can question (from #155, 2026-12-15): no topic check for the
  discovered seeds, and no "proven seeds first" feature.

## Dead ends

None.

## Plan

1. [x] Read how the feature works now: `bot-client/burnBot_seeds.py`, `app/services/follow_seeds.py`, and the seed parts of `docs/bot-client-design.md`. Write a short description of the life cycle: import, selection, rest, rate rule, discovery, delete.
2. [x] Read the open steps of `.agents/plans/0167-check-similar-and-likers-follow.md`, and use its results if they are there.
3. [x] Measure the results for each account and action: follow-back by seed and by seed origin, the time from discovery to the first known result, the saturation, and the share of sessions that reach the follow target.
4. [x] Compare pool mode with the manual list and with `suggested[accounts]`. Compare each account before and after its change to pool mode, where the data permits it.
5. [x] Check the discovery quality: which discovered seeds are off topic, from which parent they came, and how many generations they are from a typed seed.
6. [x] Decide if the current system works, with the reasons and the limits of the data.
7. [x] If it does not work well, compare the options (tune the rules, a topic check, typed or proven seeds as the only parents, a shared seed list for all accounts, a different system) with cost and risk.
8. [x] Get the decision of the user. Done 2026-12-30: "proceed with your recommendations".
9. [x] Code: only a typed seed is a parent of discovery (`discovery_parents` in `bot-client/burnBot_seeds.py`, bot v1.233, 6 new tests in `tests/test_seed_logic.py`, `docs/bot-client-design.md`). Commit `e136c67`, pushed 2026-12-30 with website v1.742 (`95d9981`).
10. [x] Release bot v1.233. Done on 2026-12-30: the build of the tag `bot-client-v1.233` (GitHub Actions run 52820029639) waited in the queue from 19:07 to 23:32 UTC because of the GitHub incident "Run start delays for Actions runners", then passed at 23:40 UTC. A second run of `./scripts/release-bot-client.sh` set `current_bot_version` to 1.233. The billing and the Actions settings of the org `slowburnbot-app` showed no problem.
11. [x] Settings of `marketalleygin`: the user set `suggested users` to 7 + 6 and `account list [likers]` to 1 + 2 on 2026-12-30 (checked in `account_settings`). The user also set `triagespirits` back to `pool` mode.
12. [ ] After 2 weeks of v1.233, check the discovery lines in the run logs: the parents are typed seeds, and "found no new seeds" does not repeat each session.

## Key files

- `bot-client/burnBot_seeds.py` (constants, `load_seed_pool`, `pick_seed`, `rate_skip_reason`, `SeedBook`, `maybe_discover_seeds`)
- `bot-client/burnBot_followGroup.py` and `bot-client/burnBot_followEngagers.py` (the 2 users of the pool)
- `bot-client/burnBot_followFilter.py` (the filter of the candidates)
- `app/services/follow_seeds.py` and `app/models/follow_seed.py`
- `docs/bot-client-design.md` (seed pool, seed life cycle, rate rule)
- `docs/run-log-review.md` (run logs and read-only SQL)
- `tests/test_seed_logic.py` and `tests/test_follow_seed_service.py`
