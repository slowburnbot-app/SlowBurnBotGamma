---
id: 99
title: Seed pool follow-up after v1.223
task: 0099-seed-pool-follow-up-after-v1.223
repo: ~/projects/SlowBurnBot
branch: main
status: open
created: 2026-11-25
updated: 2026-11-30
---

## Goal

Check that the seed pool of bot v1.223 works in real runs. Then make the rate rule stateless and give the numbers a date window.

## Context

- Bot v1.223 and the backend were released on 2026-11-25. All 4 clients run v1.223 (checked 2026-11-25). No account had a run left that day, so no run on v1.223 is checked yet.
- Background (from the closed item #12 "Liker seeds mostly exhausted", merged here on 2026-11-26): a log review found that about 78% of `likers` entries were skipped as "in database", and the same seeds repeated across sessions. Bot v1.222 and v1.223 fixed the pool logic:
  - Private profiles retire at once; other "no posts" seeds need 2 strikes.
  - Rows filtered on earlier runs count as known in the saturation metric. A use needs 20 rows. Two saturated uses of the same action start a 30-day cool-down.
  - `SeedBook` keeps bad seed outcomes back unless another seed worked in the same run. After 3 failures in a row, the run stops.
  - Discovery reads the "See all" dialog and keeps only public accounts with at least 3 posts.
  - Typed account-group handles become `manual` seeds in pool mode. `[del]` is a tombstone.
  - `follow_targets` has a unique index on (account_id, lower(target_handle)).
  - Tests are in `tests/`. Run: `.venv/bin/python -m unittest discover -s tests -t .`.
- Open decision (from #12): `finish_seed_use` does nothing for a seed with no `id`. A seed gets an `id` only when `account_group_mode` is `pool`. In `manual` mode (the default) the list is only the textarea, so no seed ever retires or rests. `timeforashifty` runs in `pool` mode (since 2026-11-20). `triagespirits` uses the manual list: 552 "in database" skips and the same targets repeat (see item #87).
- The last rule of v1.223: a seed rests 30 days when the Wilson 95% upper bound of its follow-back rate in the running action is under half of the pool average of that action. The pick weight is `(fb + 10*base) / (complete + 10)`.
- Findings of the second Fable review that are still open:
  - A rested seed returns after 30 days with the same all-time numbers and can rest again on its first use (a flap loop). In a simulation a seed with a true 5% rate still got 304 follows in a year.
  - The numbers of 1 action can rest a seed for all actions (one `active` flag).
  - `by_action` and `action_rates` have no date window. A new seed has only recent data, the baseline is all-time, so a fall in follow-back can rest the new seeds.
  - The baseline includes the seed's own data (lenient, safe). `MIN_POOL_RATE_SAMPLE` is 30; Fable suggests 100.
  - The floor of 0.01 weakens the saturation damping when the pool average is very low.
- `two_robbers` was retired for good by the old rule. The user turns it on again on the dashboard (account `timeforashifty`).
- From the work of this session: the same 2 patterns came back many times: a CRLF-safe file edit (a scratch helper, `crlfedit.py`) and a read-only production query (`railway run --service SlowBurnBotGamma -- python3 <script>`).

## Decisions

- 2026-11-25: the user chose a retire rule for exhausted liker seeds (not seed rotation), and chose to fix the pool logic and not to rotate seeds by hand.
- 2026-11-25: a rate retirement and an exhaustion retirement are cool-downs (30 days). A private profile, "not found" and a seed that the user removes stay out for good.
- 2026-11-25: the stateless rule and the window wait for a few days of real runs (the user and I agreed). They do not block v1.223.

## Simulation results (2026-11-30)

Model: 12 seeds, 30 follows a day by pick weight, a follow-back is known 30 days later, 30 trials of 365 days. The old rule = all-time numbers, 30-day rest, own data in the baseline. The new rule = 120-day window, rest of the pool as yardstick, no state.

- 1 seed at a true 5% among 11 at 25%: the old rule gave it 117 follows a year, the new rule 276 (of 10,950). The cost of the window: an old bad stretch ages out and the seed gets a new test. A window of 180 days gives 198, 365 days gives 102.
- A seed that recovers from 5% to 25% at day 120: in days 240 to 365 the old rule gave it 29 follows (a fair share is about 312), the new rule 305. A window of 365 days gives 9: the same lock-in as the old rule. This is why the window matters.
- 12 seeds all at 25%, and the same with a fall to 12% for all seeds at day 150: no good seed was left out in any trial, with the old rule or the new rule.
- Real data of 2026-11-30 replayed through `load_seed_pool`: 0 seeds sit out (marketalleygin likers 31 seeds, timeforashifty likers 25, others have too little data).

## Dead ends

- A fixed 0.5 prior for new seeds gave them about 80% of the picks while their real rate is 0.1 to 0.3 (replaced by the pool average).
- Comparing a likers seed with the account-wide follow-back rate (35%): 8 of 25 seeds would have retired on first use.

## Plan

1. [x] Done 2026-11-26 (3 sessions of `timeforashifty` on v1.223: all complete, no crash, no "no posts" line, no retire or rest line yet; saturation lines 90%, 98%, 100% were first uses; 4 to 5 follows in sessions 2 and 3). Pull the run logs of `timeforashifty` (`scripts/fetch_run_logs.py`) after its first run on v1.223. Check: no "no posts found" lines, no crash in the account-list actions (the call order of `action_type` changed in `bot-client/burnBot_followGroup.py`), any "retiring seed" or "resting" line names the action, the pool stays above 10.
2. [x] Done 2026-11-26 (no traceback in the last 20 h on all 4 clients). Check the log of the other 3 clients for errors (`docker logs slowburn-client0N`, strip ANSI).
3. [x] Done (checked 2026-11-30: `two_robbers` is active; `timeforashifty` used it in a run on 2026-11-30). The user turns `two_robbers` on again on the dashboard.
4. [x] Done 2026-11-30, bot v1.225 (not pushed yet). `rate_skip_reason` in `burnBot_seeds.py` runs at load time in `load_seed_pool`; a condemned seed sits out the run, nothing is written, one info line names the seeds. `decide_seed_use` has no rate branch and no `account_rate` argument. The pool is never emptied by the rule. Make the rate rule stateless and per action: decide at load time in `load_seed_pool` and `decide_seed_use` (`bot-client/burnBot_seeds.py`), exclude or floor the seed for that run, write no retirement.
5. [x] Done 2026-11-30: `FOLLOW_WINDOW_DAYS = 120` in `app/services/follow_seeds.py`; `by_action` and `action_rates` use it, the top-level `total`/`complete`/`followed_back` stay all-time (the dashboard uses only those). Add a window (`follow_date` in the last 120 days) to `by_action` and `action_rates` in `app/services/follow_seeds.py`. Keep the all-time numbers for the dashboard.
6. [x] Decided 2026-11-30: a seed is judged against the rest of the pool (`judge_rate`, its own targets taken out; the baseline when the rest has under 100 targets); `MIN_POOL_RATE_SAMPLE` is 100 on the server and the client. The pick weight keeps the full pool average as prior. Also done: the 0.01 weight floor now comes before the saturation damping. Decide on a pool average without the seed's own data, and on `MIN_POOL_RATE_SAMPLE` 100.
7. [x] Done 2026-11-26 (first pool-mode runs checked 2026-11-30: `triagespirits` 14 seeds all active, `theburleybar` 17 seeds, 1 retired as "not found"; no crash, no rest line): the user switched `triagespirits` and `theburleybar` to `pool` mode. Next: check their first pool-mode runs for seed rows and rests. (Was: decision for the user: make the retire and rest rules apply to accounts in `manual` mode (a manual list has no seed rows, so no seed rests there). Options to consider: convert the list to seed rows for that account, or move the account to `pool` mode.)
8. [x] Done 2026-11-30: `scripts/crlfedit.py` (CRLF-safe exact replace, refuses mixed endings, `--check`) and `scripts/prod_query.py` (read-only SQL, read-only transaction, TSV or `--json`); both named in the Pointers of `CLAUDE.md`. Make a helper for CRLF-safe edits and for read-only production queries (a script in `scripts/`, or a skill).

## Key files

- `bot-client/burnBot_seeds.py` — `decide_seed_use`, `seed_weight`, `load_seed_pool`, `SeedBook`.
- `app/services/follow_seeds.py` — `seed_stats_by_handle`, `pool_action_rates`, the cool-down.
- `bot-client/burnBot_followGroup.py` and `bot-client/burnBot_followEngagers.py` — the callers.
- `tests/test_seed_logic.py` and `tests/test_follow_seed_service.py`.
- `scripts/fetch_run_logs.py` — fetches the run logs. Command: `railway run --service SlowBurnBotGamma -- python3 scripts/fetch_run_logs.py --hours 120`.
- Memory notes `project_follow_target_sourcing` and `project_seed_pool_review_2026_11_25`.
