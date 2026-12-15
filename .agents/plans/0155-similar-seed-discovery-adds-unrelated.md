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

- Cause (found 2026-12-15): discovery checked only that a candidate was public and had 3 or more
  posts. Instagram pads some Similar lists with generic popular accounts. 34% of the list of
  `bluebirddistilling` has over 100K followers. On 2026-12-11, discovery took `appletv` (5.8M
  followers), `a24` (4.8M), `nflonfox` (2.6M), `marvelstudios` (39M), and
  `mid_atlantic_egg_council` (113) from that list.
- Done on 2026-12-15: the fix is commit `9b2064a`, released as bot v1.231 (website v1.740). All 4
  clients run v1.231 since 2026-12-15, about 17:50 EST.
- Done on 2026-12-15 in the production database, account `triagespirits`: the 5 seeds above are
  removed (tombstones), and `bluebirddistilling` rests until 2027-01-14.
- Active seeds of `triagespirits` after the change (6): `kinseywhiskey`, `single_prop`,
  `starfurniturewv`, `luckysignspirits`, `socialstilldistillery`, `bessemerwhiskey`. This is under
  `POOL_FLOOR` (10), so the first `similar` run on 2026-12-16 should start discovery.
- The new code did not run against live Instagram before the release. The unit tests pass
  (154 tests). The first discovery run is the first real test.
- Not done: the check of that first discovery run (step 5).
- No uncommitted changes for this item.
- Related: item #87 compares the follow-back of the Similar follows on 2026-12-18. Split that
  result by seed, because the junk seeds were active from 2026-12-11 to 2026-12-15.

## Decisions

- A seed candidate needs a readable follower count of 100K or less. The 5,000 limit of the follow
  filter is not used here, because it rejects good seeds (`socialstilldistillery` has 10K).
- A Similar list with more than 2 accounts over 100K in its first 15 rows is junk, and its owner
  gives no seeds. The list is the signal: `bluebirddistilling` is a small distillery, so a follower
  limit alone does not stop it. In the logs of 2026-11-20 to 12-15, each list with over 20% big
  rows had 5% or less pass the follow filters.
- The check of each candidate's own list runs only for `account list [similar]`, because a likers
  seed does not use its Similar list. The check of the parent's list runs for all actions.
- No topic check for now. A small unrelated account can still become a seed. Add a topic check
  only if the logs show that it is necessary.
- `starfurniturewv` stays active. Its topic is wrong, but it gave 34 follows and 37% of its list
  passes the filters. Its follow-back is not known yet.
- No "proven seeds first" feature for now (user discussion 2026-12-15). Similar lists of the best
  seeds run out in weeks. Their followers and likers are far from used up, so a manual test is
  possible: add 1 or 2 of them (for example `dipco1978`, `ourtownbrewery`) to an account that is
  new to them, on likers.

## Dead ends

None.

## Plan

1. [x] Remove the unrelated seeds of `triagespirits` (`appletv`, `a24`, `nflonfox`, `mid_atlantic_egg_council`, `marvelstudios`), rest `bluebirddistilling`, and check `starfurniturewv` (kept). Done 2026-12-15, after the release.
2. [x] Read `maybe_discover_seeds` in `bot-client/burnBot_seeds.py`, and find why it accepts these accounts from the Similar list. Done 2026-12-15: it had no check of followers or of the list.
3. [x] Add a rule that a new seed must pass: follower limit and list check, with tests. Done 2026-12-15, v1.231, deployed to all 4 clients.
4. [x] Check the seed pool of `timeforashifty` for the same problem. Done 2026-12-15: its active discovered seeds with a known count have 210 to 1,960 followers. The topics were not checked.
5. [ ] After `triagespirits` runs on 2026-12-16, read the run logs (`docs/run-log-review.md`): did discovery start, which seeds and origins did it add (size and topic), did it log `is mostly unusable` for a parent, how long did it take (the candidate check opens up to 8 extra profiles for each parent), and did `follow[similar]` get follows. If discovery added 0 seeds, read the `discovery skips` debug lines to make sure that the hover and scroll code works on the live page.

## Key files

- `bot-client/burnBot_seeds.py` (`seed_card_verdict`, `read_similar_list`, `_list_rows`, `_discover_from`, `maybe_discover_seeds`)
- `bot-client/burnBot_followGroup.py` (the call of `maybe_discover_seeds` with `action=action_type`)
- `tests/test_seed_logic.py` (`ReadSimilarList`, `ListRows`, `DiscoverFrom`)
- `docs/bot-client-design.md` (the seed life cycle bullet has the list check)
- `docs/run-log-review.md` (fetch the run logs and run SQL)
