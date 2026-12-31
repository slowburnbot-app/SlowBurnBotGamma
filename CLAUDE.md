# SlowBurnBotGamma

## Project Overview

Full-stack bot management platform:
- **Backend:** FastAPI + SQLAlchemy 2.0 async + Alembic migrations, PostgreSQL on Railway
- **Frontend:** Next.js (App Router), deployed on Railway
- **Bot client:** Python (`bot-client/`), versioned via `bot-client/burnBot_version.py`
- **Billing:** Stripe subscriptions, three tiers: crawl / walk / run
- **CI/CD:** GitHub Actions for bot build dispatch and artifact download
- **Deployment:** Railway (backend service + frontend service + PostgreSQL)

Key conventions:
- `APP_VERSION` is bumped by `scripts/gpush.sh` — use it in place of `git push` (it bumps, commits, then pushes with the bump skipped on that push); never bump manually. `githooks/pre-push` is a no-op stub that just points to `gpush.sh`.
- `BOT_VERSION` in `bot-client/burnBot_version.py` must be incremented with every bot-client change
- The `SlowBurnBotGamma` backend service builds via **Railpack** on Railway, not the root `Dockerfile` — that file's `alembic upgrade head && uvicorn ...` CMD is not what actually runs in production, and is easy to mistake for the deploy path. Migrations run automatically via Railway's **pre-deploy command** (`alembic upgrade head`, set on the service, applies before the new version takes traffic — fails closed, previous version keeps running if it fails). Alembic migrations still need a revision file added to `alembic/versions/`; the pre-deploy command just means you no longer have to run `alembic upgrade head` manually after pushing one.
- Admin account is system-level only — never link to customer-facing pages
- Use `----` for empty/unset fields in UI, `****` for set secrets

## Pointers

- Frontend has its own scoped doc: `frontend/AGENTS.md`
- Railway + GitHub plugins are enabled in `.claude/settings.json`
- Deploy/release scripts live in `scripts/` (`deploy.sh`, `release-bot-client.sh`, `bump-frontend-version.mjs`)
- Tests: `.venv/bin/python -m unittest discover -s tests -t .` (Selenium is stubbed in `tests/_stubs.py`). They cover the seed pool logic and the seed rules of the backend.
- Many files use CRLF line endings (`app/routers/*.py`, `bot-client/*.py`, some frontend files); others use LF. Edit them with the Edit tool. A Python rewrite in text mode changes every line ending: check with `grep -c $'\r' <file>` before a scripted edit.
- `scripts/crlfedit.py` edits CRLF files safely (exact text replace, keeps the line endings; `--check` shows the style). `scripts/prod_query.py` runs read-only SQL on production: `railway run --service SlowBurnBotGamma -- python3 scripts/prod_query.py "SELECT ..."`.
- Never modify secrets, credentials, or deployment configs without explicit confirmation
- `git push` and the client release start a live deploy and a build: wait for approval in the message that triggers them (approval does not carry over). The word "deploy" from the user approves the whole pipeline (commit, `./scripts/gpush.sh`, and `./scripts/release-bot-client.sh` when `bot-client/` changed). Run git, Railway, and GitHub commands yourself.
- Never run `docker start` or `docker restart` on a bot client container: the TUI needs the user attached at launch. `docker stop` and `docker kill` are safe. The clients 01 to 04 run on nest (since 2026-12-21; before: FinchServ): the doc of record is `~/services/slowburn/CLAUDE.md`. It has the 1 exception: a restart in the Herdr pane of the TUI, when the user asks for it.
- One dashboard action option maps to one `follow_targets.source` family and one log-label family. Never split one option into sub-sources.

## Docs (read the one that fits the task)

- `docs/release-and-deploy.md`: shipping rules, `gpush.sh`, Railway, the bot-client release, the version surfaces, the macOS and arm64 clients, release failure cases.
- `docs/bot-client-design.md`: rules from the user, the design of the bot client (identity, humanization, action limits, follow filters, seed pool), and the facts about the Instagram pages.
- `docs/run-log-review.md`: fetch and read the run logs, and find a client that is stuck on an SMS prompt.
- `docs/frontend-and-billing.md`: Stripe billing, local development, the landing page, the Base24 theme.
