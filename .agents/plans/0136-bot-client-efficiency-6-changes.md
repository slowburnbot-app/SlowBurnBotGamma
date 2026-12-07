---
id: 136
title: Bot client efficiency: 6 changes
task: 0136-bot-client-efficiency-6-changes
repo: ~/projects/SlowBurnBot
branch: main
status: open
created: 2026-12-07
updated: 2026-12-07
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

- No code is changed yet. The plan has the results of the review of 2026-12-07. The user
  answered all open decisions on 2026-12-07 (see Decisions). The next step is step 2. The user
  did not start the implementation yet.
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

## Dead ends

- Xvfb without GLX: WebGL still works, but the memory of Xvfb did not change (29 MB to 34 MB in both).
- Lean Chrome flags (for example `--disable-component-update`): 380 MB against 379 MB PSS. No gain.
- `shm_size` in `compose.yml`: Chrome runs with `--disable-dev-shm-usage`, so the setting has no effect.

## Plan

1. [x] Get the answers of the user to D1, D2, and D3, then ask about the items A, B, and C, 1 at a time.
2. [ ] Change 2: remove the `pandas`, `safe_sort`, and `ChromeDriverManager` imports in `bot-client/burnBot_imports.py` (lines 26, 29, 44) and at `bot-client/burnBot_accountSession_setup.py:11`; remove `pandas` and `webdriver-manager` from `bot-client/requirements.txt`.
3. [ ] Change 3a: at `bot-client/burnBot_accountSession_setup.py:1893`, replace `time.sleep(8)` with a poll every 0.25 s until `driver.window_handles` has a window and `document.readyState` is `complete`, limit 8 s, and a debug line with the time of the wait; the poll catches each exception and never raises; keep the verification block at line 1896 (it owns the retry) and the `time.sleep(2)` at line 1938.
4. [ ] Change 3b: in `bot-client/burnBot_login.py`, add the helper `_wait_login_form_or_viewer(driver, timeout=12.0, poll=0.5)` that uses only `driver.execute_script` and `time`; the script is `return document.getElementsByName('username').length ? 'form' : (document.documentElement.outerHTML.indexOf(arguments[0]) !== -1 ? 'viewer' : null);` with the marker `"xdt_viewer":{"user":{"username":"` as the argument; it returns `"form"`, `"viewer"`, or `None` at the limit; a poll that raises counts as no sign, and if every poll raised, the helper raises the last exception; at line 999 `check_login` calls the helper in place of the `WebDriverWait`, and the code after the wait stays the same.
5. [ ] Item B: in `bot-client/burnBot_login.py`, move the username fallback of `check_login` (lines 1019 to 1026) into the helper `_fallback_logged_in_username(page_source, account)`; if `account` is given and a match is equal to it (case ignored), the helper returns `account`; if not, it returns the first match that passes the filter of today (more than 3 characters, not `sign up`, not `log in`), or `None`; `check_login` returns `True` with this name as today, so the guard at line 1672 stays in effect; do not change `_extract_logged_in_username`.
6. [ ] Change 6: in `setup_chrome_options` (`bot-client/burnBot_accountSession_setup.py`), add `--disk-cache-size=268435456` on all platforms, unless the INI `add_argument` already sets `--disk-cache-size`.
7. [ ] Release gate: at `app/services/github_actions.py:64`, add `application/vnd.oci.image.manifest.v1+json` to the `Accept` header of `ghcr_image_has_tag` (check the line endings first with `grep -c $'\r'`).
8. [ ] Tests: add stubs for `psutil`, `selenium.webdriver.chrome`, `selenium.webdriver.chrome.options`, `selenium.webdriver.chrome.service`, and `selenium.webdriver.support.wait` to `tests/_stubs.py`; add `tests/test_check_login.py` for `_wait_login_form_or_viewer` (fake driver and a patched `time`: the marker gives `"viewer"` with no wait; the form gives `"form"`; no sign gives `None` at the limit; 1 poll that raises does not stop the wait; if every poll raises, the helper raises), for `_fallback_logged_in_username` (the account name wins when it is not the first match, case ignored; with no account name in the page the result is the first valid name; no `"username":"` text gives `None`), and for `_extract_logged_in_username`; run `.venv/bin/python -m unittest discover -s tests -t .`.
9. [ ] Local check: build the Linux binary in a new venv from the new requirements; expect about 56 MB, no pandas or numpy in the archive, idle memory about 73 MB in a throwaway container from the current image.
10. [ ] Set `BOT_VERSION` to 1.226 in `bot-client/burnBot_version.py`, commit, and release A only when the user says "deploy".
11. [ ] After the user updates the clients: after 3 days, read the run logs (`docs/run-log-review.md`); expect a Chrome start median under 2 s and a login check median about 16 s; compare the counts of `connection verification failed`, `chrome driver connected on 2nd attempt`, `check: login form detected`, and `refusing to switch accounts` for the 3 days before and the 3 days after, and tell the user if a count is clearly higher; check that the HTTP cache of 1 profile is under 300 MB (ask before any delete).
12. [ ] Change 1 in `bot-client/Dockerfile.linux` (CRLF): Chrome `.deb` with `--no-install-recommends`; no `gnupg`, `novnc`, or `websockify` from apt; noVNC v1.6.0 upstream tarball with a sha256 check into `/usr/share/novnc`; `pip install --no-cache-dir --no-deps websockify==<pinned>`; delete the Chrome locales except `en-US.pak` (amd64 and arm64); purge `unzip`.
13. [ ] websockify warning: in `_start_vnc_services` (`bot-client/burnBot.py:273`), set `clean_env['PYTHONWARNINGS'] = 'ignore'` after the 2 variables are removed.
14. [ ] Item C: change "Nuitka" to "PyInstaller" in the comment at `bot-client/burnBot.py:270` and in the comment of `SLOWBURN_FROZEN` in `bot-client/Dockerfile.linux`; change no code.
15. [ ] Change 5: onedir build in `bot-client/SlowBurnBot.linux.spec` (`exclude_binaries=True` and `COLLECT`); copy the folder to `/app/slowburnbot/` in `bot-client/Dockerfile.linux`; start `/app/slowburnbot/slowburnbot` in `bot-client/entrypoint.sh`; add a folder mode to `scripts/check_glibc.py`; copy the folder (`cp -r`) and check it in `.github/workflows/release-bot-client.yml`.
16. [ ] Item A: in `bot-client/SlowBurnBot.linux.spec`, remove the entries under `selenium/webdriver/common/windows/` and `selenium/webdriver/common/macos/` from `a.datas` and `a.binaries` (confirm these paths in the build output first); do not change `bot-client/SlowBurnBot.spec` and `bot-client/SlowBurnBot.macos.spec`.
17. [ ] Change 4 in `.github/workflows/release-bot-client.yml` and `bot-client/Dockerfile.linux`: `ARG CHROME_REFRESH` used in the apt step, set to the month (`YYYY-MM`) by the workflow; `docker/setup-buildx-action`, then `docker/build-push-action` with the registry cache tags `:buildcache-amd64` and `:buildcache-arm64` and `provenance: false`, in the `linux` and `linux-arm64` jobs; the prune step ignores `^(latest|buildcache-.*)$` and has `min-versions-to-keep: 25`.
18. [ ] Local check of the new image against the current image: the same `fc-list` font list (stop and add the missing font package if not), the same WebGL vendor and renderer, Chrome, chromedriver, Xvfb, and websockify work, a noVNC connection shows the screen of Xvfb (not only HTTP 200 for `vnc.html`), the bot stops at the activation prompt, no `/tmp/_MEI*`, the folder has the Selenium Manager program for Linux only, `check_glibc.py` on the folder gives exit 0 with `--max 2.41` and exit 1 with `--max 2.30`, image about 1.58 GB.
19. [ ] Test before release B: give the image of step 18 a local tag; agree with the user on the commands that start `slowburn-client02` from a local tag (`update-client.sh` pulls from GHCR); the user runs 1 session and watches it in noVNC (the login check and 1 action work, the TUI log shows `services ready` and no websockify warning); stop if the session fails.
20. [ ] Update `docs/release-and-deploy.md` (onedir, the glibc check of a folder, the build cache, the Chrome refresh each month and the base image, the prune rule, the `Accept` header of the gate).
21. [ ] Set `BOT_VERSION` to 1.227, commit, and release B only when the user says "deploy".
22. [ ] After release B: check that the release script shows `image=True` and `arm64=True`, and that `docker buildx imagetools inspect` of `:latest` shows amd64 and arm64.
23. [ ] The user updates `slowburn-client02` first and watches 1 session in noVNC, then updates clients 01, 03, and 04. Rollback if client02 fails: ask the user, then set the `image:` of client02 in `~/services/slowburn/compose.yml` to `:1.226` and run `update-client.sh` again.
24. [ ] At the next release after B in the same month and with the same digest of `python:3.12-slim`: check that the build log shows `CACHED` for the apt step and that the apt layer has the same digest in both versions. A new month or a new base digest explains a build with no `CACHED`.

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
