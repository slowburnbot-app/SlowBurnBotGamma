"""POST /bot/account-disable (app/routers/bot.py): the bot disables an account after a
lock-type stop of the session guard (item #139).

Run from the repo root:  .venv/bin/python -m unittest discover -s tests -v
"""
import asyncio
import unittest
import uuid
from types import SimpleNamespace
from unittest import mock

from pydantic import ValidationError

from app.models.activity_log import ActivityLog
from app.routers import bot as bot_router
from app.schemas.bot import AccountDisableCreate


class Schema(unittest.TestCase):
    def test_lock_kinds_are_accepted(self):
        for kind in ("locked", "challenge", "disabled", "logged_out"):
            AccountDisableCreate(account_id=uuid.uuid4(), kind=kind)

    def test_other_kinds_are_refused(self):
        for kind in ("repeated", "unknown", "ok", ""):
            with self.subTest(kind=kind), self.assertRaises(ValidationError):
                AccountDisableCreate(account_id=uuid.uuid4(), kind=kind)


class Endpoint(unittest.TestCase):
    def test_route_matches_the_client_path(self):
        # bot-client/burnBot_apiClient.py disable_account posts to this path.
        paths = {(r.path, m) for r in bot_router.router.routes for m in getattr(r, "methods", ())}
        self.assertIn(("/bot/account-disable", "POST"), paths)

    def test_disables_and_logs(self):
        account = SimpleNamespace(id=uuid.uuid4(), enabled=True)
        user = SimpleNamespace(id=uuid.uuid4())
        session = mock.MagicMock()
        session.commit = mock.AsyncMock()
        body = AccountDisableCreate(account_id=account.id, kind="locked", reason="lock page")
        with mock.patch.object(bot_router, "_assert_account_owned", mock.AsyncMock(return_value=account)) as owned:
            out = asyncio.run(bot_router.post_account_disable(body, user=user, session=session))
        owned.assert_awaited_once_with(account.id, user, session)
        self.assertEqual(out, {"enabled": False})
        self.assertFalse(account.enabled)
        row = session.add.call_args[0][0]
        self.assertIsInstance(row, ActivityLog)
        self.assertEqual((row.kind, row.status, row.details), ("auto_disable", "locked", "lock page"))
        session.commit.assert_awaited_once()

    def test_account_of_another_user_is_not_found(self):
        from fastapi import HTTPException
        body = AccountDisableCreate(account_id=uuid.uuid4(), kind="locked")
        session = mock.MagicMock()
        session.commit = mock.AsyncMock()
        with mock.patch.object(bot_router, "_assert_account_owned",
                               mock.AsyncMock(side_effect=HTTPException(status_code=404))):
            with self.assertRaises(HTTPException):
                asyncio.run(bot_router.post_account_disable(body, user=SimpleNamespace(id=uuid.uuid4()), session=session))
        session.commit.assert_not_awaited()


if __name__ == "__main__":
    unittest.main()
