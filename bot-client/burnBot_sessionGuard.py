# burnBot_sessionGuard.py
"""Session trouble catch: stop a session that runs against a broken Instagram page.

2026-12-09 (theburleybar): Instagram locked the account at the start of a session,
the same second the login check passed. The bot did not notice. It ran four more
action slots (follow, unfollow, follow, like) on pages that showed nothing, for
3.5 minutes, and the account status read "clean".

How it works:
  - An action module calls report_trouble(reason) when a page did not load the way
    the module needs (a run of seeds that cannot open, a following dialog that will
    not open, a home feed with no posts). The call only sets a flag.
  - The session loop calls check() after each action slot. If a flag is set, check()
    opens the Instagram home page and classifies it (probe_page / classify_page).
      * A lock, challenge, disabled or logged-out page: stop the session at once.
      * A home feed that shows posts: the flag was a benign page state. No strike.
      * Any other page that looks normal (an empty feed, a page that cannot be read):
        count one strike. The second strike stops the session (two different slots
        hit trouble).
  - A stop uploads a `failure` record `session-trouble/<kind>` with the page
    diagnostics, and sends an alert on the Login/Error channel. A lock, challenge,
    disabled or logged-out stop also disables the account on the server
    (POST /bot/account-disable), so no later session runs on it. A strike that does
    not stop uploads `session-trouble/strike`, and a flag on a healthy feed uploads
    `session-trouble/benign`, so the markers and the rate of benign flags can be tuned.

The text markers are guesses from the wording of Instagram's lock email and of its
challenge pages. The failure record carries the page text so they can be tuned.
A page that shows posts (an <article>) is never classified by its text: a caption
can contain any phrase.

State is thread-local (sessions are threads), in the same style as burnBot_actionLimit.
Nothing here may raise into the session loop.
"""
import threading
import time

from burnBot_client_log import client_log_line
from burnBot_run_log import capture_failure_context, debug_line, report_failure

HOME_URL = "https://www.instagram.com/"

# Two slots with trouble on a page that looks normal stop the session.
STRIKES_TO_STOP = 2

# POST /bot/account-disable: 1 retry after 5 s (a network error or a backend
# restart during a deploy). The endpoint is idempotent.
DISABLE_ATTEMPTS = 2
DISABLE_RETRY_S = 5

_TEXT_CAP = 3000

# The home page is a script shell. Read it up to this many times, 1 s apart, and
# stop early when a lock marker, a feed, or a password field shows.
_PROBE_READS = 10

# (url fragment, kind). Checked first: a redirect is the strongest signal.
# The checkpoint, two_factor, confirm and auth_platform parts are the ones
# burnBot_login already treats as a verification step.
_URL_MARKERS = (
    ("/challenge", "challenge"),
    ("/checkpoint", "challenge"),
    ("two_factor", "challenge"),
    ("/accounts/confirm", "challenge"),
    ("/auth_platform", "challenge"),
    ("/accounts/suspended", "disabled"),
    ("/accounts/disabled", "disabled"),
    ("/accounts/login", "logged_out"),
    ("/accounts/emailsignup", "logged_out"),
)

# (lowercase phrase, kind). Matched only when the page shows no posts.
_TEXT_MARKERS = (
    ("account has been locked", "locked"),
    ("account is locked", "locked"),
    ("temporarily locked", "locked"),
    ("we locked your account", "locked"),
    ("unusual activity", "locked"),
    ("suspicious activity", "locked"),
    ("confirm it's you", "challenge"),
    ("confirm it’s you", "challenge"),
    ("help us confirm", "challenge"),
    ("we suspect automated behavior", "challenge"),
    ("verify your identity", "challenge"),
    ("account has been disabled", "disabled"),
    ("we suspended your account", "disabled"),
    ("your account has been suspended", "disabled"),
)

# Words for the log and the alert (the alert goes to the customer).
_KIND_WORDS = {
    "locked": "Instagram shows an account lock page",
    "challenge": "Instagram asks to confirm the login",
    "disabled": "Instagram shows a disabled-account page",
    "logged_out": "Instagram logged the account out",
}

_state = threading.local()


def classify_page(url, text, has_posts, has_password_field):
    """Return "ok", "locked", "challenge", "disabled" or "logged_out" for a page.

    Pure function. `has_posts` is True when the page shows an <article>. A page
    with posts is "ok" unless the URL says otherwise."""
    path = (url or "").lower().split("?", 1)[0]
    for fragment, kind in _URL_MARKERS:
        if fragment in path:
            return kind
    if has_posts:
        return "ok"
    low = (text or "").lower()
    for phrase, kind in _TEXT_MARKERS:
        if phrase in low:
            return kind
    if has_password_field:
        return "logged_out"
    return "ok"


def _read_page(driver):
    """(url, text, has_posts, has_password_field) of the current page."""
    url = driver.current_url or ""
    text = driver.execute_script(
        "return (document.body && document.body.innerText || '').slice(0, %d)" % _TEXT_CAP
    ) or ""
    has_posts = bool(driver.execute_script("return document.querySelector('article') !== null"))
    has_password = bool(driver.execute_script("return document.querySelector('input[type=password]') !== null"))
    return url, text, has_posts, has_password


def probe_page(driver):
    """Open the Instagram home page and classify it.

    Returns (kind, url, text, has_posts). kind is "unknown" when the page cannot be read."""
    try:
        driver.get(HOME_URL)
        for _ in range(8):
            try:
                if driver.execute_script("return document.readyState") == "complete":
                    break
            except Exception:
                pass
            time.sleep(1)
        kind, url, text, has_posts = "ok", "", "", False
        for _ in range(_PROBE_READS):
            time.sleep(1)  # the page is a script shell: let it render
            url, text, has_posts, has_password = _read_page(driver)
            kind = classify_page(url, text, has_posts, has_password)
            if kind != "ok" or has_posts:
                break
        return kind, url, text, has_posts
    except Exception as e:
        return "unknown", "", f"probe failed: {e}", False


def begin_session(account, account_id):
    _state.session = {"account": account, "account_id": account_id, "pending": [], "reasons": [], "strikes": 0}


def end_session():
    _state.session = None


def report_trouble(reason):
    """Called by an action module when its page did not load as needed. Safe no-op
    outside a session."""
    try:
        s = getattr(_state, "session", None)
        if s is not None:
            s["pending"].append(str(reason)[:200])
    except Exception:
        pass


def check(driver, account, account_id, apiClient, slot_num, _print=print):
    """Called by the session loop after each action slot.

    Returns (stop, error_text). `error_text` goes into the session error log."""
    try:
        s = getattr(_state, "session", None)
        if s is None or not s["pending"]:
            return False, ""
        s["reasons"].extend(s["pending"])
        first = s["pending"][0]
        s["pending"] = []
        s["strikes"] += 1
        all_reasons = list(s["reasons"])

        kind, url, text, has_posts = probe_page(driver)
        if kind == "ok" and has_posts:
            # A healthy feed: the flag was a benign page state (a seed without a panel,
            # hidden like counts, a changed selector). No strike. Keep a record so the
            # rate of benign flags can be checked.
            s["strikes"] -= 1
            _print(client_log_line(
                account, "session",
                f"page trouble after action[{slot_num}] ({first}); home feed shows posts - session continues"))
            try:
                report_failure(
                    account_id, "session-trouble/benign", "continue",
                    {"kind": kind, "slot": slot_num, "reasons": all_reasons, "url": url, "text": text[:500]},
                )
            except Exception:
                pass
            return False, ""
        if kind in _KIND_WORDS:
            why = _KIND_WORDS[kind]
        elif s["strikes"] >= STRIKES_TO_STOP:
            why = f"Page problems in {s['strikes']} action slots"
        else:
            if kind == "unknown":
                _print(client_log_line(
                    account, "session",
                    f"page trouble after action[{slot_num}] ({first}); home page could not be read ({text}) - strike {s['strikes']}/{STRIKES_TO_STOP}"))
            else:
                _print(client_log_line(
                    account, "session",
                    f"page trouble after action[{slot_num}] ({first}); home page looks normal - strike {s['strikes']}/{STRIKES_TO_STOP}"))
            try:
                report_failure(
                    account_id, "session-trouble/strike", "strike",
                    {"kind": kind, "slot": slot_num, "reasons": all_reasons, "strikes": s["strikes"],
                     "url": url, "text": text[:1500]},
                )
            except Exception:
                pass
            return False, ""

        summary = "; ".join(all_reasons)
        _print(client_log_line(account, "session", f"[error] session stopped - {why} ({summary})"))

        # A lock-type page: disable the account on the server, so no later session
        # runs on it. The owner enables it again after the security step.
        auto_disabled = False
        if kind in _KIND_WORDS:
            for attempt in range(DISABLE_ATTEMPTS):
                try:
                    auto_disabled = bool(apiClient and apiClient.disable_account(account_id, kind, f"{why} ({summary})"))
                except Exception:
                    auto_disabled = False
                if auto_disabled or apiClient is None:
                    break
                if attempt + 1 < DISABLE_ATTEMPTS:
                    time.sleep(DISABLE_RETRY_S)
            if auto_disabled:
                _print(client_log_line(account, "session", "[error] account disabled on the server - enable it on the dashboard after the security step"))
            else:
                _print(client_log_line(account, "session", "[error] could not disable the account on the server - disable it on the dashboard"))
        try:
            report_failure(
                account_id, f"session-trouble/{kind if kind in _KIND_WORDS or kind == 'unknown' else 'repeated'}", "stopped",
                {"kind": kind, "slot": slot_num, "reasons": all_reasons, "strikes": s["strikes"],
                 "auto_disabled": auto_disabled,
                 "url": url, "text": text[:1500], "diag": capture_failure_context(driver)},
            )
        except Exception:
            pass
        try:
            from burnBot_notifications import send_session_trouble_alert
            send_session_trouble_alert(account, kind, why, summary, auto_disabled=auto_disabled,
                                       apiClient=apiClient, account_id=account_id, _print=_print)
        except Exception as e:
            debug_line(client_log_line(account, "session", f"alert failed: {e}"))
        if auto_disabled:
            disabled_note = " - account disabled"
        elif kind in _KIND_WORDS:
            disabled_note = " - could not disable the account"
        else:
            disabled_note = ""
        return True, f"session: [error] stopped early - {why}{disabled_note} ({summary})\n"
    except Exception as e:
        debug_line(client_log_line(account, "session", f"session guard failed: {e}"))
        return False, ""
