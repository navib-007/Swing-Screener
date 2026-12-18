"""Offline regression tests for the weekly paper tracker."""

import sys
import tempfile
import unittest
from dataclasses import replace
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import Mock, patch

import numpy as np
import pandas as pd
import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from swing.engine import Pick, Setup, advance, cutoff, evaluate, rank_setups
from swing.market import CALENDAR_URL, UPSTOX_CALENDAR_URL, MarketError, get_holidays, read_bars
from swing.tracker import IST, Ledger, Session, last_due, refresh


FRIDAY = date(2026, 4, 10)
MONDAY = date(2026, 4, 13)


def setup(symbol="AAA", industry="Bank"):
    return Setup(symbol, symbol + " Ltd", industry, "IN" + symbol, 78.7, 10000, 500,
                 3.0, 95.3, 58.0, 1.2, 4.6, -1.8, 93.5, 91.1, 21.4, 5.2)


def quote(symbol="AAA", opened=100, high=101, low=99, close=100, previous=100):
    return {"symbol": symbol, "isin": "IN" + symbol, "series": "EQ",
            "open": opened, "high": high, "low": low, "close": close, "previous": previous}


def plan(reward=3):
    return Pick(setup(), 1, FRIDAY.isoformat(), "2026-05-01", reward)


class CalendarTests(unittest.TestCase):
    def setUp(self):
        clock = patch("swing.market.datetime", wraps=datetime)
        self.clock = clock.start()
        self.addCleanup(clock.stop)
        self.clock.now.return_value = datetime(2026, 12, 18, tzinfo=IST)

    @patch("swing.market.requests.get")
    def test_timeout_uses_only_nse_trading_closures(self, get):
        response = Mock()
        days = ["2026-01-26", "2026-04-14", "2026-09-14", "2026-12-25"]
        records = [dict(date=d, holiday_type="TRADING_HOLIDAY", closed_exchanges=["NSE"])
                   for d in days]
        records += [
            dict(date="2026-04-01", holiday_type="SETTLEMENT_HOLIDAY", closed_exchanges=["NSE"]),
            dict(date="2026-11-08", holiday_type="SPECIAL_TIMING", closed_exchanges=[]),
            dict(date="2026-12-01", holiday_type="TRADING_HOLIDAY", closed_exchanges=["BSE"]),
        ]
        response.json.return_value = {"status": "success", "data": records}
        get.side_effect = [requests.Timeout(), response]
        self.assertEqual(get_holidays(), set(map(date.fromisoformat, days)))
        self.assertEqual([c.args[0] for c in get.call_args_list], [CALENDAR_URL, UPSTOX_CALENDAR_URL])

    @patch("swing.market.requests.get")
    def test_native_calendar_takes_priority(self, get):
        days = ["26-Jan-2026", "14-Apr-2026", "14-Sep-2026", "25-Dec-2026"]
        get.return_value.json.return_value = {"CM": [{"tradingDate": d} for d in days]}
        self.assertIn(date(2026, 12, 25), get_holidays())
        get.assert_called_once()

    @patch("swing.market.requests.get")
    def test_saved_calendar_expires_and_stale_responses_are_rejected(self, get):
        get.return_value.json.return_value = {"CM": [], "status": "success", "data": []}
        saved = get_holidays()
        self.assertEqual(len(saved), 20)
        self.assertEqual(cutoff(date(2026, 12, 4), saved), date(2026, 12, 24))
        self.clock.now.return_value = datetime(2027, 1, 4, tzinfo=IST)
        get.return_value.json.return_value["CM"] = [
            {"tradingDate": d.strftime("%d-%b-%Y")} for d in saved]
        with self.assertRaisesRegex(MarketError, "2027"):
            get_holidays()


class TradingRules(unittest.TestCase):
    def test_next_open_sets_levels_then_locks_them(self):
        for multiple in (3, 5, 10):
            with self.subTest(reward=multiple):
                p = plan(multiple)
                self.assertIsNone(p.change)
                trade = evaluate(p, MONDAY, quote(opened=104, high=106, low=103, close=105), set())
                self.assertEqual((trade.opened, trade.entry, trade.stop), ("2026-04-13", 10400, 9900))
                self.assertEqual(trade.target, 10400 + 500 * multiple)
                self.assertAlmostEqual(trade.change, 100 / 104)
                later = evaluate(trade, MONDAY + timedelta(days=1),
                                 quote(opened=105, high=107, low=101, close=106, previous=105), set())
                self.assertEqual((later.entry, later.stop, later.target), (10400, 9900, trade.target))
                self.assertEqual(later.sessions, 2)

    def test_intraday_levels_and_gaps(self):
        trade = replace(plan(), entry=10000, mark=10000, sessions=1, opened=MONDAY.isoformat())
        cases = [
            (quote(low=95), "Stop", 9500),
            (quote(high=115), "Target", 11500),
            (quote(low=93, high=117), "Stop", 9500),
            (quote(opened=87, low=84, high=117), "Stop", 8700),
            (quote(opened=119, high=120, low=92), "Target", 11900),
        ]
        for bar, reason, price in cases:
            with self.subTest(bar=bar):
                result = evaluate(trade, MONDAY + timedelta(days=1), bar, set())
                self.assertEqual((result.outcome, result.mark), (reason, price))

    def test_deadline_rolls_back_over_holiday_and_uses_last_close(self):
        holiday = date(2026, 5, 1)
        last = date(2026, 4, 30)
        self.assertEqual(cutoff(FRIDAY, {holiday}), last)
        expired = evaluate(plan(), last, quote(close=101), {holiday})
        self.assertEqual((expired.outcome, expired.mark), ("Time exit", 10100))
        self.assertEqual(evaluate(replace(plan(), sessions=14), last, quote(), set()).outcome,
                         "Time exit")
        self.assertEqual(evaluate(plan(), last, quote(high=115), {holiday}).outcome, "Target")

    def test_missing_or_adjusted_data_cannot_produce_a_return(self):
        missing = evaluate(plan(), MONDAY, None, set())
        self.assertFalse(missing.outcome)
        self.assertIsNone(missing.change)
        self.assertEqual(evaluate(missing, date(2026, 5, 1), None, set()).outcome, "Expired unpriced")
        trade = replace(plan(), entry=10000, mark=10000)
        for bar in (quote("OTHER"), quote(opened=50, high=51, low=48, close=50, previous=50)):
            unpriced = evaluate(trade, MONDAY, bar, set())
            self.assertTrue(unpriced.price_review)
            self.assertIsNone(unpriced.change)
            self.assertFalse(unpriced.outcome)
            self.assertIsNone(evaluate(unpriced, MONDAY + timedelta(days=1), quote(), set()).mark)

    def test_retains_positions_across_weeks_and_fills_only_vacancies(self):
        ranked = [setup(symbol, sector) for symbol, sector in zip("ABCDEFG", "1112345")]
        first, _ = advance(FRIDAY, [], {}, ranked, 3, set())
        self.assertEqual([p.setup.symbol for p in first], list("ABDEF"))
        bars = {s: quote(s) for s in "ABDEF"}
        bars["A"] = quote("A", low=94)
        bars["D"] = quote("D", high=116)
        next_day, exits = advance(MONDAY, first, bars, ranked[::-1], 10, set())
        self.assertEqual([p.outcome for p in exits], ["Stop", "Target"])
        self.assertEqual([p.setup.symbol for p in next_day], list("GBCEF"))
        self.assertEqual([p.multiple for p in next_day], [10, 3, 10, 3, 3])
        self.assertEqual([p.picked for p in next_day if p.entry], [FRIDAY.isoformat()] * 3)
        self.assertTrue(all(p.entry is None for p in next_day if p.multiple == 10))
        remaining, _ = advance(MONDAY, first, bars, ranked[:2], 3, set())
        self.assertEqual(len(remaining), 3)

    def test_ranking_filters_and_risk_rounding(self):
        # Alternating gains and losses give a rising trend with RSI close to 60.
        closes = 150 + np.arange(201) * 0.20 + np.arange(201) % 2
        frame = pd.DataFrame({
            "date": pd.bdate_range(end=FRIDAY, periods=201).astype(str),
            "symbol": "AAA", "isin": "INAAA", "close": closes, "high": closes + 1,
            "low": closes - 1, "previous": np.roll(closes, 1), "volume": 1_000_000,
            "turnover": 200_000_000,
        })
        members = pd.DataFrame([vars(setup()) | {"series": "EQ"}]).set_index("symbol")
        ranked = rank_setups(frame, members)
        self.assertEqual(len(ranked), 1)
        self.assertEqual(ranked[0].risk, 315)  # ATR 2.10, risk 1.5 × ATR
        self.assertEqual(rank_setups(frame.iloc[1:], members), [])
        self.assertEqual(rank_setups(frame.assign(turnover=99_999_999), members), [])
        self.assertEqual(rank_setups(frame.assign(isin="CHANGED"), members), [])
        frame.loc[100, "previous"] *= 2
        self.assertEqual(rank_setups(frame, members), [])


class SchedulingAndStorage(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.ledger = Ledger(Path(tmp.name))

    def seed(self):
        first = Session(FRIDAY.isoformat(), [plan()], [], 751, 744, 99, "2026-04-10T18:00:00+05:30")
        self.ledger.commit(first, None)
        return first

    def test_ist_deadline_and_weekends(self):
        for day in (10, 11, 12, 13):
            self.assertEqual(last_due(datetime(2026, 4, day, 12, 29, tzinfo=timezone.utc)),
                             FRIDAY if day > 10 else FRIDAY - timedelta(days=1))
        self.assertEqual(last_due(datetime(2026, 4, 13, 12, 30, tzinfo=timezone.utc)), MONDAY)
        self.assertEqual(last_due(datetime(2026, 4, 12, 19, tzinfo=IST)), FRIDAY)

    def test_repeated_or_racing_writes_cannot_overwrite_a_session(self):
        first = self.seed()
        other = Ledger(self.ledger.root)
        other.commit(replace(first, active=[]), None)
        self.assertEqual(other.history(), [first])
        with self.assertRaises(MarketError):
            other.commit(replace(first, day=MONDAY.isoformat()), None)
        self.assertEqual(self.ledger.latest(), first)

    def test_reward_choice_is_persistent_and_cannot_change_past_days(self):
        self.ledger.set_multiple(5, datetime(2026, 4, 10, 18, 1, tzinfo=IST))
        self.ledger.set_multiple(10, datetime(2026, 4, 13, 18, 1, tzinfo=IST))
        other = Ledger(self.ledger.root)
        self.assertEqual(other.multiple(datetime(2026, 4, 10, 18, tzinfo=IST)), 3)
        self.assertEqual(other.multiple(datetime(2026, 4, 13, 18, tzinfo=IST)), 5)
        self.assertEqual(other.multiple(datetime(2026, 4, 14, 18, tzinfo=IST)), 10)
        with self.assertRaises(ValueError):
            other.set_multiple(2)

    @patch("swing.tracker.get_holidays", return_value={date(2026, 4, 14)})
    @patch("swing.tracker.NSEMarket")
    @patch("swing.tracker.get_members")
    @patch("swing.tracker.rank_setups", return_value=[setup("BBB")])
    def test_catch_up_in_order_and_retry_without_duplicate_fills(self, rank, members, market, holidays):
        self.seed()
        members.return_value = pd.DataFrame([quote(), quote("BBB")]).set_index("symbol")
        market.return_value.bars.return_value = pd.DataFrame([quote(), quote("BBB")])
        now = datetime(2026, 4, 15, 18, tzinfo=IST)
        last = refresh(self.ledger, now)
        self.assertEqual([s.day for s in self.ledger.history()], ["2026-04-15", "2026-04-13", "2026-04-10"])
        self.assertEqual([p.sessions for p in last.active], [2, 1])
        self.assertEqual(last, refresh(self.ledger, now))
        self.assertEqual(rank.call_count, 2)
        self.assertEqual(members.call_count, 1)
        self.assertEqual(holidays.call_count, 1)

    @patch("swing.tracker.get_holidays", return_value=set())
    @patch("swing.tracker.NSEMarket")
    def test_unpublished_file_preserves_previous_plans(self, market, holidays):
        first = self.seed()
        market.return_value.bars.return_value = None
        with self.assertRaisesRegex(MarketError, "2026-04-13"):
            refresh(self.ledger, datetime(2026, 4, 15, 19, tzinfo=IST))
        self.assertEqual(self.ledger.history(), [first])
        self.assertIn("2026-04-13", self.ledger.last_check()[1])
        self.assertEqual(market.return_value.bars.call_count, 1)
        with self.assertRaises(MarketError):
            read_bars(b"unavailable", MONDAY)

    @patch("swing.tracker.get_holidays", return_value={MONDAY})
    @patch("swing.tracker.get_members")
    def test_holiday_preserves_prior_session(self, members, holidays):
        first = self.seed()
        self.assertEqual(refresh(self.ledger, datetime(2026, 4, 13, 18, tzinfo=IST)), first)
        self.assertIn("holiday", self.ledger.last_check()[1])
        members.assert_not_called()


if __name__ == "__main__":
    unittest.main()
