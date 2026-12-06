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

1. [ ] Count the secret words in each note (a count, no text). Before you read a note with a hit, check it for real secret values (long random strings, `key = value`). Do not show a secret.
2. [ ] For each note, find a copy of its facts in the docs of this repo. Check its paths, versions, and states against the repo now. Find the notes that belong to a different repo.
3. [ ] Give the user a table: note, finding, proposal (delete, move to a doc, keep). Wait for a yes for each group.
4. [ ] Move each fact that has no other home, then delete the note and its line in `MEMORY.md`.
5. [ ] Measure the index before and after. Check with a fresh-context sub-agent that no fact is lost. Commit.

## Key files

- `~/.claude/projects/-home-hedgebird-projects-SlowBurnBot/memory/MEMORY.md`
- `CLAUDE.md`
