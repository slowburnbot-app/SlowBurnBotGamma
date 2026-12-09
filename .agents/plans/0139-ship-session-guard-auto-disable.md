---
id: 139
title: Ship session guard with auto-disable
task: 0139-ship-session-guard-auto-disable
repo: ~/projects/SlowBurnBot
branch: main
status: open
created: 2026-12-09
updated: 2026-12-09
---

## Goal

Ship the session trouble catch (bot v1.227). Add auto-disable: after a lock, the bot disables the account on the server.

## Context

- On 2026-12-09 Instagram locked theburleybar at 10:32:28 local. This was the same second as the login check and the status page read. The bot ran 4 more action slots for 3.5 minutes on a locked account. The user recovered the account with a code and a new password in the VNC window. The user saved the new password in the dashboard. The account is `enabled=False` now.
- The guard is built, tested (106 tests pass), and reviewed by Fable (1 of 2 Fable calls used in that session). The review fixes are in. Nothing is committed, pushed, or released.
- Uncommitted guard files:
  - New: `bot-client/burnBot_sessionGuard.py`, `tests/test_session_guard.py`.
  - Changed: `bot-client/burnBot_accountSession.py`, `burnBot_followEngagers.py`, `burnBot_followGroup.py`, `burnBot_likePostsHome.py`, `burnBot_likePostsTopic.py`, `burnBot_notifications.py`, `burnBot_unfollowDatabase.py`, `burnBot_version.py` (1.226 to 1.227).
  - Docs: `docs/bot-client-design.md` (section "Session trouble catch (v1.227)"), `docs/run-log-review.md` (1 known-cause entry).
- Other uncommitted work in the tree is NOT part of this item (Linux build): `.github/workflows/release-bot-client.yml`, `bot-client/Dockerfile.linux`, `bot-client/SlowBurnBot.linux.spec`, `bot-client/burnBot.py`, `bot-client/entrypoint.sh`, `docs/release-and-deploy.md`, `scripts/check_glibc.py`. `docs/release-and-deploy.md` also uses the label v1.227 for that work: check it before the release.
- Not done: auto-disable. The alert text now tells the customer to disable the account by hand. That text must change when auto-disable exists.
- Not done: tests for each hook, for the session loop, and for the real alert text.
- Open suggestion, outside this change: `unfollow_database` marks each target done when the dialogs never open (`bot-client/burnBot_unfollowDatabase.py` near line 329 to 346). The guard does not flag that state.

## Decisions

- Commit only the guard files. Leave the Linux-build changes out (user, 2026-12-09).
- The bot must disable the account on the server after a lock (user, 2026-12-09).
- A probe that shows a home feed with posts counts as no strike. An empty feed with no marker is 1 strike. The second strike stops the session (user, 2026-12-09, after the Fable review).
- The guard does not hook `follow_suggested` ("no suggested users found" is a known benign state) or `follow[likers-topics]`.
- The text markers for lock pages are guesses. Tune them from the first real `session-trouble/*` failure record.

## Dead ends

None.

## Plan

1. [ ] Decide which stop kinds disable the account. Recommended: `locked`, `challenge`, `disabled`, and `logged_out`. Do not disable on `repeated` or `unknown`. Ask the user to confirm.
2. [ ] Find how the bot calls the server (`bot-client/burnBot_apiClient.py`, `app/routers/bot.py`). Add one bot endpoint that sets `accounts.enabled` to false and records the reason. Note that `enabled` also shows in the dashboard.
3. [ ] Call the endpoint from `check()` in `bot-client/burnBot_sessionGuard.py` after a stop of those kinds. A failed call must not break the session. Write a log line and keep the stop.
4. [ ] Change the alert text in `send_session_trouble_alert` in `bot-client/burnBot_notifications.py`: the bot disabled the account, and the customer enables it after the security step.
5. [ ] Add tests: the stop kinds that disable, the kinds that do not, and a failed endpoint call. Add a test for the 3-seed hook in `follow_engagers`.
6. [ ] Update `docs/bot-client-design.md` (remove the "Not done: the bot does not disable the account" line) and `docs/run-log-review.md`.
7. [ ] Run `.venv/bin/python -m unittest discover -s tests -t .`. Check line endings with `scripts/crlfedit.py --check` (the `bot-client/*.py` and `app/routers/*.py` files use CRLF).
8. [ ] Commit only the guard files and the backend change. Do not include the Linux-build files.
9. [ ] Ask the user to approve the release. The word "deploy" approves `./scripts/gpush.sh` and `./scripts/release-bot-client.sh`. Do not push before that approval.

## Key files

- `bot-client/burnBot_sessionGuard.py` (`check`, `probe_page`, `classify_page`)
- `bot-client/burnBot_accountSession.py` (the call to `guard.check` after each action slot)
- `bot-client/burnBot_notifications.py` (`send_session_trouble_alert`)
- `bot-client/burnBot_apiClient.py` and `app/routers/bot.py` (where the new endpoint goes)
- `tests/test_session_guard.py`
- `docs/bot-client-design.md`, `docs/run-log-review.md`
