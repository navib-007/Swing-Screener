"""No Telegram credentials, Docker daemon or external network required."""
import json
import sys
import unittest
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from deploy import swing_telegram as bot  # noqa: E402


def data():
    return [dict(date="2026-12-18", portfolio=dict(
        value_inr=250100, total_inr=100, realized_inr=150, unrealized_inr=-50),
        active=[], exits=[]), dict(portfolio=dict(total_inr=300))]


class TelegramTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.enterContext(patch.object(bot, "STATE", self.root))
        self.snapshot = self.enterContext(patch.object(bot, "snapshot", return_value=(data(), "")))
        self.send = self.enterContext(patch.object(bot, "send"))
        self.early = datetime(2026, 12, 18, 18, 10, tzinfo=bot.IST)
        self.late = self.early.replace(minute=45)

    def test_daily_change_and_deduplication(self):
        bot.scheduled({}, self.early)
        bot.scheduled({}, self.late)
        self.send.assert_called_once()
        body = self.send.call_args.args[1]
        self.assertIn("Day P/L -₹200.00", body)
        self.assertIn("Overall P/L +₹100.00", body)

    def test_exits_replacement_and_missing_totals(self):
        sessions = data()
        sessions[0]["portfolio"].update(total_inr=None, value_inr=None)
        sessions[0]["active"] = [dict(symbol="NEW", status="Open", opened="2026-12-18",
                                     pnl_inr=0, note="", entry_or_reference=120, reward=3,
                                     stop=110, target=150, deadline="2027-01-08", mark_or_exit=120)]
        sessions[0]["exits"] = [dict(symbol="OLD", status="Stop", mark_or_exit=21, pnl_inr=-50)]
        text = bot.report(sessions)
        self.assertIn("Overall P/L unavailable", text)
        self.assertIn("NEW • New entry", text)
        self.assertIn("OLD • Stop", text)

    def test_delayed_and_failed_delivery(self):
        self.snapshot.return_value = ([{"date": "2026-12-17"}], "")
        bot.scheduled({}, self.early)
        self.send.assert_not_called()
        self.snapshot.return_value = data(), ""
        self.send.side_effect = SystemExit("failure")
        with self.assertRaises(SystemExit):
            bot.scheduled({}, self.late)
        self.assertFalse((self.root / "sent").exists())
        self.send.side_effect = None
        bot.scheduled({}, self.late)
        self.assertEqual((self.root / "sent").read_text(), "2026-12-18")

    def test_skips_weekend_early_and_holiday(self):
        bot.scheduled({}, self.early.replace(hour=12))
        bot.scheduled({}, self.late.replace(day=19))
        self.snapshot.assert_not_called()
        self.snapshot.return_value = [], "NSE holiday on 2026-12-18. Showing the previous close."
        bot.scheduled({}, self.late)
        self.send.assert_not_called()

    def test_no_stale_portfolio(self):
        self.snapshot.side_effect = OSError()
        bot.scheduled({}, self.late)
        bot.scheduled({}, self.late)
        self.send.assert_called_once()
        self.assertIn("No confirmed close", self.send.call_args.args[1])
        self.assertNotIn("P/L", self.send.call_args.args[1])

    def test_pairing_selects_only_matching_private_chat(self):
        def reply(n, kind):
            return {"message": {"chat": {"type": kind, "id": n},
                                "from": {"id": n}, "text": "/start abc"}}

        responses = [{"username": "testbot"}, {"url": ""},
                     [reply(1, "group"), reply(2, "private"), {"message": {"text": "hello"}}]]
        with patch.object(bot.sys.stdin, "isatty", return_value=True), \
                patch.object(bot.getpass, "getpass", return_value="1:fake"), \
                patch.object(bot, "api", side_effect=responses), \
                patch.object(bot.secrets, "token_hex", return_value="abc"), \
                patch.object(bot.secrets, "randbelow", return_value=42), \
                patch("builtins.input", side_effect=["", "000042"]):
            self.assertEqual(bot.pair()["chat"], 2)
        self.assertEqual(self.send.call_args.args[0]["chat"], 2)

    def test_install_permissions_and_schedule(self):
        with patch.object(bot, "PROGRAM", self.root / "program"), \
                patch.object(bot, "UNITS", self.root), \
                patch.object(bot, "pair", return_value={"token": "1:fake", "chat": 2}), \
                patch.object(bot.subprocess, "run") as run:
            bot.install()
            run.assert_called_with(["systemctl", "enable", "--now", "swing-telegram.timer"], check=True)
        path = self.root / "config.json"
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(json.loads(path.read_text())["chat"], 2)
        self.assertNotIn("1:fake", (self.root / "swing-telegram.service").read_text())

    def test_api_error_hides_token(self):
        with patch.object(bot.http.client, "HTTPSConnection") as connection:
            connection.return_value.request.side_effect = OSError("/bot1:fake/sendMessage")
            with self.assertRaises(SystemExit) as error:
                bot.api("1:fake", "sendMessage", text="hello")
        self.assertNotIn("1:fake", str(error.exception))
