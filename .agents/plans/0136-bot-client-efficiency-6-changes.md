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

1. Smaller Linux image (2.08 GB to 1.48 GB, measured).
2. Remove the unused pandas and webdriver_manager (binary 18.5 MB smaller, 45 MB less memory in
   each client process).
3. Remove the 2 fixed waits in each session (about 15 to 20 s less in each session).
4. Keep the Chrome layer of the image between releases (a release with only a bot change
   downloads about 75 MB).
5. A folder (onedir) build for Docker (no 153 MB unpack into `/tmp` at each start).
6. Limit the Chrome disk cache to 256 MB (about 8 GB less disk for the 9 profiles in use).

## Context

- No code is changed yet. The plan is written; the user has not approved it yet.
- Measurements of the review (2026-12-06, on FinchServ, in throwaway containers and from 57
  sessions in the run logs):
  - Image 2.08 GB; the apt layer is 1.18 GB. The Chrome `.deb` installs without
    `--no-install-recommends`. It pulls cpp, perl, and more. The Debian `novnc` package pulls
    Node.js. The Debian `websockify` package pulls Debian Python 3.13 and numpy. `gnupg` is not used.
  - A test image with the changes of step 9 was 1.48 GB. In it, Chrome 158 and chromedriver
    started, WebGL rendered with SwiftShader, and `vnc.html` answered HTTP 200. The bot itself
    did not run in that image. The test image is deleted.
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
  - The only uses of pandas and webdriver_manager are the import lines (a search found no other use).
  - Docker starts the bot with `/data/burnBot_config.ini`, and `get_project_dir()` takes the
    folder of the INI. A onedir build does not change the data paths.
  - The noVNC URL is `http://localhost:6080/vnc.html`. The upstream noVNC tarball has `vnc.html`.
  - `_start_vnc_services` in `bot-client/burnBot.py` starts `websockify` from `PATH` and removes
    `LD_LIBRARY_PATH` first.
  - `scripts/check_glibc.py` reads only a onefile archive (`CArchiveReader`).
  - The workflow uses a plain `docker build` with no cache. The prune step keeps 15 versions and
    ignores `^latest$`.
  - The clients get a new image only when the user runs `~/services/slowburn/update-client.sh`.
- Open decisions (recommended answer first). Get the answers before step 1:
  - D1, change 4 method: a registry build cache (one Dockerfile; the glibc check does not
    change), or a separate base image with Chrome built by its own workflow.
  - D2, how often the image gets a new Chrome: once a week, or once a month. Now each release
    gets the newest Chrome.
  - D3, releases: 2 releases (A = code for both platforms, B = Docker image only).
- Beyond the ask (each needs its own yes from the user; not in the plan steps):
  - A. Remove the Selenium Manager programs for the other platforms from each build (11 MB
    compressed on Linux).
  - B. Correct the username fallback in `check_login`: it takes any `"username":"` text in the
    page as the logged-in account.
- Not in this item (the decision of the user): the old profiles on client01 (`user_marketalleygin`,
  `user_timeforashifty`, `user_triagespirits`, about 3.9 GB) and
  `user_timeforashifty.bak-20261110` on client03 (287 MB). Windows `upx=True`.

## Decisions

None.

## Dead ends

- Xvfb without GLX: WebGL still works, but the memory of Xvfb did not change (29 MB to 34 MB in both).
- Lean Chrome flags (for example `--disable-component-update`): 380 MB against 379 MB PSS. No gain.
- `shm_size` in `compose.yml`: Chrome runs with `--disable-dev-shm-usage`, so the setting has no effect.

## Plan

1. [ ] Get the answers of the user to D1, D2, and D3, then ask about the items A and B, 1 at a time.
2. [ ] Change 2: remove the `pandas`, `safe_sort`, and `ChromeDriverManager` imports in `bot-client/burnBot_imports.py` (lines 26, 29, 44) and at `bot-client/burnBot_accountSession_setup.py:11`; remove `pandas` and `webdriver-manager` from `bot-client/requirements.txt`.
3. [ ] Change 3a: at `bot-client/burnBot_accountSession_setup.py:1893`, replace `time.sleep(8)` with a check every 0.25 s for the window and `document.readyState == "complete"`, limit 8 s, and a debug line with the time of the wait.
4. [ ] Change 3b: at `bot-client/burnBot_login.py:999` (`check_login`), replace the 12 s wait for the `username` field with 1 wait (`execute_script`, limit 12 s) for the `username` field or the marker `"xdt_viewer":{"user":{"username":"`; keep the code after the wait the same.
5. [ ] Change 6: in `setup_chrome_options` (`bot-client/burnBot_accountSession_setup.py`), add `--disk-cache-size=268435456` on all platforms, unless the INI `add_argument` already sets `--disk-cache-size`.
6. [ ] Add `tests/test_check_login.py` (fake driver: marker returns `True` and the name with no 12 s wait; login form returns `False`; no sign goes to the old fallbacks) and run `.venv/bin/python -m unittest discover -s tests -t .`.
7. [ ] Local check: build the Linux binary in a new venv from the new requirements; expect about 56 MB, no pandas or numpy in the archive, idle memory about 73 MB in a throwaway container from the current image.
8. [ ] Set `BOT_VERSION` to 1.226 in `bot-client/burnBot_version.py`, commit, and release A only when the user says "deploy".
9. [ ] After the user updates the clients: after 3 days, read the run logs (`docs/run-log-review.md`); expect a Chrome start median under 2 s and a login check median about 16 s; check that the HTTP cache of 1 profile is under 300 MB (ask before any delete).
10. [ ] Change 1 in `bot-client/Dockerfile.linux` (CRLF): Chrome `.deb` with `--no-install-recommends`; no `gnupg`, `novnc`, or `websockify` from apt; noVNC v1.6.0 upstream tarball with a sha256 check into `/usr/share/novnc`; `pip install --no-cache-dir --no-deps websockify==<pinned>`; delete the Chrome locales except `en-US.pak` (amd64 and arm64); purge `unzip`.
11. [ ] Change 5: onedir build in `bot-client/SlowBurnBot.linux.spec` (`exclude_binaries=True` and `COLLECT`); copy the folder to `/app/slowburnbot/` in `bot-client/Dockerfile.linux`; start `/app/slowburnbot/slowburnbot` in `bot-client/entrypoint.sh`; add a folder mode to `scripts/check_glibc.py`; copy the folder and check it in `.github/workflows/release-bot-client.yml`.
12. [ ] Change 4 (if D1 = registry cache): `ARG CHROME_REFRESH` used in the apt step of `bot-client/Dockerfile.linux`, set to the week (or month, per D2) by the workflow; `docker/build-push-action` with the registry cache tags `:buildcache-amd64` and `:buildcache-arm64` and `provenance: false` in the `linux` and `linux-arm64` jobs; prune step ignores `^(latest|buildcache-.*)$`.
13. [ ] Local check of the new image against the current image: the same `fc-list` font list (stop and add the missing font package if not), the same WebGL vendor and renderer, Chrome, chromedriver, Xvfb, websockify, and `vnc.html` work, the bot stops at the activation prompt, no `/tmp/_MEI*`, `check_glibc.py` on the folder gives exit 0 with `--max 2.41` and exit 1 with `--max 2.30`, image about 1.58 GB.
14. [ ] Update `docs/release-and-deploy.md` (onedir, the glibc check of a folder, the build cache, the Chrome refresh, the prune rule).
15. [ ] Set `BOT_VERSION` to 1.227, commit, and release B only when the user says "deploy".
16. [ ] The user updates `slowburn-client02` first and watches 1 session in noVNC, then updates clients 01, 03, and 04.
17. [ ] At the next release after B: check that the build log shows `CACHED` for the apt step and that the apt layer has the same digest in both versions.

## Key files

- `bot-client/Dockerfile.linux` (CRLF), `bot-client/entrypoint.sh`
- `bot-client/SlowBurnBot.linux.spec`, `bot-client/SlowBurnBot.spec` (Windows, `upx=True`)
- `.github/workflows/release-bot-client.yml` (`linux`, `linux-arm64`, `linux-manifest` jobs)
- `scripts/check_glibc.py`
- `bot-client/burnBot_imports.py:26`, `:29`, `:44`; `bot-client/requirements.txt`
- `bot-client/burnBot_accountSession_setup.py:11`, `:1156` (`setup_chrome_options`), `:1893` (`time.sleep(8)`)
- `bot-client/burnBot_login.py:955` (`check_login`), `:999` (the 12 s wait), `:328` (`_extract_logged_in_username`)
- `bot-client/burnBot.py` (`_start_vnc_services`), `bot-client/burnBot_config.py:61` (`get_project_dir`)
- `~/services/slowburn/compose.yml`, `~/services/slowburn/update-client.sh`
