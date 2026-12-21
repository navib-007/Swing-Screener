"""Offline checks for dashboard prices, profit and manual scans."""

import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import pandas as pd

from test_swing import FRIDAY, plan, quote, setup
from swing.market import MarketError
from swing.tracker import Ledger, Session
from ui.swing import check_close, position, weekly_scan


class DashboardTests(unittest.TestCase):
    def setUp(self):
        self.pick = replace(plan(), entry=10000, mark=10425, sessions=1)
        self.session = Session(FRIDAY.isoformat(), [self.pick], [], 750, 744, 3,
                               "2026-04-10T18:00:00+05:30")

    def test_per_share_profit_uses_actual_entry_and_simulated_exits(self):
        for mark, expected in [(10425, 425), (9500, -500), (10000, 0), (None, None)]:
            with self.subTest(mark=mark):
                p = replace(self.pick, mark=mark, outcome="Stop" if mark == 9500 else "")
                row = position(p, self.session.day)
                self.assertEqual(row["pnl"], expected)
                if expected is None:
                    self.assertIsNone(row["change"])
                else:
                    self.assertAlmostEqual(row["change"], expected / 100)
        self.assertIsNone(position(plan(), self.session.day)["pnl"])

    @patch("ui.swing.download", return_value=b"archive")
    @patch("ui.swing.read_bars")
    def test_update_rechecks_prices_and_reports_revisions(self, read, download):
        read.return_value = pd.DataFrame([quote(close=104.25, high=105)])
        check_close(self.session)
        self.assertIn("20260410", download.call_args.args[0])
        read.return_value = pd.DataFrame([quote(close=99)])
        with self.assertRaisesRegex(MarketError, "AAA"):
            check_close(self.session)
        self.assertEqual(self.session.active[0].mark, 10425)

    @patch("ui.swing.get_holidays", return_value=set())
    @patch("ui.swing.get_members", return_value=pd.DataFrame(index=range(750)))
    @patch("ui.swing.NSEMarket")
    @patch("ui.swing.rank_setups", return_value=[setup(s) for s in "BCD"])
    def test_manual_scan_saves_a_separate_shortlist(self, rank, market, members, holidays):
        with tempfile.TemporaryDirectory() as temp:
            ledger = Ledger(temp)
            ledger.commit(self.session, None)
            ledger.set_multiple(5)
            report = weekly_scan(ledger, self.session)
            self.assertEqual(report["count"], 3)
            self.assertEqual(report["multiple"], 5)
            # All three are in one industry. The normal two-per-industry limit applies.
            self.assertEqual([s["symbol"] for s in report["rows"]], ["B", "C"])
            for row in report["rows"]:
                self.assertEqual(row["stop"], row["reference"] - row["risk"])
                self.assertEqual(row["target"], row["reference"] + 5 * row["risk"])
                self.assertEqual(row["deadline"], "2026-05-01")
            self.assertEqual(report, json.loads((Path(temp) / "last_scan.json").read_text()))
            ledger.set_multiple(10)
            self.assertEqual(ledger.history(), [self.session])
            market.return_value.history.side_effect = MarketError("Market file missing")
            with self.assertRaises(MarketError):
                weekly_scan(ledger, self.session)
            self.assertEqual(report, json.loads((Path(temp) / "last_scan.json").read_text()))
            self.assertEqual(ledger.history(), [self.session])
