---
id: 136
title: Bot client efficiency: 6 changes
task: 0136-bot-client-efficiency-6-changes
repo: ~/projects/SlowBurnBot
branch: main
status: open
created: 2026-12-07
updated: 2026-12-11
---

## Goal

Make the bot client faster and smaller, and make it use less memory, on Windows and on the
Linux Docker image. Do the 6 changes of the efficiency review of 2026-12-06:

1. Smaller Linux image (2.08 GB to 1.48 GB, measured). Change 5 adds about 0.1 GB, because the
   folder is not compressed, so the image after all changes is about 1.58 GB.
2. Remove the unused pandas and webdriver_manager (binary 18.5 MB smaller, 45 MB less memory in
   each client process).
3. Remove the 2 fixed waits in each session (about 15 to 20 s less in each session).
4. Keep the Chrome layer of the image between releases (a release with only a bot change
   downloads about 75 MB).
5. A folder (onedir) build for Docker (no 153 MB unpack into `/tmp` at each start).
6. Limit the Chrome disk cache to 256 MB (about 8 GB less disk for the 9 profiles in use).

## Context

- Release A shipped on 2026-12-07 (the user said "deploy"): commit `23aec98` (only the 8 release
  A files), `gpush.sh` commit `d5c400c` (`APP_VERSION` 1.733), tag `bot-client-v1.226`, workflow
  run 47873335347 (windows, macos, linux, linux-arm64, linux-manifest: all success). The server
  moved `current_bot_version` to 1.226. `:latest` and `:1.226` are the same index (amd64 and
  arm64, Docker manifest types). Railway: backend and frontend deploys of `d5c400c` are
  `SUCCESS`. The user updated clients 01 to 04 with `update-client.sh` on 2026-12-07 (the
  `bot.version` label of each container is 1.226). Step 11 compares 2026-12-04 to 2026-12-06
  (before) with 2026-12-08 to 2026-12-10 (after); it is due on 2026-12-10 or later.
- Steps 12 to 18 and 20 are done (2026-12-07), not committed (the user chose to write release B
  now; see Decisions). The files of release B: `bot-client/Dockerfile.linux`,
  `bot-client/entrypoint.sh`, `bot-client/SlowBurnBot.linux.spec`, `bot-client/burnBot.py`,
  `scripts/check_glibc.py`, `.github/workflows/release-bot-client.yml`,
  `docs/release-and-deploy.md`, and `bot-client/burnBot_version.py` at 1.227 (step 21). Do not
  stage them with release A. State 2026-12-11: release B (1.229) and release 1.230 (the daily roll fix, see below) are shipped, and the 4 clients run 1.230. Steps 1 to 24 are done. Open: step 25 only (due 2026-12-14). Before: steps 19 and 21 to 24 were open; step 11 was done (2026-12-11). Note: the client is at 1.228 now (commit `5757de0` and later), so release B needs `BOT_VERSION` 1.229, not 1.227; rebuild the image of step 19 with the new version.
- Release B details (2026-12-07): noVNC v1.6.0 sha256
  `5066103959ef4e9b10f37e5a148627360dd8414e4cf8a7db92bdbd022e728aaa`; websockify 0.13.0 (the
  latest on PyPI) through `ARG WEBSOCKIFY_VERSION`; `apt-get purge -y unzip` (no
  `--auto-remove`); the arm64 locale step runs only if `/usr/lib/chromium/locales` exists; the
  workflow uses `docker/setup-buildx-action@v4` and `docker/build-push-action@v7` (the current
  majors; v7 has the inputs `context`, `file`, `push`, `provenance`, `build-args`, `tags`,
  `cache-from`, `cache-to`) and `mode=max` for the cache; `login-action` stays at v3. The month
  comes from `date -u +%Y-%m` in the new step "Prepare the build context" of each job.
- Step 18 results (2026-12-07): the new image `slowburnbot-client:1.227-local` (ID
  `609d6ec59cf7`, built from the working tree with `BOT_VERSION` 1.226 in the binary) is
  1.43 GB. The first build lacked 4 fonts (Liberation Sans Narrow): `fonts-liberation-sans-narrow`
  was a recommend of `fonts-liberation`, so the apt list has it now, and `fc-list` is the same
  as in 1.225 (24 entries). The same WebGL vendor and renderer (ANGLE, SwiftShader). Chrome and
  chromedriver 158.0.8127.107 (1.225 has .88). websockify from `/usr/local/bin` starts with the
  arguments of `_start_vnc_services`; with `PYTHONWARNINGS=ignore` the numpy warning is gone
  (without it, a `UserWarning` shows). A noVNC connection from the headless Playwright browser
  showed the screen of Xvfb with a Chrome test page. The bot stops at the activation prompt as
  1 process (57.7 MB RSS), and `/tmp` has no `_MEI*`. The folder (63 MB) has only the 2 Linux
  Selenium Manager programs. `check_glibc.py` on the folder: exit 0 with `--max 2.41` (highest
  need 2.38), exit 1 with `--max 2.30`, exit 2 for a folder with no library. Not tested: the
  arm64 build, the workflow on GitHub (no `actionlint` on FinchServ; the YAML parses), and the
  registry cache on GHCR (steps 22 and 24 check them).
- For step 19: build the folder and the image again if a file in `bot-client/` changes after
  2026-12-07 (for example a correction after the log check of step 11). The local image is now
  ID `7d8cb6d384a5` (built again after review finding 6).
- Review of the full diff (2026-12-07, Opus sub-agent, new context): no bug that breaks at run
  time or in CI; release A works without the release B files. Findings and their state:
  1. Item B weakens the guard: with a wrong user (@B) logged in, no `xdt_viewer` marker, and
     the session account (@A) anywhere on the page (an account switcher, suggestions), the
     fallback gives @A and the guard passes. Done: the user chose to revert item B (see
     Decisions); `check_login` has the old fallback again, and the 8 tests of the helper are gone.
  2. No 12 s wait after a login check: a late notifications prompt can stay open. In the plan
     (a count in step 11).
  3. The 8 s poll is not a hard limit (1 driver call can block about 120 s). Decided against:
     the old code made the same call after its `sleep(8)`.
  4. The folder mode of `check_glibc.py` also reads the Selenium Manager programs, so a future
     Selenium can stop a release with no real cause. Decided against: the failure is safe.
  5. GitHub can change the checksum of a tag archive. Done: a failure case in the doc.
  6. arm64 had no `fonts-liberation`, so the font package changed its font list. Done: the
     package is in the amd64 branch only; amd64 `fc-list` is still the same; an arm64 check is in
     step 22.
- Step 9 results (2026-12-07): the local build (throwaway `python:3.12-slim` container, glibc
  2.41) is 36.0 MB. It is smaller than a CI build because the CI Python (`setup-python`) has
  larger libraries (`libpython3` 11.9 MB in 1.225, 2.1 MB here). Estimate for a CI build: 74.8 MB
  of 1.225 minus the entries that are gone = 48.9 MB (the plan expected 56 MB). Gone: numpy,
  numpy.libs (OpenBLAS), pandas, dateutil, dotenv, webdriver_manager, and the standard modules
  that only pandas pulled in (`sqlite3`, `xml`, `zoneinfo`, `unittest`, `pdb`, `cmath`); no code in
  `bot-client/` uses them, also not by a dynamic import. `check_glibc.py`: highest need 2.38,
  exit 0 with `--max 2.41`, exit 1 with `--max 2.30`. Memory of the Python process at the
  activation prompt (throwaway containers from the 1.225 image, no network, empty `/data`): 1.225
  102.8 MB RSS (100.4 MB PSS), new 57.6 MB RSS (55.2 MB PSS), so 45 MB less. The plan expected
  73 MB, from 118 MB on a client in use; the activation prompt has a lower base.
- Step 6: `--disk-cache-size=268435456` is at the end of `setup_chrome_options`. A run with the
  real Selenium gave the flag with no INI value, and kept `--disk-cache-size=1000` from the INI.
- Step 7: the header has 3 types now. A HEAD to GHCR with the old and the new header gave 200
  for `1.225` and `latest` (both are Docker manifest lists) and 404 for a missing tag.
- Step 8: 5 stubs in `tests/_stubs.py`; `tests/test_check_login.py` has 10 tests (the wait
  helper and `_extract_logged_in_username`; the 8 tests of item B are gone with item B); all 84
  tests pass.
- Step 5 (item B) was done, then reverted on 2026-12-07 (review finding 1, the decision of the
  user): the fallback block of `check_login` is the same as at HEAD again. Step 2: 6 import and requirement lines removed. Step 3: the poll replaces `time.sleep(8)`; a run of the loop from the file with
  a fake driver gave 0.00 s (ready at once), 1.00 s (2 errors, 2 `loading`), and 8.00 s (limit).
  Step 4: `_wait_login_form_or_viewer`, `_LOGIN_STATE_SCRIPT`, and `_VIEWER_MARKER` are above
  `check_login`; a run of the helper from the file with a fake driver and a fake clock gave the
  expected result in 6 cases, and Node.js ran the script with a fake document (`form`,
  `viewer`, `null`). The `except TimeoutException` after the call stays, as the plan says.
  The plan has the results of the review of 2026-12-07. The user answered all
  open decisions on 2026-12-07 (see Decisions). The next step is step 11 (after the user updates
  the clients), then 19. Line numbers after
  line 1892 of `burnBot_accountSession_setup.py` are now 16 higher than in the plan (step 2
  removed 1 line, step 3 added 17). In `burnBot_login.py` now: `_wait_login_form_or_viewer`
  962, `check_login` 988, the fallback 1052, the `CHECK_ERROR` branch of the caller 1608, the
  guard 1710 (`_extract_logged_in_username` stays at 328).
- Measurements of the efficiency review (2026-12-06, on FinchServ, in throwaway containers and
  from 57 sessions in the run logs):
  - Image 2.08 GB; the apt layer is 1.18 GB. The Chrome `.deb` installs without
    `--no-install-recommends`. It pulls cpp, perl, and more. The Debian `novnc` package pulls
    Node.js. The Debian `websockify` package pulls Debian Python 3.13 and numpy. `gnupg` is not used.
  - A test image with the changes of step 12 (change 1) was 1.48 GB. In it, Chrome 158 and
    chromedriver started, WebGL rendered with SwiftShader, and `vnc.html` answered HTTP 200. The
    bot itself did not run in that image. The test image is deleted.
  - Binary 74.7 MB compressed, 174.6 MB unpacked. pandas, numpy, and OpenBLAS are about 18.5 MB
    compressed. The pandas import adds 45 MB of memory (36 MB to 81 MB) and about 0.2 s.
  - Idle client: `slowburnbot` 118 MB, Xvfb 74 MB, websockify 37 MB, x11vnc 20 MB. Chrome adds
    about 380 MB PSS on an empty page.
  - Session: Chrome start median 8.4 s (the fixed `time.sleep(8)`), login check median 28.4 s
    (a logged-in session always waits the full 12 s for the `username` field), start to ready
    median 42.1 s.
  - Each Chrome profile is about 1.7 GB: HTTP cache 1.2 GB, code cache 290 MB.
  - Every release builds the apt layer again, so each update downloads Chrome again. The 4
    clients on FinchServ share 1 image store, so this is 1 download for each release on FinchServ.
- Code facts that the plan uses:
  - The only uses of pandas and webdriver_manager are the import lines (a search found no other
    use). No code in `bot-client/` uses a package that only pandas or webdriver-manager brought in
    (`tzdata`, `pytz`, `dateutil`, `dotenv`, `packaging`, `six`). No spec file names pandas.
  - Docker starts the bot with `/data/burnBot_config.ini`, and `get_project_dir()` takes the
    folder of the INI. A onedir build does not change the data paths. `compose.yml` sets no
    entrypoint and no command. No `slowburnbot` folder exists in the build paths.
  - The noVNC URL is `http://localhost:6080/vnc.html`. The upstream noVNC tarball has `vnc.html`.
  - `_start_vnc_services` in `bot-client/burnBot.py` starts `websockify` from `PATH`. It removes
    `LD_LIBRARY_PATH` only from the environment copy for the child processes (`clean_env`). It
    runs after the activation (`bot-client/burnBot.py:549`), and `_drain` copies each output line
    of the child processes into the TUI log.
  - `scripts/check_glibc.py` reads only a onefile archive (`CArchiveReader`).
  - The workflow uses a plain `docker build` with no cache. The prune step keeps 15 versions and
    ignores `^latest$`.
  - The clients get a new image only when the user runs `~/services/slowburn/update-client.sh`.
    This script always pulls from GHCR, so it does not work for an image with a local tag.
  - No `driver.get()` runs before `bot-client/burnBot_accountSession_setup.py:1893`. The tab is
    blank there, so a poll for the window and `document.readyState` ends at once. Line 1938 has a
    `time.sleep(2)`, and up to 5 profile checks come after it.
  - The tests run with no Selenium and no psutil (`tests/_stubs.py` has mocks). `burnBot_login`
    imports in the test environment with 5 more stubs after change 2 (tried on 2026-12-07).
    `WebDriverWait`, `By`, and `TimeoutException` are mocks there.
  - The caller of `check_login` has a guard (`bot-client/burnBot_login.py:1672`): when the check
    gives the name of a different user, the session stops and does not log in, because a login in
    that state can link 2 Instagram accounts. The caller starts a new check when `check_login`
    gives `CHECK_ERROR` (line 1575).
  - The username fallback of `check_login` (lines 1019 to 1026) gives the first `"username":"..."`
    text of the page that has more than 3 characters and is not `sign up` or `log in`.
    `_extract_logged_in_username` (line 328) has the same fallback; this item does not change it.
- Facts from the review of 2026-12-07:
  - websockify 0.13.0 uses numpy only if it is there (`websockify/websocket.py:27`). Without
    numpy it prints a warning of 2 lines at each start. `bot-client/requirements.txt` feeds only
    the PyInstaller bundle; websockify runs on the Python of the image and cannot use the bundle.
  - The release gate (`ghcr_image_has_tag`, `app/services/github_actions.py:64`) sends an `Accept`
    header with the OCI index type and the Docker manifest type only. A test on GHCR with a public
    image of another project: a HEAD for an OCI manifest gave 404 with this header, and 200 when
    the header had `application/vnd.oci.image.manifest.v1+json`.
  - Docker docs: the registry cache works with the default `docker` driver only if the containerd
    image store is on, so the workflow needs `docker/setup-buildx-action`. The image exporter of
    that driver uses OCI media types by default (`oci-mediatypes`, default `true`).
  - With an OCI manifest and the header of today, `image_ready` is false until the
    `linux-manifest` job writes the index, `arm64_ready` is always false, and the gate never opens
    if the arm64 job fails.
  - Each cache export leaves the old cache manifest with no tag. With the cache, 1 release makes
    5 package versions (amd64 image, arm64 image, index, 2 old cache manifests), not 3.
  - The cache key of the apt layer includes the digest of `python:3.12-slim`. The layer builds
    again when this tag moves, and when `CHROME_REFRESH` changes.
  - `bot-client/Dockerfile.linux` installs `gnupg` and has no key step.
  - Not tested: the PyInstaller bootloader sets the library path of a onedir build (step 18 is the
    test), and Chrome trims a cache that is above the limit at its next write (step 11 is the test).
  - Not tested: the paths of the Selenium Manager programs in the PyInstaller build (step 16
    confirms them in the build output).
- Findings of the review of 2026-12-07 and their state:
  - Other review 1 (websockify fails without numpy): decided against, numpy is optional. Only the
    warning is in the plan (step 13).
  - Other review 2 (the `readyState` poll ends too early): in the plan (step 3). No new minimum
    wait: line 1938 has one.
  - Other review 3 (onedir and `LD_LIBRARY_PATH`): decided against as written. The related gap is
    in the plan (step 19).
  - Other review 4 (the script of change 3b is not specified): in the plan (step 4).
  - Other review 5 (the cache stays above the limit): decided against; the check of step 11 stays.
  - Other review 6a (fonts, full session): in the plan (steps 18 and 19).
  - Other review 6b (`gnupg` for the Chrome key): decided against, the Dockerfile has no key step.
  - Other review 6c (`provenance: false`): in the plan (step 17).
  - Other review 6d (old "Nuitka" comment): in the plan (step 14, item C).
  - Release gate and `docker/setup-buildx-action`: in the plan (steps 7, 17, 22).
  - Prune count 25: in the plan (step 17).
  - Cache and the base image: in Decisions (D2) and in the plan (step 24).
  - Test on a helper: in the plan (steps 4 and 8).
  - Text of change 3a: in the plan (step 3).
  - websockify warning: in the plan (step 13).
  - Test on client02 before release B, and the rollback: in the plan (steps 19 and 23).
  - Failure counts in the log review: in the plan (step 11).
  - Text errors (step number, image size): corrected in Goal and Context.
  - Note on release B for Windows customers: in Decisions (D3).
- Beyond the ask (each item has its own yes from the user, 2026-12-07; see Decisions):
  - A. Remove the Selenium Manager programs for Windows and macOS from the Linux build only
    (11 MB compressed). Step 16.
  - B. Correct the username fallback in `check_login`, with the guard of the caller kept. Step 5.
    Reverted on 2026-12-07 (see Decisions).
  - C. Correct the 2 old "Nuitka" comments. Step 14.
- Not in this item (the decision of the user): the old profiles on client01 (`user_marketalleygin`,
  `user_timeforashifty`, `user_triagespirits`, about 3.9 GB) and
  `user_timeforashifty.bak-20261110` on client03 (287 MB). Windows `upx=True`.

## Decisions

- 2026-12-07, D1 (the user): change 4 uses a registry build cache. Reason: one Dockerfile, and
  the glibc check does not change.
- 2026-12-07, D2 (the user): the image gets a new Chrome once a month (`CHROME_REFRESH` is the
  month). Reason: fewer large downloads. The recommendation was once a week. Chrome can be 1
  major version behind the stable release. The image also gets a new Chrome when
  `python:3.12-slim` moves to a new digest.
- 2026-12-07, D3 (the user): 2 releases. Release A has the code changes for all platforms, the
  gate change, and item B. Release B has the Docker image changes and the items A and C. Reason:
  the run logs confirm release A before release B. Release B also builds a new Windows EXE and a
  new macOS binary, and the dashboard shows the v1.227 banner, with no change for the customers
  on Windows and macOS.
- 2026-12-07, item A (the user): yes, for the Linux build only. Reason: the local checks can
  confirm it, and no local test exists for the Windows and macOS builds.
- 2026-12-07, item B (the user): yes, in release A, and the guard of the caller stays. If the
  name of the account of the session is in the page, the fallback gives that name. If only other
  names are in the page, the result stays as today (the session stops with "logged in as @x").
  Reason: a version that counts such a page as logged out sends it to the login step, which goes
  around the guard against linked accounts.
- 2026-12-07, item B reverted (the user, after review finding 1): with a wrong user logged in
  and the session account anywhere on the page (an account switcher, suggestions), item B let
  the wrong user pass the guard. A version "the account only if no other name" gives the same
  result as the old code. Reason: a false stop is a safe failure that shows in the log; a pass
  with the wrong user is silent. Release A has no item B. The count of `refusing to switch
  accounts` in step 11 gives the data for a later decision.
- 2026-12-07, item C (the user): yes, in release B. Reason: only comment text, and the plan
  already edits the lines next to both comments.
- 2026-12-07, release gate: add the OCI manifest type to the `Accept` header of the gate, and
  ship it in release A. Reason: the build action of change 4 pushes OCI manifests, and the gate
  must accept them before release B. The alternative (`oci-mediatypes=false` in the workflow)
  keeps a gate that accepts only 2 of the valid types.
- 2026-12-07, test before release B: run the local image on `slowburn-client02` for 1 session
  before `:latest` moves, and keep a rollback line. Reason: `_start_vnc_services` runs after the
  activation, so the local check does not start x11vnc and websockify from the bot.
- 2026-12-07, tests: put the wait of change 3b and the fallback of item B in helpers and do the
  tests on the helpers. Reason: the test environment has no Selenium, so a test of the full
  `check_login` does not work.
- 2026-12-07, websockify warning: set `PYTHONWARNINGS=ignore` for the child processes. Reason:
  numpy for the image is about 60 MB, and the warning adds 2 lines to the TUI log at each start.
- 2026-12-07, prune: keep 25 package versions. Reason: 5 versions for each release, 5 releases.
- 2026-12-07, release B work (the user): write steps 12 to 18 now in the working tree, not
  committed, apart from release A. At "deploy" for release A, commit only the release A files
  by name. Release B ships only after the log check of step 11 and the client02 test of step 19.

## Release 1.230 (2026-12-11, not part of the 6 changes)

The user found that a client restart re-rolls the daily run maximum (`marketalleygin` stopped at `[2/2]`, then ran `[3/3]` after the restart). Cause: the random offset of the maximum and the start offset lived in memory only (`bot-client/burnBot.py` roll block). Fix: `RunCounter.get_or_roll_daily()` saves the roll in `burnBot_runs.json` with the count; 11 tests in `tests/test_run_counter.py`. Commit `cf1daae`, `gpush.sh` commit `95ec1b1` (`APP_VERSION` 1.738), tag `bot-client-v1.230`, run 48876216576 all success, server synced to 1.230, Railway backend `cdbc226b` and frontend `7bb71833` `SUCCESS`; the release script showed `image=True macos=True arm64=True`. The clients still need `update-client.sh`; the first start of 1.230 rolls once for an account that already has a count today.

## Dead ends

- Xvfb without GLX: WebGL still works, but the memory of Xvfb did not change (29 MB to 34 MB in both).
- Lean Chrome flags (for example `--disable-component-update`): 380 MB against 379 MB PSS. No gain.
- `shm_size` in `compose.yml`: Chrome runs with `--disable-dev-shm-usage`, so the setting has no effect.

## Plan

1. [x] Get the answers of the user to D1, D2, and D3, then ask about the items A, B, and C, 1 at a time.
2. [x] Change 2: remove the `pandas`, `safe_sort`, and `ChromeDriverManager` imports in `bot-client/burnBot_imports.py` (lines 26, 29, 44) and at `bot-client/burnBot_accountSession_setup.py:11`; remove `pandas` and `webdriver-manager` from `bot-client/requirements.txt`.
3. [x] Change 3a: at `bot-client/burnBot_accountSession_setup.py:1893`, replace `time.sleep(8)` with a poll every 0.25 s until `driver.window_handles` has a window and `document.readyState` is `complete`, limit 8 s, and a debug line with the time of the wait; the poll catches each exception and never raises; keep the verification block at line 1896 (it owns the retry) and the `time.sleep(2)` at line 1938.
4. [x] Change 3b: in `bot-client/burnBot_login.py`, add the helper `_wait_login_form_or_viewer(driver, timeout=12.0, poll=0.5)` that uses only `driver.execute_script` and `time`; the script is `return document.getElementsByName('username').length ? 'form' : (document.documentElement.outerHTML.indexOf(arguments[0]) !== -1 ? 'viewer' : null);` with the marker `"xdt_viewer":{"user":{"username":"` as the argument; it returns `"form"`, `"viewer"`, or `None` at the limit; a poll that raises counts as no sign, and if every poll raised, the helper raises the last exception; at line 999 `check_login` calls the helper in place of the `WebDriverWait`, and the code after the wait stays the same.
5. [x] Reverted on 2026-12-07 (see Decisions); `check_login` has the old fallback. Was: Item B: in `bot-client/burnBot_login.py`, move the username fallback of `check_login` (lines 1019 to 1026) into the helper `_fallback_logged_in_username(page_source, account)`; if `account` is given and a match is equal to it (case ignored), the helper returns `account`; if not, it returns the first match that passes the filter of today (more than 3 characters, not `sign up`, not `log in`), or `None`; `check_login` returns `True` with this name as today, so the guard at line 1672 stays in effect; do not change `_extract_logged_in_username`.
6. [x] Change 6: in `setup_chrome_options` (`bot-client/burnBot_accountSession_setup.py`), add `--disk-cache-size=268435456` on all platforms, unless the INI `add_argument` already sets `--disk-cache-size`.
7. [x] Release gate: at `app/services/github_actions.py:64`, add `application/vnd.oci.image.manifest.v1+json` to the `Accept` header of `ghcr_image_has_tag` (check the line endings first with `grep -c $'\r'`).
8. [x] Tests: add stubs for `psutil`, `selenium.webdriver.chrome`, `selenium.webdriver.chrome.options`, `selenium.webdriver.chrome.service`, and `selenium.webdriver.support.wait` to `tests/_stubs.py`; add `tests/test_check_login.py` for `_wait_login_form_or_viewer` (fake driver and a patched `time`: the marker gives `"viewer"` with no wait; the form gives `"form"`; no sign gives `None` at the limit; 1 poll that raises does not stop the wait; if every poll raises, the helper raises), for `_fallback_logged_in_username` (the account name wins when it is not the first match, case ignored; with no account name in the page the result is the first valid name; no `"username":"` text gives `None`), and for `_extract_logged_in_username`; run `.venv/bin/python -m unittest discover -s tests -t .`.
9. [x] Local check: build the Linux binary in a new venv from the new requirements; expect about 56 MB, no pandas or numpy in the archive, idle memory about 73 MB in a throwaway container from the current image.
10. [x] Set `BOT_VERSION` to 1.226 in `bot-client/burnBot_version.py`, commit, and release A only when the user says "deploy".
11. [x] Done 2026-12-11. Run logs: 22 sessions before (2026-12-04 to 2026-12-05; no sessions on 12-06), 46 after (2026-12-08 to 2026-12-10; v1.226 and v1.228). Chrome start median 8.4 s to 0.6 s (plan: under 2 s). Login check median 28.4 s to 16.7 s (plan: about 16 s). All 46 sessions after ran to DONE. Counts in both windows: `connection verification failed` 0, `chrome driver connected on 2nd attempt` 0, `check: login form detected` 0, `refusing to switch accounts` 0; the text of these lines was not checked against a log that has them, so the 0 counts are weak. 0 `failure` records after (2 `like-verify` before). The 1 `notifications prompt detected` line after was dismissed. HTTP cache of the profiles in use: 237 MB (client02), 244 MB (client04), 234 MB (client01 thistlefinchdistillery); client01 theburleybar is still 765 MB after 5 sessions with the flag (Chrome trims slowly; check again at the next review; nothing deleted). Old profiles with no use since 2026-11 are not in this item.
12. [x] Change 1 in `bot-client/Dockerfile.linux` (CRLF): Chrome `.deb` with `--no-install-recommends`; no `gnupg`, `novnc`, or `websockify` from apt; noVNC v1.6.0 upstream tarball with a sha256 check into `/usr/share/novnc`; `pip install --no-cache-dir --no-deps websockify==<pinned>`; delete the Chrome locales except `en-US.pak` (amd64 and arm64); purge `unzip`.
13. [x] websockify warning: in `_start_vnc_services` (`bot-client/burnBot.py:273`), set `clean_env['PYTHONWARNINGS'] = 'ignore'` after the 2 variables are removed.
14. [x] Item C: change "Nuitka" to "PyInstaller" in the comment at `bot-client/burnBot.py:270` and in the comment of `SLOWBURN_FROZEN` in `bot-client/Dockerfile.linux`; change no code.
15. [x] Change 5: onedir build in `bot-client/SlowBurnBot.linux.spec` (`exclude_binaries=True` and `COLLECT`); copy the folder to `/app/slowburnbot/` in `bot-client/Dockerfile.linux`; start `/app/slowburnbot/slowburnbot` in `bot-client/entrypoint.sh`; add a folder mode to `scripts/check_glibc.py`; copy the folder (`cp -r`) and check it in `.github/workflows/release-bot-client.yml`.
16. [x] Item A: in `bot-client/SlowBurnBot.linux.spec`, remove the entries under `selenium/webdriver/common/windows/` and `selenium/webdriver/common/macos/` from `a.datas` and `a.binaries` (confirm these paths in the build output first); do not change `bot-client/SlowBurnBot.spec` and `bot-client/SlowBurnBot.macos.spec`.
17. [x] Change 4 in `.github/workflows/release-bot-client.yml` and `bot-client/Dockerfile.linux`: `ARG CHROME_REFRESH` used in the apt step, set to the month (`YYYY-MM`) by the workflow; `docker/setup-buildx-action`, then `docker/build-push-action` with the registry cache tags `:buildcache-amd64` and `:buildcache-arm64` and `provenance: false`, in the `linux` and `linux-arm64` jobs; the prune step ignores `^(latest|buildcache-.*)$` and has `min-versions-to-keep: 25`.
18. [x] Local check of the new image against the current image: the same `fc-list` font list (stop and add the missing font package if not), the same WebGL vendor and renderer, Chrome, chromedriver, Xvfb, and websockify work, a noVNC connection shows the screen of Xvfb (not only HTTP 200 for `vnc.html`), the bot stops at the activation prompt, no `/tmp/_MEI*`, the folder has the Selenium Manager program for Linux only, `check_glibc.py` on the folder gives exit 0 with `--max 2.41` and exit 1 with `--max 2.30`, image about 1.58 GB.
19. [x] Passed 2026-12-11 (the user watched noVNC: all worked). Client02 ran a session from the local image (14:05 to 14:12 and later): `services ready`, no websockify warning, no error, Chrome on the 1st attempt, login check 17 s, `follow[suggested]` 6/6, 2 `watch[reels]`; 1 `slowburnbot` process, no `_MEI*`; the TUI header shows `[ahead]` (the server value is 1.228; this is only a label). The end of the session (`DONE`) was not seen when I wrote this: check the run log of client02 with the check of step 22. Client02 still runs the local image; `update-client.sh` replaces it at step 23. (2026-12-11: the image is built again from the tree: `slowburnbot-client:1.229-local`, ID `6d2895b7d10f`, 1.42 GB, label 1.229; `BOT_VERSION` is 1.229 in the working tree, not committed; `check_glibc.py` on the folder: exit 0, highest need 2.38; Chrome 159.0.8154.58, chromedriver .59 (the 1.228 fallback worked); the bot stops at the activation prompt. Start script for client02, no pull: `bash /tmp/claude-1000/s/688356902978/scratchpad/client02-local.sh` (it uses the override file `client02-local.yml` in the same folder; it does not change `compose.yml`). Client02 had no next run on 2026-12-11 (`max runs [2/2]`), so the test session starts at its next scheduled run.) Test before release B: give the image of step 18 a local tag; agree with the user on the commands that start `slowburn-client02` from a local tag (`update-client.sh` pulls from GHCR); the user runs 1 session and watches it in noVNC (the login check and 1 action work, the TUI log shows `services ready` and no websockify warning); stop if the session fails.
20. [x] Update `docs/release-and-deploy.md` (onedir, the glibc check of a folder, the build cache, the Chrome refresh each month and the base image, the prune rule, the `Accept` header of the gate).
21. [x] Done 2026-12-11 (the user said "proceed" to the question "deploy release B now?"). `BOT_VERSION` 1.229; commit `82c4db6` (the 8 release B files; the doc and the font comment say v1.229, not v1.227); `park: update #136` `6bbbc9c`; `gpush.sh` commit `4cb60b8` (`APP_VERSION` 1.737); tag `bot-client-v1.229`; workflow run 48855982989: windows, macos, linux, linux-arm64, linux-manifest all success. The server moved `current_bot_version` to 1.229. Railway: backend `604dd6d6` and frontend `02d03a6d` are `SUCCESS`.
22. [x] Done 2026-12-11. `:latest` is an OCI index with linux/amd64 and linux/arm64 (`docker buildx imagetools inspect`). The release script showed `arm64=True` early and then the sync; the final `image` value was not printed. On `pi4b01` (aarch64): `fc-list` of `:1.229-arm64` is the same as of the old `:latest` there (that image is 1.210, not 1.225; 8 entries); Chromium and chromedriver 156.0.8078.149, noVNC and websockify are in place. The pull left the `1.229-arm64` image on `pi4b01` (about 1.6 GB, 100 GB free). Original text: After release B: check that the release script shows `image=True` and `arm64=True`, and that `docker buildx imagetools inspect` of `:latest` shows amd64 and arm64; on `pi4b01` (or an arm64 host), check that `fc-list` of the arm64 image of 1.227 is the same as of 1.225 (no local arm64 test was possible).
23. [x] Client02 done 2026-12-11: it runs the GHCR image (`67b09697b918`, 1.47 GB, label 1.229) and the session of 15:00 to 15:08 UTC-5 ended in `DONE`, `session complete - no issues` (login check ok, `Like-post[homepage]` 15/15, 2 `explore[post]`, `watch[reels]`, `Follow[suggested]` 6/6); no traceback, no warning; run log in the backend: Chrome start 0.45 s, login check 15.5 s. The count `[4/2]` is a manual run above the daily maximum. Clients 01, 03, and 04 were updated to 1.229 on 2026-12-11 (same image ID `67b09697b918`; each restart re-rolled the daily run maximum: see release 1.230 below). Original text: The user updates `slowburn-client02` first and watches 1 session in noVNC, then updates clients 01, 03, and 04. Rollback if client02 fails: ask the user, then set the `image:` of client02 in `~/services/slowburn/compose.yml` to `:1.226` and run `update-client.sh` again.
24. [x] Done 2026-12-11 with release 1.230 (run 48876216576, the same month and the same base image as 1.229): in the `linux` and `linux-arm64` jobs the apt and Chrome step (`[2/8]`) and the noVNC step show `CACHED`, and the log has `importing cache manifest from ...:buildcache-amd64` and `-arm64`. The digests of the layers were not compared. Original text: At the next release after B in the same month and with the same digest of `python:3.12-slim`: check that the build log shows `CACHED` for the apt step and that the apt layer has the same digest in both versions. A new month or a new base digest explains a build with no `CACHED`.
25. [ ] Checks for the next run-log review (about 2026-12-14): (a) the HTTP cache of `user_theburleybar` on client01 (`/data/ChromeUserData/user_theburleybar/theburleybar/Cache/Cache_Data`; 765 MB on 2026-12-11 after 5 sessions with `--disk-cache-size=268435456`); it must fall under 300 MB, else tell the user and ask before any delete; (b) the daily roll: in `/data/burnBot_runs.json` of a client, the `roll` of an account must stay the same after a restart on the same day, and the account must not start a new session after the restart; (c) the medians of Chrome start and login check of 1.226 and later stay under 2 s and about 16 s.

## Key files

Line numbers are from the files before the changes of this plan.

- `bot-client/Dockerfile.linux` (CRLF), `bot-client/entrypoint.sh`
- `bot-client/SlowBurnBot.linux.spec`, `bot-client/SlowBurnBot.spec` (Windows, `upx=True`), `bot-client/SlowBurnBot.macos.spec`
- `.github/workflows/release-bot-client.yml` (`linux`, `linux-arm64`, `linux-manifest` jobs)
- `scripts/check_glibc.py`
- `app/services/github_actions.py:64` (the `Accept` header of `ghcr_image_has_tag`)
- `bot-client/burnBot_imports.py:26`, `:29`, `:44`; `bot-client/requirements.txt`
- `bot-client/burnBot_accountSession_setup.py:11`, `:1156` (`setup_chrome_options`), `:1893` (`time.sleep(8)`), `:1896` (the verification block), `:1938` (`time.sleep(2)`)
- `bot-client/burnBot_login.py:955` (`check_login`), `:999` (the 12 s wait), `:1019` (the username fallback), `:328` (`_extract_logged_in_username`), `:1571` (the caller), `:1672` (the guard against a different user)
- `bot-client/burnBot.py:258` (`_start_vnc_services`), `:270` (the old comment), `:273` (`clean_env`), `:549` (the call after the activation), `bot-client/burnBot_config.py:61` (`get_project_dir`)
- `tests/_stubs.py`, `tests/test_check_login.py` (new)
- `~/services/slowburn/compose.yml`, `~/services/slowburn/update-client.sh`
