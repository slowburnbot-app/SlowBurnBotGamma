# Billing, theme, landing page, local dev

Moved from memory notes on 2026-12-06 (item #128). Stripe key values are never in this file.

## Stripe billing (built 2026-09-04)

- `POST /subscription/checkout` creates a Stripe Customer if needed and saves it on the Subscription row before the redirect (so the first webhook can find it). It then creates a hosted Checkout Session for crawl, walk, or run. It sets `managed_payments: {enabled: false}` (on by default for this Stripe account and needs a product tax code otherwise).
- Registration needs an invite code (mandatory).
- `POST /subscription/portal` creates a Customer Portal session (upgrade, downgrade, cancel, payment method).
- `GET /subscription/me` returns `has_stripe_customer`. Use it to choose Checkout or Portal. Status alone cannot tell: an admin-activated or invite-trial account can be "active" or "trialing" with no Stripe link.
- `POST /admin/users/{id}/activate` takes an optional `trial_days` (a timed trial for an account that already exists: status=trialing, `current_period_end` = now + N days). The button "trial 30d" is on `/admin`.
- Live prices: crawl $19, walk $39, run $59 per month. The live webhook endpoint is `https://slowburnbotgamma-production.up.railway.app/webhooks/stripe` with the 5 events that the handler processes. Railway variables on the production backend: `STRIPE_PRICE_CRAWL`, `STRIPE_PRICE_WALK`, `STRIPE_PRICE_RUN`, `STRIPE_WEBHOOK_SECRET`, `FRONTEND_BASE_URL`, `STRIPE_SECRET_KEY` (the user sets the secret ones).
- Bugs found on the first real subscription, and their fixes: `UserCreate.invite_code` leaked into the insert dict and gave a 500 on every registration (`create_update_dict()` override in `app/schemas/user.py`). `stripe_sub.items` is the `dict.items` method, so the price-to-tier mapping by webhook never worked (`_subscription_items()` in `stripe_sync.py` uses dict access). `current_period_start` and `current_period_end` moved to each subscription item in API version `2026-08-26.dahlia` (`_current_period()` has a fallback).
- Checkout needs a phone number even when it looks optional; a validation error there looks like a page that is stuck.
- A live secret key was once copied into the app's own `SECRET_KEY` in the local `.env`. It was rotated. Keep the two values separate.

## Local development

- Python environment: `.venv/` in the repo root (Python 3.13, `requirements.txt`).
- The backend runs on port 8080 (the default `BACKEND_URL` in `frontend/app/api/[...path]/route.ts`). Port 8000 belongs to the topical daemon on this machine.
- The local `.env` has test-mode Stripe values (sandbox prices, an `sk_test_` key, a webhook secret from `stripe listen`). The `stripe` CLI is in `~/.local/bin/stripe`; it is a tool of the machine.
- Postgres: the container `slowburnbot-postgres` (postgres:17-alpine, port 5434) is stopped (2026-12-06), and `sites-postgres-1` holds :5434, so the `DATABASE_URL` in `.env` reaches the wrong database. Do not `docker start` it (port clash). For a one-off check run `docker run --rm -p 127.0.0.1:5435:5432 -e POSTGRES_PASSWORD=test -e POSTGRES_DB=railway postgres:16`, set `DATABASE_URL=postgresql+asyncpg://postgres:test@localhost:5435/railway`, and run `alembic upgrade head`. For production data use `scripts/prod_query.py` (see `docs/run-log-review.md`).
- To check the frontend, start a second uvicorn on :8081 (`BACKEND_URL=http://127.0.0.1:8081 npx next dev`). Do not stop the backend of the user on :8080 (it runs without `--reload`). Headless Playwright must use `http://localhost:3000`, not `127.0.0.1`. The Playwright MCP writes a relative screenshot name into the project root: use an absolute path under `/tmp/playwright-mcp/`.

## Public landing page (2026-09-08)

- `/` is a public page (`frontend/app/landing.tsx`): promo text, the shared `lib/login-form.tsx`, and a "request an account" form. No prices on the page. A signed-in visitor goes to the dashboard (client-side).
- The form posts to `POST /api/account-request` (a Next route; no CAPTCHA, by the choice of the user; limit 3 per hour for each IP and 20 per hour in total, in memory; honeypot field `website`). It calls FastAPI `POST /public/account-request`, which writes the table `account_requests` and sends an email through Resend to `SystemConfig.admin_notify_email` (fallback `resend_reply_to`). The admin reads them on `/admin/requests`.
- The apex domain `slowburnbot.com` is attached to `SlowBurnBotFrontend` (port 8080). DNS is at Porkbun (ALIAS @ to the Railway host). `www.slowburnbot.com` stays the canonical name: `frontend_base_url` in `app/settings.py` (it feeds the Stripe redirects) did not change.
- Owed: set "notify email" in `/admin/config`. Without it the request email goes to the Resend reply-to address or is skipped.

## Base24 theme system (2026-09-08)

- Two layers. SSR default: `frontend/themes/slowburnbot.yaml`, read by `frontend/lib/theme-loader.ts` in `app/layout.tsx` and put in `:root{--base00..--base17}` before the first paint (no backend call; `lib/active-theme.ts` fixes `slowburnbot`). Catalog: table `themes` (`app/models/theme.py`; migration `e1d6e7f8a9b0` seeds slowburnbot, catppuccin-frappe, tokyo-night-storm).
- API: public `GET /themes` and `GET /themes/{slug}` (no auth, because the theme provider runs on the logged-out landing page); admin `POST /admin/themes` and `DELETE /admin/themes/{id}` (409 for a duplicate slug, 400 for the delete of `slowburnbot`). `app/schemas/theme.py` checks the palette strictly (24 keys, `#rrggbb`, lowercase) because it goes into a `<style>` element.
- Admin page `frontend/app/admin/themes/page.tsx`: a gallery of 190 schemes (`frontend/lib/base24-gallery.json`, copied from Portal), paste of a scheme YAML (parser `frontend/lib/base24.ts`, ported from Portal), delete. The choice of a visitor is in localStorage `sbb-theme` (`lib/theme-store.ts`, applied by `lib/theme-provider.tsx` with `paletteCss(palette)`). `/api/themes*` goes through the catch-all proxy to FastAPI.
- The row `slowburnbot` in the database must match `slowburnbot.yaml`: change both together. The 24 slots are Tailwind utilities (`bg-base00`, `text-base05`, `border-base03`) from `@theme` in `globals.css`; the old `text-status-ok/bad` aliases still work.
- Not built: an admin "set default" and a per-user theme saved on the server.
- Phase 2 is open: about 756 hard-coded Tailwind classes such as `text-[#9A968B]` (to `text-base04`) in about 30 page files, and `frontend/lib/bracket.tsx`, `bracket-input.tsx`, `bracket-checkbox.tsx`, `number-input.tsx`, `dropdown.tsx`. The stray hexes `#252322`, `#2e2c2a`, `#555` fold into `base02`, `base11`, `base03`.
