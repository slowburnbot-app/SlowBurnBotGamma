"""Helpers of check_login (bot-client/burnBot_login.py): the wait for the login form or the
viewer JSON, and _extract_logged_in_username.

Run from the repo root:  .venv/bin/python -m unittest discover -s tests -v
"""
import unittest
from unittest import mock

from tests import _stubs  # noqa: F401  (stubs selenium and psutil, sets sys.path)

import burnBot_login as bl

MARKER = '"xdt_viewer":{"user":{"username":"'


class FakeClock:
    """Replaces the time module in burnBot_login: sleep() moves the clock."""

    def __init__(self):
        self.now = 0.0
        self.sleeps = []

    def monotonic(self):
        return self.now

    def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.now += seconds


class FakeDriver:
    """execute_script gives the next item of answers; an exception item is raised.
    After the last item, the last item repeats."""

    def __init__(self, answers):
        self.answers = list(answers)
        self.calls = []

    def execute_script(self, script, *args):
        self.calls.append((script, args))
        item = self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]
        if isinstance(item, Exception):
            raise item
        return item


class WaitLoginFormOrViewer(unittest.TestCase):
    def run_wait(self, answers):
        clock = FakeClock()
        driver = FakeDriver(answers)
        with mock.patch.object(bl, "time", clock):
            result = bl._wait_login_form_or_viewer(driver)
        return result, clock, driver

    def test_marker_gives_viewer_with_no_wait(self):
        result, clock, driver = self.run_wait(["viewer"])
        self.assertEqual(result, "viewer")
        self.assertEqual(clock.sleeps, [])
        self.assertEqual(len(driver.calls), 1)

    def test_script_gets_the_marker_as_argument(self):
        _, _, driver = self.run_wait(["viewer"])
        script, args = driver.calls[0]
        self.assertEqual(args, (MARKER,))
        self.assertIn("getElementsByName('username')", script)
        self.assertIn("arguments[0]", script)

    def test_form_gives_form(self):
        result, clock, _ = self.run_wait([None, None, "form"])
        self.assertEqual(result, "form")
        self.assertEqual(clock.sleeps, [0.5, 0.5])

    def test_no_sign_gives_none_at_the_limit(self):
        result, clock, driver = self.run_wait([None])
        self.assertIsNone(result)
        self.assertGreaterEqual(clock.now, 12.0)
        self.assertLess(clock.now, 12.5)
        self.assertEqual(len(driver.calls), 25)

    def test_one_poll_that_raises_does_not_stop_the_wait(self):
        result, clock, _ = self.run_wait([RuntimeError("no such window"), "viewer"])
        self.assertEqual(result, "viewer")
        self.assertEqual(clock.sleeps, [0.5])

    def test_one_poll_that_raises_then_no_sign_gives_none(self):
        result, clock, _ = self.run_wait([RuntimeError("no such window"), None])
        self.assertIsNone(result)
        self.assertGreaterEqual(clock.now, 12.0)

    def test_every_poll_raises_raises_the_last_exception(self):
        clock = FakeClock()
        errors = [RuntimeError(f"dead {i}") for i in range(30)]
        driver = FakeDriver(errors)
        with mock.patch.object(bl, "time", clock):
            with self.assertRaises(RuntimeError) as ctx:
                bl._wait_login_form_or_viewer(driver)
        self.assertGreaterEqual(clock.now, 12.0)
        self.assertEqual(str(ctx.exception), f"dead {len(driver.calls) - 1}")


class ExtractLoggedInUsername(unittest.TestCase):
    def test_viewer_marker_gives_the_name(self):
        page = '{"username":"otheruser"}' + MARKER + 'viewername"}}'
        self.assertEqual(bl._extract_logged_in_username(page), "viewername")

    def test_fallback_skips_short_and_filtered_names(self):
        page = ('{"username":"abc"},{"username":"Instagram"},{"username":"Log In"},'
                '{"username":"realuser"}')
        self.assertEqual(bl._extract_logged_in_username(page), "realuser")

    def test_no_name_gives_none(self):
        self.assertIsNone(bl._extract_logged_in_username("<html></html>"))


if __name__ == "__main__":
    unittest.main()
