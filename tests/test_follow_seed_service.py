"""Backend rules for follow seeds: source-label stats and cool-down reactivation.
Run from the repo root:  .venv/bin/python -m unittest discover -s tests -v"""
import asyncio
import unittest
import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from app.models.follow_seed import FollowSeed
from app.services import follow_seeds
from app.services.follow_seeds import (_source_action, _source_prefix, pool_action_rates, reactivate_if_cooled,
                                       remove_seed, reset_seed_state, seed_stats_by_handle)

NOW = datetime(2026, 11, 25, 12, 0, tzinfo=timezone.utc)


def make(**kw):
    s = FollowSeed(id=uuid.uuid4(), handle="x", origin="similar:y", active=True)
    for k, v in kw.items():
        setattr(s, k, v)
    return s


class SourcePrefix(unittest.TestCase):
    def test_all_four_labels_map_to_the_handle(self):
        for label in ("followers", "following", "similar", "likers"):
            self.assertEqual(_source_prefix(f"Nike[{label}]"), "nike")

    def test_topic_source_does_not_share_a_bucket_with_the_account(self):
        self.assertEqual(_source_prefix("#nike[likers]"), "#nike")

    def test_empty_source(self):
        self.assertIsNone(_source_prefix(None))
        self.assertIsNone(_source_prefix("[likers]"))


class SourceAction(unittest.TestCase):
    def test_label_is_the_action(self):
        self.assertEqual(_source_action("Nike[likers]"), "likers")
        self.assertEqual(_source_action("#nike[likers]"), "likers")
        self.assertEqual(_source_action("suggested[accounts]"), "accounts")

    def test_no_label(self):
        self.assertIsNone(_source_action(None))
        self.assertIsNone(_source_action("manual"))


class PoolActionRates(unittest.TestCase):
    STATS = {
        "a": {"by_action": {"likers": {"complete": 60, "followed_back": 12}, "followers": {"complete": 140, "followed_back": 70}}},
        "b": {"by_action": {"likers": {"complete": 40, "followed_back": 8}}},
        "other": {"by_action": {"likers": {"complete": 1000, "followed_back": 900}}},
    }

    def test_only_seed_handles_count_and_actions_stay_apart(self):
        rates = pool_action_rates(self.STATS, {"a", "b"})
        self.assertEqual(rates["likers"], 0.2)       # (12 + 8) / (60 + 40); "other" is not a seed
        self.assertEqual(rates["followers"], 0.5)

    def test_an_action_with_too_little_data_is_left_out(self):
        n = follow_seeds.MIN_POOL_RATE_SAMPLE
        self.assertEqual(n, 100)
        rates = pool_action_rates({"a": {"by_action": {"similar": {"complete": n - 1, "followed_back": 10}}}}, {"a"})
        self.assertNotIn("similar", rates)
        rates = pool_action_rates({"a": {"by_action": {"similar": {"complete": n, "followed_back": 10}}}}, {"a"})
        self.assertEqual(rates["similar"], 0.1)

    def test_seed_without_history(self):
        self.assertEqual(pool_action_rates({}, {"a"}), {})


class WindowedStats(unittest.TestCase):
    """seed_stats_by_handle: by_action counts the window, the top-level numbers stay all-time."""

    class FakeSession:
        def __init__(self, rows):
            self.rows, self.statements = rows, []

        async def execute(self, stmt):
            self.statements.append(stmt)
            return SimpleNamespace(all=lambda: self.rows)

    def row(self, source, total, complete, fb, complete_w, fb_w):
        return SimpleNamespace(source=source, total=total, complete=complete, followed_back=fb,
                               complete_w=complete_w, followed_back_w=fb_w)

    def test_by_action_uses_the_window_and_the_rest_stays_all_time(self):
        session = self.FakeSession([
            self.row("Nike[likers]", 300, 250, 50, 100, 30),
            self.row("Nike[followers]", 40, 40, 20, 0, 0),
        ])
        stats, account_rate = asyncio.run(seed_stats_by_handle(session, uuid.uuid4()))
        nike = stats["nike"]
        self.assertEqual((nike["total"], nike["complete"], nike["followed_back"]), (340, 290, 70))
        self.assertEqual(nike["by_action"]["likers"], {"complete": 100, "followed_back": 30})
        self.assertEqual(nike["by_action"]["followers"], {"complete": 0, "followed_back": 0})
        self.assertEqual(account_rate, round(70 / 290, 2))   # the account-wide rate is all-time

    def test_the_window_is_120_days_by_default(self):
        self.assertEqual(follow_seeds.FOLLOW_WINDOW_DAYS, 120)
        session = self.FakeSession([])
        asyncio.run(seed_stats_by_handle(session, uuid.uuid4()))
        sql = str(session.statements[0].compile(compile_kwargs={"literal_binds": False}))
        self.assertEqual(sql.count("follow_targets.follow_date >="), 2)   # complete_w and followed_back_w

    def test_the_cutoff_date_moves_with_window_days(self):
        def cutoff(days):
            session = self.FakeSession([])
            asyncio.run(seed_stats_by_handle(session, uuid.uuid4(), window_days=days))
            params = session.statements[0].compile().params
            return [v for v in params.values() if hasattr(v, "year") and not hasattr(v, "hour")]
        today = datetime.now(timezone.utc).date()
        self.assertIn(today - timedelta(days=120), cutoff(120))
        self.assertIn(today - timedelta(days=30), cutoff(30))


class CooldownReactivation(unittest.TestCase):
    def retired(self, **kw):
        return make(active=False, retire_reason="saturated 90% then 95% (likers)", last_saturation=95,
                    last_action="likers", strikes=2, retired_at=NOW - timedelta(days=31), **kw)

    def test_seed_comes_back_after_its_cooldown(self):
        s = self.retired(cooldown_until=NOW - timedelta(minutes=1))
        self.assertTrue(reactivate_if_cooled(s, NOW))
        self.assertTrue(s.active)
        self.assertIsNone(s.retire_reason)
        self.assertIsNone(s.cooldown_until)
        self.assertIsNone(s.last_saturation)   # not one strike from retirement again
        self.assertEqual(s.strikes, 0)

    def test_seed_stays_down_during_the_cooldown(self):
        s = self.retired(cooldown_until=NOW + timedelta(days=3))
        self.assertFalse(reactivate_if_cooled(s, NOW))
        self.assertFalse(s.active)

    def test_permanent_retirement_never_comes_back(self):
        s = make(active=False, retire_reason="private profile", cooldown_until=None)
        self.assertFalse(reactivate_if_cooled(s, NOW))
        self.assertFalse(s.active)

    def test_active_seed_is_untouched(self):
        s = make(cooldown_until=NOW - timedelta(days=1), last_saturation=40)
        self.assertFalse(reactivate_if_cooled(s, NOW))
        self.assertEqual(s.last_saturation, 40)


class UserRemoval(unittest.TestCase):
    def test_remove_keeps_a_tombstone_that_never_comes_back_by_itself(self):
        s = make(cooldown_until=NOW - timedelta(days=1))
        remove_seed(s, NOW)
        self.assertFalse(s.active)
        self.assertEqual(s.removed_at, NOW)
        self.assertIsNone(s.cooldown_until)
        self.assertFalse(reactivate_if_cooled(s, NOW + timedelta(days=90)))

    def test_re_adding_a_removed_handle_clears_the_tombstone(self):
        s = make()
        remove_seed(s, NOW)
        reset_seed_state(s)
        self.assertTrue(s.active)
        self.assertIsNone(s.removed_at)


class UserReEnable(unittest.TestCase):
    def test_reenable_clears_saturation_strikes_and_cooldown(self):
        s = make(active=False, retire_reason="disabled by user", last_saturation=100, last_action="likers",
                 strikes=1, cooldown_until=NOW + timedelta(days=9), retired_at=NOW)
        reset_seed_state(s)
        self.assertTrue(s.active)
        self.assertEqual((s.last_saturation, s.last_action, s.strikes, s.cooldown_until, s.retire_reason),
                         (None, None, 0, None, None))


if __name__ == "__main__":
    unittest.main()
