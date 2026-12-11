"""Run counter (bot-client/burnBot_runCounter.py): the daily roll of the maximum runs and the
start offset must survive a client restart on the same day (2026-12-11: each start rolled a new
maximum, so an account at its maximum ran again).

Run from the repo root:  .venv/bin/python -m unittest discover -s tests -v
"""
import json
import os
import tempfile
import unittest
from datetime import datetime, timedelta

from tests import _stubs  # noqa: F401  (sets sys.path)

from burnBot_runCounter import RunCounter


class FakeRng:
    """Gives the values in order and counts the calls."""

    def __init__(self, ints=(), floats=()):
        self.ints, self.floats = list(ints), list(floats)
        self.calls = 0

    def randint(self, a, b):
        self.calls += 1
        value = self.ints.pop(0)
        assert a <= value <= b
        return value

    def uniform(self, a, b):
        self.calls += 1
        value = self.floats.pop(0)
        assert a <= value <= b
        return value


class DailyRollTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.dir.name, "burnBot_runs.json")

    def tearDown(self):
        self.dir.cleanup()

    def test_restart_keeps_the_roll(self):
        rc = RunCounter(self.path)
        self.assertEqual(rc.get_or_roll_daily("a", 1, 2, 90, rng=FakeRng([1], [12.5])), (1, 12.5))
        # A restart: a new object, and a rng that would give other values.
        rc2 = RunCounter(self.path)
        rng = FakeRng([2], [80.0])
        self.assertEqual(rc2.get_or_roll_daily("a", 1, 2, 90, rng=rng), (1, 12.5))
        self.assertEqual(rng.calls, 0)

    def test_same_object_keeps_the_roll(self):
        rc = RunCounter(self.path)
        rc.get_or_roll_daily("a", 1, 2, 90, rng=FakeRng([2], [5.0]))
        self.assertEqual(rc.get_or_roll_daily("a", 1, 2, 90, rng=FakeRng([1], [6.0])), (2, 5.0))

    def test_account_at_maximum_stays_at_maximum_after_restart(self):
        # The bug: max 1 + 1 = 2, count 2, restart rolled 1 + 2 = 3 and the account ran again.
        rc = RunCounter(self.path)
        max_offset, _ = rc.get_or_roll_daily("a", 1, 2, 0, rng=FakeRng([1]))
        rc.increment_run_count("a")
        rc.increment_run_count("a")
        rc2 = RunCounter(self.path)
        max_offset2, _ = rc2.get_or_roll_daily("a", 1, 2, 0, rng=FakeRng([2]))
        self.assertEqual(1 + max_offset2, 2)
        self.assertEqual(rc2.get_run_count("a"), 2)

    def test_roll_survives_the_other_writes(self):
        rc = RunCounter(self.path)
        rc.get_or_roll_daily("a", 1, 2, 90, rng=FakeRng([2], [7.0]))
        rc.set_next_run_time("a", datetime.now().astimezone() + timedelta(minutes=30))
        rc.set_last_run_time("a", last_action="session complete - no issues")
        rc.increment_run_count("a")
        rc.set_next_run_time("a", None)
        rc2 = RunCounter(self.path)
        self.assertEqual(rc2.get_or_roll_daily("a", 1, 2, 90, rng=FakeRng()), (2, 7.0))
        self.assertEqual(rc2.get_run_count("a"), 1)
        self.assertEqual(rc2.get_last_action("a"), "session complete - no issues")

    def test_roll_keeps_the_count_and_the_times(self):
        rc = RunCounter(self.path)
        rc.increment_run_count("a")
        rc.set_last_run_time("a", last_action="done")
        rc.get_or_roll_daily("a", 1, 2, 0, rng=FakeRng([1]))
        self.assertEqual(rc.get_run_count("a"), 1)
        self.assertEqual(rc.get_last_action("a"), "done")
        self.assertIsNotNone(rc.get_last_run_time("a"))

    def test_changed_settings_roll_again(self):
        rc = RunCounter(self.path)
        rc.get_or_roll_daily("a", 1, 2, 90, rng=FakeRng([1], [3.0]))
        self.assertEqual(rc.get_or_roll_daily("a", 1, 3, 90, rng=FakeRng([3], [4.0])), (3, 4.0))
        self.assertEqual(rc.get_or_roll_daily("a", 2, 3, 90, rng=FakeRng([2], [9.0])), (2, 9.0))

    def test_new_day_rolls_again(self):
        rc = RunCounter(self.path)
        rc.get_or_roll_daily("a", 1, 2, 90, rng=FakeRng([1], [3.0]))
        with open(self.path) as f:
            data = json.load(f)
        data["a"]["date"] = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
        with open(self.path, "w") as f:
            json.dump(data, f)
        rc2 = RunCounter(self.path)
        self.assertEqual(rc2.get_or_roll_daily("a", 1, 2, 90, rng=FakeRng([2], [8.0])), (2, 8.0))
        self.assertEqual(rc2.get_run_count("a"), 0)

    def test_accounts_roll_apart(self):
        rc = RunCounter(self.path)
        rc.get_or_roll_daily("a", 1, 2, 0, rng=FakeRng([1]))
        self.assertEqual(rc.get_or_roll_daily("b", 1, 2, 0, rng=FakeRng([2])), (2, 0))
        self.assertEqual(rc.get_or_roll_daily("a", 1, 2, 0, rng=FakeRng()), (1, 0))

    def test_no_random_settings_give_zero(self):
        rc = RunCounter(self.path)
        rng = FakeRng()
        self.assertEqual(rc.get_or_roll_daily("a", 3, 0, 0, rng=rng), (0, 0))
        self.assertEqual(rng.calls, 0)

    def test_old_entry_without_a_roll_rolls_once(self):
        # The file of an older client: an entry for today with no 'roll' key.
        today = datetime.now().strftime("%Y-%m-%d")
        with open(self.path, "w") as f:
            json.dump({"a": {"date": today, "count": 2, "last_run_iso": None,
                             "last_action": None, "next_run_iso": None}}, f)
        rc = RunCounter(self.path)
        self.assertEqual(rc.get_or_roll_daily("a", 1, 2, 0, rng=FakeRng([2])), (2, 0))
        self.assertEqual(rc.get_run_count("a"), 2)
        self.assertEqual(RunCounter(self.path).get_or_roll_daily("a", 1, 2, 0, rng=FakeRng()), (2, 0))

    def test_broken_roll_rolls_again(self):
        today = datetime.now().strftime("%Y-%m-%d")
        with open(self.path, "w") as f:
            json.dump({"a": {"date": today, "count": 0, "roll": {"base": 1, "rng": 2, "max_offset": "x"}}}, f)
        rc = RunCounter(self.path)
        self.assertEqual(rc.get_or_roll_daily("a", 1, 2, 0, rng=FakeRng([1])), (1, 0))


if __name__ == "__main__":
    unittest.main()
