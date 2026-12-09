---
id: 139
title: Ship session guard with auto-disable
task: 0139-ship-session-guard-auto-disable
repo: ~/projects/SlowBurnBot
branch: main
status: done
created: 2026-12-09
updated: 2026-12-09
---

## Goal

Ship the session trouble catch (bot v1.227). Add auto-disable: after a lock, the bot disables the account on the server.

## Context

- Shipped on 2026-12-09. Commits: `e645bf2` (guard and auto-disable, client 1.227), `5757de0` (chromedriver fallback, client 1.228). Website v1.735. The server reports `current_bot_version = 1.228`.
- The v1.227 amd64 image failed: Google's stable Chrome .deb was 159.0.8154.58, and Chrome for Testing had a chromedriver only for .59 (404, wget exit 8). v1.228 falls back to `LATEST_RELEASE_<major.minor.build>`. The v1.228 build log shows `chromedriver 159.0.8154.58 not published; using 159.0.8154.59`.
- The backend endpoint `POST /bot/account-disable` is live (401 without credentials, in `/openapi.json`).
- Reviews: Fable reviewed the guard (all findings handled or decided). An Opus reviewer checked auto-disable: verdict ship; findings 1 to 4 done.
- The FinchServ clients 01 to 04 still run the v1.226 image until the user starts each one with `update-client.sh`.
- The user's Linux-build work stays uncommitted and outside these releases. Its doc text in `docs/release-and-deploy.md` says "v1.227" in 3 places; that work ships as v1.229 or later.
- theburleybar: the user saved the new password. The account is `enabled=False` until the user enables it.

## Decisions

- Commit only the guard files. Leave the Linux-build changes out (user, 2026-12-09).
- The bot disables the account on the server after a `locked`, `challenge`, `disabled`, or `logged_out` stop. `repeated` and `unknown` do not disable. The server schema refuses any other kind.
- `logged_out` stays a disable kind: the login check passes before any action, so a logout in the middle of a session is a security signal. To reverse it, remove `logged_out` from `_KIND_WORDS` handling in `bot-client/burnBot_sessionGuard.py` and from the `Literal` in `app/schemas/bot.py`.
- A probe that shows a home feed with posts counts as no strike (user, 2026-12-09).
- The disable call has 1 retry after 5 s.
- Release 1.228 with the chromedriver fallback, not a later rerun of 1.227 (user, 2026-12-09).

## Dead ends

- `gh run view --log-failed` waits for the whole run. Read a failed job log with `gh api repos/slowburnbot-app/SlowBurnBotGamma/actions/jobs/<job id>/logs`.

## Plan

1. [x] Decide which stop kinds disable the account (`locked`, `challenge`, `disabled`, `logged_out`).
2. [x] Add `POST /bot/account-disable` in `app/routers/bot.py` with `AccountDisableCreate` in `app/schemas/bot.py`.
3. [x] Call it from `check()` in `bot-client/burnBot_sessionGuard.py` (1 retry; a failure keeps the stop).
4. [x] Change the alert text in `send_session_trouble_alert` in `bot-client/burnBot_notifications.py`.
5. [x] Add tests (`tests/test_session_guard.py`, `tests/test_account_disable.py`; 126 pass).
6. [x] Update `docs/bot-client-design.md` and `docs/run-log-review.md`.
7. [x] Run the tests and check the line endings.
8. [x] Commit only the guard files and the backend change.
9. [x] Release (user said "deploy"): 1.227 (amd64 image failed), then 1.228.

## Key files

- `bot-client/burnBot_sessionGuard.py` (`check`, `probe_page`, `classify_page`)
- `bot-client/burnBot_accountSession.py` (the call to `guard.check` after each action slot)
- `bot-client/burnBot_notifications.py` (`send_session_trouble_alert`)
- `bot-client/burnBot_apiClient.py` (`disable_account`), `app/routers/bot.py` (`post_account_disable`), `app/schemas/bot.py`
- `bot-client/Dockerfile.linux` (chromedriver fallback)
- `tests/test_session_guard.py`, `tests/test_account_disable.py`
- `docs/bot-client-design.md`, `docs/run-log-review.md`, `docs/release-and-deploy.md`
