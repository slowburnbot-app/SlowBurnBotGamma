# Release and deploy

How the website, the backend, and the bot client go live. Moved from memory notes on 2026-12-06 (item #128). The rules in `CLAUDE.md` stay the short form.

## Shipping rules (what the user allows)

- `git commit` needs no approval. `git push` and the client release start a live deploy and a build, so wait for approval in the message that triggers them. Approval in one message does not carry to later pushes.
- The word "deploy" from the user approves the whole pipeline with no more questions:
  1. `git add -A && git commit` (descriptive message).
  2. `./scripts/gpush.sh` (bumps `APP_VERSION`, pushes; Railway deploys the website and the backend).
  3. If anything under `bot-client/` changed (`BOT_VERSION` already bumped in the same change): `./scripts/release-bot-client.sh`.
  4. Report the commit ids, the website version, the bot version, and the server sync.
- A bare "commit" means commit only. Never bump `BOT_VERSION` without a bot change.
- Run the commands yourself. Do not ask the user to run git, Railway, or GitHub commands. If a step needs a secret or an interactive login, name that blocker.
- Run the push and the release script in a background Agent when the user wants the prompt back. The Agent prompt must say that the user already approved the push in the main session. Without that line the Agent reads the approval rule and refuses.
- The allowlist in `.claude/settings.local.json` matches only `./scripts/gpush.sh` and `./scripts/release-bot-client.sh`, each as its own Bash call. `bash scripts/release-bot-client.sh` and chains such as `./scripts/gpush.sh && git status` can hit the permission classifier. Use a timeout of 600000 ms for the release script.

## Website and backend

- `scripts/gpush.sh` replaces `git push`. It stops if `frontend/lib/version.ts` has changes. It runs `scripts/bump-frontend-version.mjs` (patch number of `APP_VERSION` only), reads `BOT_VERSION` (never changes it), makes the commit `chore: bump website to v{APP} / client v{BOT}` with `--no-verify`, then pushes with `SKIP_VERSION_BUMP=1`. Extra arguments go to `git push`.
- `githooks/pre-push` is a no-op. A plain `git push` does not bump `APP_VERSION` and does not error.
- Railway deploys on every push, from the dashboard config (not from the repo).
  - Backend service `SlowBurnBotGamma` builds with Railpack, not the root `Dockerfile`. The CMD of that `Dockerfile` does not run in production.
  - A pre-deploy command on the service runs `alembic upgrade head` after the build and before the new version takes traffic. A failed migration keeps the old version live. A new revision file in `alembic/versions/` is enough; no manual step (the manual migration below is for a broken pre-deploy command, or for a migration before a code deploy).
  - Frontend service `SlowBurnBotFrontend` builds from `frontend/Dockerfile` (Next.js standalone).
  - PostgreSQL is a managed Railway service. The internal `DATABASE_URL` resolves only inside Railway. `DATABASE_PUBLIC_URL` works from outside. A manual migration: `railway run --service SlowBurnBotGamma -- bash -c 'DATABASE_URL="$DATABASE_PUBLIC_URL" alembic upgrade head'` (`railway run` runs locally with the Railway variables).
  - `bash scripts/deploy.sh` is the manual override (`railway up` + `railway redeploy`).
- The Railway MCP plugin needs one OAuth grant per environment (`mcp__plugin_railway_railway__authenticate`). If the redirect to localhost fails, paste the redirected URL back and call `complete_authentication`. The Railway CLI does not show deploy or start-command settings; use the MCP or the dashboard.
- The backend runs `_sync_bot_version` at startup (`app/main.py`). It reads `BOT_VERSION` from `main` on GitHub. It only moves `SystemConfig.current_bot_version` forward, and only when the EXE and the Docker image already exist.

## Bot-client release

1. Bump `BOT_VERSION` in `bot-client/burnBot_version.py` by hand. The release script does not do it.
2. Commit.
3. `./scripts/gpush.sh`.
4. `./scripts/release-bot-client.sh`. It pushes `main`, then creates and pushes the tag `bot-client-v{X.XXX}`. The tag starts `.github/workflows/release-bot-client.yml`. The script polls `POST /admin/sync-bot-version` every 20 seconds for up to 20 minutes. The endpoint answers 202 while an artifact is missing and 200 when the EXE and the Docker image exist. On 200 the server moves `current_bot_version` and the dashboard banner changes. A build takes 3 to 5 minutes.

- Needs `ADMIN_EMAIL` and `ADMIN_PASSWORD` in `.env` at the repo root.
- `main` must be current on GitHub before the tag. The sync endpoint reads `BOT_VERSION` from `main`, not from the tag. Push a tag by hand only after you push `main`. Never call the sync endpoint by hand during a build.
- Watch a build: `gh run watch --repo slowburnbot-app/SlowBurnBotGamma`.
- Artifacts: Windows EXE `releases/windows/SlowBurnBot-{ver}.exe` and `-latest.exe` in the bucket (5 most recent kept); Docker image `ghcr.io/slowburnbot-app/slowburnbotgamma/slowburnbot-client:{ver}` and `:latest`.
- macOS and arm64 do not gate the release. `/admin/sync-bot-version` reports `macos_ready` and `arm64_ready` only, so a flaky runner cannot block Windows and Linux.
- The gate (`ghcr_image_has_tag` in `app/services/github_actions.py`) sends a HEAD for the image tag with an `Accept` header that has 3 types: the OCI index, the OCI manifest, and the Docker manifest. Since v1.229, `docker/build-push-action` pushes OCI manifests. Without the OCI manifest type, GHCR answers 404 for `:<ver>-arm64`, and for `:<ver>` until the `linux-manifest` job writes the index.

### Failure cases

- **glibc.** PyInstaller binds the Linux binary to the glibc of the build runner. The image `python:3.12-slim` (Debian trixie) has glibc 2.41. The `linux` job is pinned to `ubuntu-24.04` (v1.220 built on a newer runner, needed glibc 2.42, and crash-looped). `scripts/check_glibc.py` runs in the `linux` and `linux-arm64` jobs and fails the build before the image push when a bundled library needs more glibc than the image has. The log line reads `check_glibc: N libraries read; highest need: 2.38 (...); runtime glibc: 2.41`. `Dockerfile.linux` is CRLF: strip `\r` from parsed values. A text scan of a onefile binary or a test start does not work: the onefile bundle is compressed and a start stops at the activation prompt. Since v1.229 the Linux build is a folder (onedir): give the folder to `check_glibc.py`, and it reads each ELF file in it (no PyInstaller needed). Local test: `--max 2.41` gives exit 0, `--max 2.30` gives exit 1.
- **amd64 image: chromedriver 404 (wget exit code 8).** Google can publish a stable Chrome `.deb` before Chrome for Testing has the driver of that exact version (2026-12-09: `.deb` 159.0.8154.58, driver only for .59; the `linux` job of v1.227 failed at "Build and push Docker image"). From v1.228, `Dockerfile.linux` falls back to `LATEST_RELEASE_<major.minor.build>`. The build log then shows `chromedriver <ver> not published; using <ver>`. Read a failed job log before the run ends with `gh api repos/slowburnbot-app/SlowBurnBotGamma/actions/jobs/<job id>/logs` (`gh run view --log-failed` waits for the whole run).
- **The build stays `queued` and the script stops after 20 minutes** ("build did not complete within 20 min"). On 2026-12-30 (v1.233) no runner took a job for 4 hours 25 minutes. The cause was the GitHub incident "Run start delays for Actions runners", which the status page showed only 2 hours 20 minutes after the start. The billing and the Actions settings of the org `slowburnbot-app` were correct. Read `https://www.githubstatus.com/api/v2/summary.json` and wait: a cancel and a rerun do not help. When the run passes, run `./scripts/release-bot-client.sh` again: it accepts the tag that exists, starts no new build, and does the sync. It also pushes `main`, so local commits go out and Railway deploys.
- **Sync returns 502 for the full 20 minutes** while the backend is healthy: the backend call to the GitHub API got 401. Read `railway logs` for the 401. The Railway variable `GITHUB_TOKEN` (a classic token with `public_repo` and `read:packages`, valid 1 year from 2026-11-25; renew by 2027-11) was rejected on 2026-11-25. The user sets the token in Railway; an agent never handles it. Workaround before the fix: confirm the EXE (`object_storage.object_exists`) and `docker manifest inspect <image>:<ver>`, then run the same `UPDATE system_configs SET current_bot_version, current_bot_release_date` that the endpoint runs. `GITHUB_REPO` is `slowburnbot-app/SlowBurnBotGamma` and the repo is public.
- **Push fails with "Invalid username or token".** Git auth goes through the `gh` credential helper (`gh auth setup-git`; the gh account is `BishopMartin`). `gh` prefers an exported `GITHUB_TOKEN` over the stored login, and the release script sources `.env`. The script runs `unset GITHUB_TOKEN GH_TOKEN` after it. Do not put `GITHUB_TOKEN` in `.env` and never put a token in a remote URL (a token in a URL leaked once and was revoked on 2026-09-03). A push that changes `.github/workflows/` needs the `workflow` scope: `gh auth refresh -h github.com -s workflow` (interactive; the user runs it with `!`). Check `gh auth status` first for any auth error.

## Where each version lives

| Version | Source of truth | How it changes | Where it shows |
|---|---|---|---|
| `APP_VERSION` | `frontend/lib/version.ts` | `scripts/gpush.sh` | Dashboard and admin headers (compiled into the bundle) |
| `BOT_VERSION` | `bot-client/burnBot_version.py` | Manual bump before each client release | Client banner, activation, GitHub Actions build, the sync endpoint (reads it through the GitHub Contents API) |
| `SystemConfig.current_bot_version` | DB table `system_configs` | `POST /admin/sync-bot-version` or backend startup | Banner "BurnBotClient vX.XXX released" on `/dashboard/clients` (`GET /desktop-builds/meta`) |
| `DesktopBuild.bot_version` | DB table `desktop_builds`, per slot | Set at slot creation from `current_bot_version`; set at activation from the client value | Per-client "out-dated" badge on `/dashboard/clients` |

- Heartbeats do not report `bot_version`. A client with an old version shows as out-dated only after it activates again. Right after an update the badge is expected.
- `APP_VERSION` and `BOT_VERSION` move independently. A push that touches only the backend or the frontend still bumps `APP_VERSION`.
- Banner shows a wrong version: read `SystemConfig.current_bot_version`. If it is old, run the release script or `POST /admin/sync-bot-version`.
- Footer `APP_VERSION` looks old: the frontend did not redeploy.

## Test a local image on a client before a release

- `update-client.sh` always pulls from GHCR, and `compose.yml` has `pull_policy: always`, so neither starts a local tag. Build the image (the onedir folder from a throwaway `python:3.12-slim` container, then `docker build -f bot-client/Dockerfile.linux --build-arg BOT_VERSION=<ver> --build-arg CHROME_REFRESH=<YYYY-MM>` with the context layout of the workflow: `slowburnbot/` and `entrypoint.sh`). Then use a compose override file with `image: <local tag>` and `pull_policy: never` for the client, and the same steps as `update-client.sh` without the pull (`docker compose -f compose.yml -f <override> create --force-recreate <svc>`, start the sidecar, `docker start -ai <svc>`). The user runs it in the Herdr pane of the client.
- The TUI header shows `version[x][ahead]` while the client is newer than `current_bot_version`. It is a label only. It turns to `current` after the release.
- The local image is not the CI image (the CI Python has larger libraries). After the release, update the test client with `update-client.sh` and watch 1 session with the GHCR image. Check the `Config.Image` of the container: it must show the `ghcr.io/...` name.
- A second build in the same month with the same `python:3.12-slim` digest shows `CACHED` for the apt and noVNC steps in the `linux` and `linux-arm64` jobs (checked 2026-12-11, v1.230).

## macOS client (bot v1.197)

- Bare console binary, not a `.app` bundle, so the INI, profiles, and `runs.json` stay next to the executable as on Windows. Bucket keys `releases/macos/SlowBurnBot-<ver>` and `-latest` (no extension). Download name `SlowBurnBot-clientN`.
- arm64 only (`macos-latest` runner). Add an Intel `macos-13` job only if a customer asks.
- Unsigned. The customer runs `chmod +x` and `xattr -d com.apple.quarantine` after every download (text is in the getting-started block of the clients page). The workflow applies an ad-hoc `codesign -s -` so Apple Silicon runs it.
- `pyautogui` and `pygetwindow` are not in the macOS spec (permission prompts). The Escape fallback in `burnBot_login.py` logs "skipped". `/browser` (manual noVNC browser) works on Linux clients only.
- It has never run on real hardware. Before any customer hears of it: run a throwaway `bot-client-v*` tag, then an end-to-end run on a Mac (TUI renders, Chrome starts with a per-account profile, one action completes).

## arm64 Linux image (bot v1.206)

- Same slot (`linux/docker`) and same `docker run`; Docker picks the architecture. `:latest` is a manifest list for linux/amd64 and linux/arm64.
- `Dockerfile.linux` branches on `TARGETARCH`. arm64 installs Debian `chromium chromium-driver` and links `/usr/bin/google-chrome` to it (Google publishes no linux-arm64 Chrome). `entrypoint.sh` sets `SLOWBURN_CHROMEDRIVER` when `/usr/bin/chromedriver` exists; `_chrome_service()` in `burnBot_accountSession_setup.py` uses it. Process checks match `chrom`.
- Workflow jobs: `linux` (amd64) pushes `:<ver>` and `:latest`; `linux-arm64` (native `ubuntu-24.04-arm`) pushes `:<ver>-arm64`; `linux-manifest` joins both. If arm64 fails, the tags stay amd64-only. The GHCR prune floor is 25, and the prune ignores `latest` and `buildcache-*` (see "Linux image build").
- `entrypoint.sh` removes `/tmp/.X99-lock` and the socket at start. A container restarted by `--restart unless-stopped` keeps the lock, and Xvfb then refuses to start. Test with a lock that names a live pid.
- Diagnosis texts: a stale X lock gives "Server is already active" (Xvfb) and "Missing X server" (Chromium, x11vnc); a binary built on a too-new runner gives "GLIBC_2.42 not found" at start. Open check: `--use-angle=swiftshader` gives WebGL on the Pi.
- The activation lookup in `app/routers/bot.py` takes the newest non-revoked, non-failed row, because `(user_id, client_id)` is not unique in production.
- `piz2w01` (512 MB, no Docker) cannot run it. `pi4b01` (4 GB Pi 4B) is the test host. Chromium started with the client flags there. Open checks: TUI renders, noVNC shows Chromium, login and one action work, RAM per account on 4 GB.

## Linux image build (bot v1.229)

- Onedir build. `SlowBurnBot.linux.spec` makes the folder `dist/slowburnbot/` (the program and `_internal/`). The image holds it at `/app/slowburnbot/`, and `entrypoint.sh` starts `/app/slowburnbot/slowburnbot`. No start unpacks a bundle into `/tmp` (no `/tmp/_MEI*`). The workflow copies the folder with `cp -r`. The Windows and macOS specs stay onefile.
- The Linux spec leaves out the Windows and macOS Selenium Manager programs. The folder keeps the 2 Linux programs (`linux-x86_64`, `linux-arm64`).
- Build cache. The `linux` and `linux-arm64` jobs use `docker/setup-buildx-action` and `docker/build-push-action` with a registry cache: `:buildcache-amd64` and `:buildcache-arm64`. A release with only a bot change takes the Chrome layer from the cache, so the clients download only the new top layers. `provenance: false` keeps each push a single image manifest for the `linux-manifest` job.
- Chrome refresh. The workflow sets `CHROME_REFRESH` to the month (`YYYY-MM`). A new month builds the Chrome layer again and gets the current Chrome. A new digest of `python:3.12-slim` also builds it again. Chrome can be 1 major version behind the stable release (the user chose a monthly refresh, 2026-12-07). Check after a release in the same month with the same base digest: the build log shows `CACHED` for the apt step.
- GHCR package versions. With the cache, 1 release makes 5 versions: the amd64 image, the arm64 image, the index, and the 2 old cache manifests (each cache export leaves the old one with no tag). The prune keeps 25 (about 5 releases) and ignores `^(latest|buildcache-.*)$`.
- Image contents. The Chrome `.deb` installs with `--no-install-recommends` (its recommends pulled cpp, perl, and more). noVNC is the upstream release (v1.6.0, sha256 check) in `/usr/share/novnc`, not the Debian package (it pulled Node.js). websockify 0.13.0 comes from PyPI with `--no-deps` on the Python of the image, not the Debian package (it pulled a second Python and numpy). Only `en-US.pak` stays of the Chrome locales. `unzip` is purged after the chromedriver step. On amd64, `fonts-liberation-sans-narrow` (a recommend of `fonts-liberation`, which the Chrome `.deb` needs) keeps the font list of the older images. arm64 never had `fonts-liberation` and gets no font package. Compare `fc-list` after a change to the apt list.
- The noVNC download fails the build when its sha256 does not match. GitHub can change the checksum of a tag archive (it did once in 2023). If that happens, compare the files of the new archive with the tag, then put the new sha256 in `NOVNC_SHA256`.
- websockify runs without its optional numpy and prints a warning at each start. `_start_vnc_services` in `burnBot.py` sets `PYTHONWARNINGS=ignore` for the child processes, so the warning stays out of the TUI log.
- Local check of 2026-12-07 (a build in `python:3.12-slim`): image 1.43 GB (v1.225: 2.08 GB), folder 63 MB, the same `fc-list` and WebGL vendor and renderer as v1.225, noVNC shows the screen of Xvfb, the bot stops at the activation prompt, and the bot process uses 57.7 MB RSS at the activation prompt. A CI build is larger: the CI Python has larger libraries (`libpython3` 11.9 MB compressed in v1.225, 2.1 MB in the local build).
