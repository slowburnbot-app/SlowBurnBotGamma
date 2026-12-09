# Run-log review and client diagnosis

Moved from memory notes on 2026-12-06 (item #128). The user asks for a review of run logs regularly after runs.

## Where the logs are

The bot client (v1.165 and later) writes no local debug files. It uploads diagnostics to the backend as `activity_logs` rows:

- `kind="run_log"`: the full TUI transcript of one account session. It uploads at the end of the session, only while the dashboard flag `bot_debug` is on. The cap is 64 KB for each transcript (the start is cut, the end is kept). All sessions of one client run share a `run=` id. The header line reads `run=… ses=… ver=… lines=N`.
- `kind="failure"`: structured failure records with page diagnostics inline.

## Fetch them (read-only)

```
railway run --service SlowBurnBotGamma -- python3 scripts/fetch_run_logs.py [--kind run_log|failure|all] [--hours N] [--account NAME] [--summary] [--limit N]
```

- This exact line is in the allowlist of `.claude/settings.local.json`. Other forms of `railway run` and `railway variables` hit the permission classifier (production secrets).
- Use `--summary` first, then the full fetch. Write the full output to a scratch file: two transcripts are about 50 KB.
- Read-only SQL: `railway run --service SlowBurnBotGamma -- python3 scripts/prod_query.py "SELECT ..."`. A scratch script with psycopg2 and `conn.set_session(readonly=True)` also ran through `railway run` without a block. Useful tables: `account_settings`, `user_configs`, `follow_targets.follow_back` by source, `follow_seeds`. Never select contact fields or `ig_password_enc`.
- `railway run` injects the internal `DATABASE_URL`, which does not resolve from outside Railway. For a direct session use `railway connect <postgres-service>` (needs `psql`).

## How to review

1. Run the fetch (usually `--hours 24`).
2. Check that each session runs from launch to DONE.
3. Compare with recent `failure` records.
4. Report the action count of each account, and the anomalies.

Known causes:

- A day with no run for a `random 2/3` or `random 1/3` account is usually not a fault. `burnBot_utils.py` seeds the day roll with the date only, so all such accounts skip the same days. Check a day with `md5(date.isoformat())` as the seed of `Random(seed).random() < 2/3`.
- Look for `action limit:` lines and `action-limit/*` failure records (see `docs/bot-client-design.md`).
- "no likes dialog", reel URLs, a seed that fails on every post, and a stuck `seed pool low (5/10)` have known causes in `docs/bot-client-design.md` ("Instagram DOM facts").
- `follow[suggested]` "no suggested users found" was expected for marketalleygin until 2026-11 (Instagram had no suggestions for that account). In 11 sessions on 2026-11-16 to 2026-11-19 explore found candidates again, so the message is a finding now.
- A session where login passes (`check try=1/2 → ok=True`) and then every page action fails (no Similar panel, "Could not open following dialog", 0 articles in the feed) is a locked or challenged account. First seen 2026-12-09 (theburleybar): Instagram's lock email ("Action Required: Your Instagram Account Has Been Locked", in the mailbox of the account's contact address) came at the same second as the status check, so the lock came before the first action. Compare the email time with the session start. From v1.227 the session stops and a `session-trouble/*` failure record holds the page text. A lock-type stop also disables the account: look for an `activity_logs` row with kind `auto_disable` (`scripts/fetch_run_logs.py` does not fetch this kind; use `scripts/prod_query.py`).
- In a log of v1.189 or older, `(no-card, page-private)` skips are unverified.

## A client that stopped for all accounts

One TUI process runs all accounts of a client. A verification challenge makes `burnBot_login.py` call `status_store.request_operator_input(...)`. That blocks the whole process on a bar `SMS code for @<account>:` until a person types the code or cancels. No other account starts. `docker logs` shows the same frozen `[login]` and `[notify]` lines on each redraw (only the spinner moves). No `run_log` upload happens for that session, so `fetch_run_logs.py` returns 0 rows for a run that is stuck. First seen 2026-09-14: one account stopped the whole container for 3 days.

Diagnosis (read-only; the clients run on FinchServ, see `~/services/slowburn/CLAUDE.md`):

```
docker logs --tail 400 slowburn-client01 | sed -r 's/\x1b\[[0-9;?]*[a-zA-Z]//g' | tr -d '\r'
```

Look for `verification challenge … waiting for SMS code` and a prompt line `SMS code for @…`. Check `Last Run` of every account in the table (`│ <account> <status> [n/N] <next run> <last run>`). If all accounts stopped on the same date, the whole client is stuck.

The fix needs the user: `docker attach slowburn-client01`, then enter a fresh code or cancel that login. A code from an earlier day is stale. Never use `docker restart` or `docker kill` to clear it.
