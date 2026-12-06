---
id: 128
title: Review memory to cut session context
task: 0128-review-memory-to-cut-session
repo: ~/projects/SlowBurnBot
branch: main
status: open
created: 2026-12-06
updated: 2026-12-06
---

## Goal

Make the context of each session in this repo smaller. Move the facts of the memory notes to the
docs of the repo, and delete the notes that are copies, out of date, or of another repo.

## Context

Measured on 2026-12-06, in a session in `~/setups/claude`:

- The memory folder `~/.claude/projects/-home-hedgebird-projects-SlowBurnBot/memory/` has 33
  notes (86K characters). Its index `MEMORY.md` has 7,680 characters.
- `CLAUDE.md` is small (2,746 characters).
- 6 Claude Code sessions in the last 14 days, 13 in the last 60 days.

## Decisions

- Use the method of the review of `~/setups/claude` on 2026-12-06 (commit `7e12dd4`): keep in
  context only what a session can need at any time. Move the rest to a doc or a skill, with a
  pointer.
- Each proposal gets a yes from the user before the change.

## Dead ends

None.

## Plan

1. [x] Count the secret words in each note (a count, no text). Before you read a note with a hit, check it for real secret values (long random strings, `key = value`). Do not show a secret. Done 2026-12-06: 34 files (33 notes + `MEMORY.md`). 10 notes have a secret word (`token`, `credential`, and so on). 0 notes have a secret value (a check for long mixed strings, `key = value`, and prefixes such as `ghp_`, `sk_live`). 3 pattern hits were a prefix name or a path. All notes are safe to read.
2. [x] For each note, find a copy of its facts in the docs of this repo. Check its paths, versions, and states against the repo now. Find the notes that belong to a different repo. Done 2026-12-06: the repo has no doc for these facts (only `CLAUDE.md`, `bot-client/README.md` with 29 lines, `docs/sheets-schema.md`). Stale facts found: the repo is now `slowburnbot-app/SlowBurnBotGamma` (notes say `BishopMartin`); the release script polls 20 min (note: 10); `reference_version_surfaces` says a pre-push hook bumps `APP_VERSION` (it is `gpush.sh`); the local Postgres container `slowburnbot-postgres` is stopped and `sites-postgres-1` holds :5434; 3 plan files in `~/.claude/plans/` are gone; `feedback_release_after_push` contradicts `feedback_always_ask_before_push` and is not in the index. Still true: `actions_random_order` has no Alembic revision.
3. [x] Give the user a table: note, finding, proposal (delete, move to a doc, keep). Wait for a yes for each group. Done 2026-12-06: the user approved groups A (delete 5), B (merge 4 feedback notes), C1+C2 (release, deploy, bot-client docs), and C3 (billing, theme, landing doc).
4. [x] Move each fact that has no other home, then delete the note and its line in `MEMORY.md`. Done 2026-12-06: 4 docs in `docs/` (`release-and-deploy`, `bot-client-design`, `run-log-review`, `frontend-and-billing`); 4 lines in `CLAUDE.md`; 30 notes deleted; 1 merged note `feedback_shipping_approval`. Note: the notes were deleted before a copy was kept. The only copy is the transcript of the session `19921292-999a-442d-af84-9242a82536c3` in `~/.claude/projects/-home-hedgebird-projects-SlowBurnBot/`.
5. [x] Measure the index before and after. Check with a fresh-context sub-agent that no fact is lost. Commit. Done 2026-12-06: `MEMORY.md` 7,680 to 633 characters; `CLAUDE.md` 2,746 to 4,120; 33 notes to 4. The sub-agent (Opus) found 4 stale lines and 10 missing facts; all are corrected in the docs. The item stays open for 2 suggestions (see the report).

## Key files

- `~/.claude/projects/-home-hedgebird-projects-SlowBurnBot/memory/MEMORY.md`
- `CLAUDE.md`
