"""Session trouble catch (bot-client/burnBot_sessionGuard.py): the page classifier and the
strike logic of check().

Run from the repo root:  .venv/bin/python -m unittest discover -s tests -v
"""
import sys
import unittest
from unittest import mock

from tests import _stubs  # noqa: F401  (stubs selenium and psutil, sets sys.path)

import burnBot_sessionGuard as sg


class FakeDriver:
    """get() sets the page; execute_script() answers the four probe scripts."""

    def __init__(self, url="https://www.instagram.com/", text="", posts=False, password=False):
        self.current_url, self.text, self.posts, self.password = url, text, posts, password
        self.visited = []

    def get(self, url):
        self.visited.append(url)

    def execute_script(self, js):
        if "readyState" in js:
            return "complete"
        if "innerText" in js:
            return self.text
        if "article" in js:
            return self.posts
        if "password" in js:
            return self.password
        return None


class ClassifyPage(unittest.TestCase):
    def test_challenge_url(self):
        self.assertEqual(sg.classify_page("https://www.instagram.com/challenge/abc/", "", True, False), "challenge")

    def test_login_url_is_logged_out(self):
        self.assertEqual(sg.classify_page("https://www.instagram.com/accounts/login/?next=/", "", False, False), "logged_out")

    def test_suspended_url_is_disabled(self):
        self.assertEqual(sg.classify_page("https://www.instagram.com/accounts/suspended/", "", False, False), "disabled")

    def test_lock_text_without_posts(self):
        self.assertEqual(sg.classify_page("https://www.instagram.com/", "We've detected unusual activity on your account", False, False), "locked")

    def test_caption_text_with_posts_is_ok(self):
        self.assertEqual(sg.classify_page("https://www.instagram.com/", "my account has been locked lol", True, False), "ok")

    def test_password_field_is_logged_out(self):
        self.assertEqual(sg.classify_page("https://www.instagram.com/", "Log in", False, True), "logged_out")

    def test_checkpoint_and_two_factor_urls(self):
        self.assertEqual(sg.classify_page("https://www.instagram.com/checkpoint/x", "", True, False), "challenge")
        self.assertEqual(sg.classify_page("https://www.instagram.com/accounts/login/two_factor", "", False, False), "challenge")

    def test_normal_feed_is_ok(self):
        self.assertEqual(sg.classify_page("https://www.instagram.com/", "Home", True, False), "ok")

    def test_empty_page_is_ok(self):
        self.assertEqual(sg.classify_page("https://www.instagram.com/", "", False, False), "ok")


class _GuardCase(unittest.TestCase):
    """Shared setup: a session, no sleeps, and mocks for the uploads and the alert."""

    def setUp(self):
        self.notif = mock.MagicMock()
        patches = [
            mock.patch.dict(sys.modules, {"burnBot_notifications": self.notif}),
            mock.patch.object(sg.time, "sleep", lambda s: None),
            mock.patch.object(sg, "report_failure"),
            mock.patch.object(sg, "capture_failure_context", return_value="diag"),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        self.report = sg.report_failure
        self.lines = []
        sg.begin_session("acct", 7)
        self.addCleanup(sg.end_session)

    def check(self, driver, slot=1, api=None):
        return sg.check(driver, "acct", 7, api, slot, _print=self.lines.append)


class CheckStrikes(_GuardCase):

    def test_no_trouble_does_not_probe(self):
        d = FakeDriver()
        self.assertEqual(self.check(d), (False, ""))
        self.assertEqual(d.visited, [])

    def test_report_outside_session_is_noop(self):
        sg.end_session()
        sg.report_trouble("x")  # must not raise
        self.assertEqual(self.check(FakeDriver()), (False, ""))

    def test_lock_page_stops_at_first_trouble(self):
        d = FakeDriver(text="Your account has been locked", posts=False)
        sg.report_trouble("3 targets in a row failed to open")
        stop, msg = self.check(d)
        self.assertTrue(stop)
        self.assertIn("lock page", msg)
        self.assertEqual(d.visited, [sg.HOME_URL])
        self.assertEqual(self.report.call_args[0][1], "session-trouble/locked")
        self.notif.send_session_trouble_alert.assert_called_once()
        self.assertNotIn("logged_out", msg)  # customer text uses words, not the key

    def test_normal_page_first_strike_continues_second_stops(self):
        d = FakeDriver()
        sg.report_trouble("a")
        self.assertEqual(self.check(d, 1), (False, ""))
        self.assertEqual(self.report.call_args[0][1], "session-trouble/strike")  # tuning record
        self.notif.send_session_trouble_alert.assert_not_called()
        sg.report_trouble("b")
        stop, msg = self.check(d, 2)
        self.assertTrue(stop)
        self.assertIn("2 action slots", msg)
        self.assertEqual(self.report.call_args[0][1], "session-trouble/repeated")
        self.notif.send_session_trouble_alert.assert_called_once()

    def test_stop_keeps_the_reasons_of_every_slot(self):
        d = FakeDriver()
        sg.report_trouble("first problem")
        self.check(d, 1)
        sg.report_trouble("second problem")
        stop, msg = self.check(d, 2)
        self.assertTrue(stop)
        self.assertIn("first problem", msg)
        self.assertIn("second problem", msg)
        self.assertEqual(self.report.call_args[0][3]["reasons"], ["first problem", "second problem"])

    def test_two_reports_in_one_slot_are_one_strike(self):
        d = FakeDriver()
        sg.report_trouble("a")
        sg.report_trouble("b")
        self.assertEqual(self.check(d, 1), (False, ""))
        self.assertEqual(len(d.visited), 1)

    def test_lock_text_that_shows_late_is_found_by_polling(self):
        d = FakeDriver(text="", posts=False)
        reads = {"n": 0}
        real = d.execute_script

        def late(js):
            if "innerText" in js:
                reads["n"] += 1
                return "Your account has been locked" if reads["n"] >= 4 else ""
            return real(js)

        d.execute_script = late
        sg.report_trouble("x")
        stop, msg = self.check(d)
        self.assertTrue(stop)
        self.assertIn("lock", msg)

    def test_healthy_feed_is_no_strike_and_never_stops(self):
        d = FakeDriver(posts=True)
        for slot in (1, 2, 3):
            sg.report_trouble("benign state")
            self.assertEqual(self.check(d, slot), (False, ""))
        self.assertEqual(self.report.call_args[0][1], "session-trouble/benign")
        self.notif.send_session_trouble_alert.assert_not_called()

    def test_healthy_feed_between_strikes_does_not_reset_them(self):
        sg.report_trouble("a")
        self.check(FakeDriver(), 1)                     # empty feed: strike 1
        sg.report_trouble("b")
        self.check(FakeDriver(posts=True), 2)           # healthy feed: no strike
        sg.report_trouble("c")
        self.assertTrue(self.check(FakeDriver(), 3)[0])  # empty feed: strike 2 stops

    def test_lock_page_still_stops_on_a_page_with_a_lock_url(self):
        d = FakeDriver(url="https://www.instagram.com/challenge/x/", posts=True)
        sg.report_trouble("x")
        self.assertTrue(self.check(d)[0])

    def test_trouble_flag_is_cleared_after_check(self):
        d = FakeDriver(posts=True)
        sg.report_trouble("a")
        self.check(d, 1)
        visited = len(d.visited)
        self.assertEqual(self.check(d, 2), (False, ""))
        self.assertEqual(len(d.visited), visited)

    def test_probe_failure_counts_as_strike_not_stop(self):
        d = FakeDriver()
        d.get = mock.Mock(side_effect=RuntimeError("dead window"))
        sg.report_trouble("a")
        self.assertEqual(self.check(d, 1), (False, ""))
        self.assertTrue(any("could not be read" in line for line in self.lines))
        sg.report_trouble("b")
        self.assertTrue(self.check(d, 2)[0])
        self.assertEqual(self.report.call_args[0][1], "session-trouble/unknown")

    def test_begin_session_clears_strikes_of_the_last_session(self):
        d = FakeDriver()
        sg.report_trouble("a")
        self.check(d, 1)
        sg.begin_session("acct", 7)
        sg.report_trouble("b")
        self.assertEqual(self.check(d, 1), (False, ""))  # strike 1 again, not 2


class AutoDisable(_GuardCase):
    """A lock-type stop disables the account on the server (item #139)."""

    def test_lock_stop_disables_the_account(self):
        api = mock.MagicMock()
        api.disable_account.return_value = True
        sg.report_trouble("3 targets in a row failed to open")
        stop, msg = self.check(FakeDriver(text="Your account has been locked"), api=api)
        self.assertTrue(stop)
        api.disable_account.assert_called_once()
        self.assertEqual(api.disable_account.call_args[0][:2], (7, "locked"))
        self.assertIn("account disabled", msg)
        self.assertTrue(self.notif.send_session_trouble_alert.call_args.kwargs["auto_disabled"])
        self.assertTrue(self.report.call_args[0][3]["auto_disabled"])

    def test_each_lock_kind_disables(self):
        pages = {
            "challenge": FakeDriver(url="https://www.instagram.com/challenge/x/"),
            "disabled": FakeDriver(url="https://www.instagram.com/accounts/suspended/"),
            "logged_out": FakeDriver(password=True),
        }
        for kind, d in pages.items():
            with self.subTest(kind=kind):
                sg.begin_session("acct", 7)
                api = mock.MagicMock()
                api.disable_account.return_value = True
                sg.report_trouble("x")
                self.assertTrue(self.check(d, api=api)[0])
                self.assertEqual(api.disable_account.call_args[0][1], kind)

    def test_repeated_page_trouble_does_not_disable(self):
        api = mock.MagicMock()
        sg.report_trouble("a")
        self.check(FakeDriver(), 1, api=api)
        sg.report_trouble("b")
        stop, msg = self.check(FakeDriver(), 2, api=api)
        self.assertTrue(stop)
        api.disable_account.assert_not_called()
        self.assertNotIn("account disabled", msg)
        self.assertFalse(self.notif.send_session_trouble_alert.call_args.kwargs["auto_disabled"])

    def test_failed_disable_still_stops_after_1_retry(self):
        for result in (False, RuntimeError("api down")):
            with self.subTest(result=result):
                sg.begin_session("acct", 7)
                self.lines = []
                api = mock.MagicMock()
                if isinstance(result, Exception):
                    api.disable_account.side_effect = result
                else:
                    api.disable_account.return_value = result
                sg.report_trouble("x")
                stop, msg = self.check(FakeDriver(text="Your account has been locked"), api=api)
                self.assertTrue(stop)
                self.assertEqual(api.disable_account.call_count, sg.DISABLE_ATTEMPTS)
                self.assertIn("could not disable the account", msg)
                self.assertTrue(any("could not disable" in line for line in self.lines))
                self.assertIs(self.notif.send_session_trouble_alert.call_args.kwargs["auto_disabled"], False)

    def test_retry_succeeds(self):
        api = mock.MagicMock()
        api.disable_account.side_effect = [False, True]
        sg.report_trouble("x")
        stop, msg = self.check(FakeDriver(text="Your account has been locked"), api=api)
        self.assertTrue(stop)
        self.assertEqual(api.disable_account.call_count, 2)
        self.assertIn("account disabled", msg)


class AlertText(unittest.TestCase):
    """The customer text of send_session_trouble_alert."""

    def setUp(self):
        import burnBot_notifications as bn
        self.bn = bn
        self.api = mock.MagicMock()
        self.api.get_user_config.return_value = {"notices_login": True, "login_notices_type": "email",
                                                 "login_notify_email": "x@example.com"}
        p = mock.patch.object(bn, "_dispatch")
        self.dispatch = p.start()
        self.addCleanup(p.stop)

    def body(self, **kw):
        self.bn.send_session_trouble_alert("acct", "locked", "Instagram shows an account lock page", "r",
                                           apiClient=self.api, account_id=7, _print=lambda *a: None, **kw)
        return self.dispatch.call_args[0][5], self.dispatch.call_args[0][6]

    def test_disabled_text(self):
        body, sms = self.body(auto_disabled=True)
        self.assertIn("The bot disabled this account", body)
        self.assertIn("Account disabled", sms)
        self.assertNotIn("restricted", body.lower())

    def test_not_disabled_text_asks_the_owner_to_disable(self):
        body, sms = self.body(auto_disabled=False)
        self.assertIn("could not disable", body)
        self.assertIn("Disable the account on the dashboard", body)
        self.assertNotIn("Account disabled", sms)

    def test_failed_disable_sms_tells_the_owner(self):
        _body, sms = self.body(auto_disabled=False)
        self.assertIn("Disable it on the dashboard", sms)

    def test_repeated_and_unknown_texts(self):
        for kind in ("repeated", "unknown"):
            with self.subTest(kind=kind):
                self.bn.send_session_trouble_alert("acct", kind, "Page problems in 2 action slots", "r",
                                                   auto_disabled=False, apiClient=self.api, account_id=7,
                                                   _print=lambda *a: None)
                body, sms = self.dispatch.call_args[0][5], self.dispatch.call_args[0][6]
                self.assertIn("Look at the run log", body)
                self.assertNotIn("disable", body.lower())
                self.assertNotIn("dashboard", sms)

    def test_notices_off_sends_nothing(self):
        self.api.get_user_config.return_value = {"notices_login": False}
        self.bn.send_session_trouble_alert("acct", "locked", "w", "r", auto_disabled=True,
                                           apiClient=self.api, account_id=7, _print=lambda *a: None)
        self.dispatch.assert_not_called()


class ApiClientDisable(unittest.TestCase):
    """ApiClient.disable_account: the payload, the trim, and False on any error."""

    def setUp(self):
        sys.modules.setdefault("keyring", mock.MagicMock())  # not in the test venv
        import burnBot_apiClient as ac
        self.client = object.__new__(ac.ApiClient)
        self.client._request = mock.MagicMock()

    def test_payload_and_trim(self):
        self.assertTrue(self.client.disable_account(7, "locked", "x" * 900))
        method, path = self.client._request.call_args[0]
        payload = self.client._request.call_args.kwargs["json"]
        self.assertEqual((method, path), ("POST", "/bot/account-disable"))
        self.assertEqual(payload["account_id"], "7")
        self.assertEqual(payload["kind"], "locked")
        self.assertEqual(len(payload["reason"]), 500)

    def test_error_status_gives_false(self):
        self.client._request.side_effect = RuntimeError("404 Not Found")
        self.assertFalse(self.client.disable_account(7, "locked", "r"))


class FollowEngagersHook(unittest.TestCase):
    """2026-12-09 review, finding 3: a trip on the last seed must flag trouble."""

    @classmethod
    def setUpClass(cls):
        import burnBot_login  # noqa: F401  (import order: breaks a burnBot_utils cycle)
        import burnBot_followEngagers as fe
        cls.fe = fe

    def run_with(self, n_seeds):
        fe = self.fe
        seeds = [{"handle": f"s{i}", "id": None} for i in range(n_seeds)]
        lim = mock.MagicMock()
        lim.is_action_blocked.return_value = (False, "")
        patches = [
            mock.patch.object(fe, "limit", lim),
            mock.patch.object(fe, "load_known_handles", return_value=set()),
            mock.patch.object(fe, "load_seed_pool", return_value=(seeds, 0.0, seeds, [])),
            mock.patch.object(fe, "order_seeds", side_effect=lambda pool: list(pool)),
            mock.patch.object(fe, "_wait_ready", lambda d: None),
            mock.patch.object(fe, "hsleep", lambda *a: None),
            mock.patch.object(fe, "_collect_post_links", return_value=[]),
            mock.patch.object(fe, "WebDriverWait", side_effect=RuntimeError("no grid")),
            mock.patch.object(fe.status_store, "is_bot_paused", return_value=False),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        driver = mock.MagicMock()
        driver.find_elements.return_value = []
        sg.begin_session("acct", 7)
        self.addCleanup(sg.end_session)
        fe.do_follow_engagers(driver, "acct", 5, mock.MagicMock(), 7, "accounts", "s0,s1,s2,s3",
                              group_mode="manual", _print=lambda *a: None)
        return list(sg._state.session["pending"])

    def test_three_dead_seeds_flag_trouble(self):
        self.assertEqual(len(self.run_with(3)), 1)

    def test_four_dead_seeds_flag_trouble_once(self):
        self.assertEqual(len(self.run_with(4)), 1)

    def test_two_dead_seeds_do_not_flag(self):
        self.assertEqual(self.run_with(2), [])


if __name__ == "__main__":
    unittest.main()
