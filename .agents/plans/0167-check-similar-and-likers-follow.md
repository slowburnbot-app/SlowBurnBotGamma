---
id: 167
title: Check similar and likers follow results
task: 0167-check-similar-and-likers-follow
repo: ~/projects/SlowBurnBot
branch: main
status: done
created: 2026-12-18
updated: 2026-12-30
---

## Goal

Do 1 review of the run logs and `follow_seeds` on 2026-12-22 for the 3 open follow checks:

- The follow filter of `account list [similar]` (from item #87): compare the follow-back of the
  new Similar follows with the old 0 to 7 %.
- The seed discovery of `follow[similar]` (from item #155): discovery adds no unrelated accounts,
  and `triagespirits` gets follows from its Similar targets again.
- The new likers targets (from item #156): `thistlefinchdistillery` and `timeforashifty` find new
  accounts to follow.

This item replaces the items #87, #155, and #156 (combined 2026-12-18). The full text of the old
items is in git: `git -C ~/projects/SlowBurnBot show 49a16ec:.agents/plans/<file>` with
`0087-verify-similar-follow-filter-v1.221.md`, `0155-similar-seed-discovery-adds-unrelated.md`, or
`0156-rotate-saturated-likers-targets.md`.

## Context

### The Similar follow filter (item #87)

- Before bot v1.220, the follow filters never ran for "similar": the Similar accounts strip of
  Instagram shows no hover card (81 of 81 candidates `no-card`, 2026-11-16 to 11-19). Commit
  `b4da6a9` (first working image v1.221) opens the "See all" dialog, where hover cards render. If the
  dialog does not open, the bot skips the target.
- Accounts that use the action: `theburleybar` (client 01, "random 2/3" schedule) and
  `triagespirits` (client 03).
- Check of 2026-11-25: 142 hover cards, 0 `no-card`, 0 dialog failures. Check of 2026-12-06 (logs of
  12-01 to 12-05, v1.225): 46 follows from `follow[similar]` (23 for each account); 276 of 277 cards
  had numbers; 46 of 277 candidates passed the filters (135 `too_big`, 96 `low_ratio`); 10 Similar
  seeds went to a 30-day rest in 4 days. The "no Similar accounts panel" warning of 11-25 did not
  come back.
- Follow-back is known only at unfollow time, so the check can need more time than 2 weeks.

### The seed discovery of Similar (item #155)

- Cause (found 2026-12-15): discovery checked only that a candidate was public and had 3 or more
  posts. Instagram pads some Similar lists with generic popular accounts. On 2026-12-11, discovery
  took `appletv`, `a24`, `nflonfox`, `marvelstudios`, and `mid_atlantic_egg_council` from the list of
  `bluebirddistilling`.
- The fix is commit `9b2064a`, bot v1.231 (website v1.740), on all 4 clients since 2026-12-15 about
  17:50 EST. The 5 seeds above are removed (tombstones), and `bluebirddistilling` rests until
  2027-01-14.
- Active seeds of `triagespirits` after the change (6): `kinseywhiskey`, `single_prop`,
  `starfurniturewv`, `luckysignspirits`, `socialstilldistillery`, `bessemerwhiskey`. This is under
  `POOL_FLOOR` (10), so the first `similar` run on 2026-12-16 should start discovery.
- The new code did not run against live Instagram before the release. The unit tests pass (154).
- The junk seeds were active from 2026-12-11 to 2026-12-15. Split the follow-back result of the
  Similar follows by seed.

### The likers targets (item #156)

- 2026-12-15, in the production table `account_settings` (no deploy needed):
  - `thistlefinchdistillery`: `dipco1978` replaced `taproomspringhouse`, `ourtownbrewery` replaced
    `single_prop`, and `thebreadpedaler` replaced `kinseywhiskey` (22 targets).
    `account_group_mode` changed from `manual` to `pool`.
  - `timeforashifty`: `wackerbrewingco`, `stollandwolfetastingroom`, and `stollandwolfewhiskey`
    added to `account_group` (24 targets, mode `pool`).
- The bot makes the `follow_seeds` rows from the typed targets at the next run of each account
  (from 2026-12-16). Nobody checked that the 6 new targets still post with visible like counts.

## Decisions

- No fall back to the Similar strip when the dialog does not open: the strip has no hover cards (#87).
- A seed candidate needs a readable follower count of 100K or less. A Similar list with more than 2
  accounts over 100K in its first 15 rows is junk, and its owner gives no seeds. The check of each
  candidate's own list runs only for `account list [similar]`; the check of the parent's list runs
  for all actions (#155).
- No topic check for now. Add one only if the logs show that it is necessary. `starfurniturewv`
  stays active (wrong topic, but 34 follows and 37 % of its list passes the filters) (#155).
- No "proven seeds first" feature for now (user discussion 2026-12-15) (#155).
- The new likers targets come from our follow-back data (user, 2026-12-15). `thistlefinchdistillery`
  moves to the seed pool, because the pool rests a saturated seed for 30 days by itself (#156).

## Dead ends

None.

## Plan

1. [x] Fetch the run logs of 2026-12-16 to 2026-12-22 (`docs/run-log-review.md`). Done 2026-12-22: the fetch gave 20 records only (to about 12-17). Use `--limit 100` next time.
2. [x] Seed discovery (#155) checked 2026-12-22: it works. It skips lists with 3 accounts over 100K, and added 9 small seeds for `triagespirits` (some off topic: `caribbeanfishmarketvi`, `tasteofpuebla`, `umparksnrec`). `follow[similar]` follows again (564 follows since 12-04).
3. [x] Done 2026-12-30 (results in `.agents/plans/0201-full-review-dynamic-seed-pool.md`): `theburleybar` 26 of 119 (22 %), `triagespirits` 36 of 202 (18 %); by seed in item #201. Before: Similar follow-back (#87), second look: on 2026-12-22 `triagespirits` had 8 of 56 known results (14 %, old 0 to 7 %); `theburleybar` had 0 unfollows. The seeds added on 12-16 and later have 0 known results. Check again on 2026-12-29 and split by seed.
4. [x] Done 2026-12-30: `dipco1978` and `stollandwolfetastingroom` work; the pool did not select the other 4 new targets yet; no target replaced. Before: Likers targets (#156), second look: `thistlefinchdistillery` has 22 seed rows; `dipco1978` (17 % saturation) and `stollandwolfetastingroom` gave 24 follows each. `ourtownbrewery`, `thebreadpedaler`, `wackerbrewingco`, and `stollandwolfewhiskey` gave none yet, and none of the 3 new `timeforashifty` targets ran by 12-17. Check `follow_targets` and the logs again on 2026-12-29. Replace a target that gives nothing.
5. [x] Tell the user the results of steps 3 and 4. Done 2026-12-30, with the review of item #201.

## Key files

- `docs/run-log-review.md` (fetch the run logs and run SQL)
- `bot-client/burnBot_followGroup.py` (`_open_similar_list`, `_harvest_similar_accounts`, the call of `maybe_discover_seeds`)
- `bot-client/burnBot_followFilter.py` (`screen_candidate`, `evaluate_candidate`)
- `bot-client/burnBot_seeds.py` (`seed_card_verdict`, `read_similar_list`, `maybe_discover_seeds`, `load_seed_pool`)
- `bot-client/burnBot_followEngagers.py` (`group_mode`, about line 293)
- `tests/test_seed_logic.py`
