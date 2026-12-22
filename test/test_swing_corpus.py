"""Accounting and exit-day reinvestment using offline daily bars."""

import json
import tempfile
import unittest
from contextlib import closing
from dataclasses import asdict, replace
from datetime import datetime, timedelta
from unittest.mock import Mock, patch

import pandas as pd

from test_swing import FRIDAY, MONDAY, plan, quote, setup
from swing.engine import (CORPUS, INITIAL_SLOT, advance, balances_after,
                          initial_balances, portfolio)
from swing.market import MarketError
from swing.tracker import FUNDED_CORPUS, IST, Ledger, Session, record_session


class CorpusTests(unittest.TestCase):
    def setUp(self):
        self.balances = initial_balances()
        self.ranked_on = FRIDAY.isoformat()
        self.bars = {"AAA": quote(low=94), "BBB": quote("BBB", high=140, low=80, close=103)}
        self.reserves = [setup(), setup("BBB")]

    def test_legacy_snapshot_and_whole_share_costs(self):
        pick = replace(plan(), entry=206340, mark=217500)
        record = asdict(Session(self.ranked_on, [pick], [], 750, 744, 92, ""))
        del record["balances"]
        del record["active"][0]["capital"], record["active"][0]["ranked_on"]
        session = Session.decode(json.dumps(record))
        self.assertEqual(session.balances, [5_000_000] * 5)
        self.assertEqual(session.active[0].quantity, 24)
        self.assertEqual(session.account["cash"], 25_000_000 - 24 * 206340)
        self.assertEqual(session.account["total"], 267840)
        self.assertEqual(session.summary()["active"][0]["pnl_inr"], 2678.40)

    def test_contribution_keeps_history_and_funds_replacement(self):
        with tempfile.TemporaryDirectory() as root:
            ledger = Ledger(root)
            held = replace(plan(), entry=10000, mark=10000, opened=self.ranked_on)
            before = ledger.commit(Session(self.ranked_on, [held], [], 2, 2, 2, ""), None)
            with closing(ledger.connect()) as db:
                original, = db.execute("SELECT payload FROM sessions").fetchone()
            now = datetime.combine(FRIDAY, datetime.min.time(), IST)
            effective = ledger.schedule_contribution(now)
            self.assertEqual(effective, (FRIDAY + timedelta(days=1)).isoformat())
            self.assertEqual(ledger.schedule_contribution(now + timedelta(days=5)), effective)
            members = pd.DataFrame({"isin": ["INAAA", "INBBB"]}, index=["AAA", "BBB"])
            with patch("swing.tracker.rank_setups", return_value=[]):
                funded = record_session(MONDAY, ledger, before, Mock(), members, set(),
                                        pd.DataFrame([quote(), quote("BBB")]))
                self.assertEqual(funded.active, [replace(held, sessions=1)])
                self.assertEqual(funded.account["total"], 0)
                self.assertEqual(funded.account["cash"] - before.account["cash"], FUNDED_CORPUS - CORPUS)
                with closing(ledger.connect()) as db, db:
                    db.execute("UPDATE reserves SET payload=? WHERE day=?",
                               (json.dumps([asdict(setup("BBB"))]), funded.day))
                tuesday = MONDAY + timedelta(days=1)
                bars = pd.DataFrame(list(self.bars.values()))
                replaced = record_session(tuesday, ledger, funded, Mock(), members, set(), bars)
                self.assertEqual(record_session(tuesday, ledger, funded, Mock(), members, set(), bars),
                                 replaced)
            self.assertEqual(replaced.active[0].capital, 9_750_000)
            self.assertEqual(replaced.active[0].fill, "Close")
            self.assertEqual(replaced.account["realized"], -250_000)
            self.assertEqual(replaced.account["value"], FUNDED_CORPUS - 250_000)
            self.assertEqual(ledger.history()[-1].account["corpus"], CORPUS)
            with closing(ledger.connect()) as db:
                payload, = db.execute("SELECT payload FROM sessions WHERE day=?", (self.ranked_on,)).fetchone()
            self.assertEqual(payload, original)

    def test_manual_exit_books_the_close_and_funds_the_ranked_replacement_once(self):
        with tempfile.TemporaryDirectory() as root:
            ledger = Ledger(root)
            held = replace(plan(), entry=10000, mark=10000, opened=self.ranked_on)
            previous = ledger.commit(Session(self.ranked_on, [held], [], 2, 2, 2, ""), None)
            ledger.seed_reserves(self.ranked_on, self.reserves)
            now = datetime(2026, 4, 13, 14, tzinfo=IST)
            self.assertEqual(ledger.queue_exit(held.key, now), ("AAA", MONDAY.isoformat()))
            self.assertEqual(ledger.queue_exit(held.key, now), ("AAA", MONDAY.isoformat()))
            self.assertEqual(ledger.latest(), previous)
            members = pd.DataFrame({"isin": ["INAAA", "INBBB"]}, index=["AAA", "BBB"])
            bars = pd.DataFrame([quote(high=104, close=103), self.bars["BBB"]])
            with patch("swing.tracker.rank_setups", return_value=[]):
                result = record_session(MONDAY, ledger, previous, Mock(), members, set(), bars)
                self.assertEqual(record_session(MONDAY, ledger, previous, Mock(), members, set(), bars), result)
            sold, = result.exits
            replacement, = result.active
            self.assertEqual((sold.outcome, sold.mark, sold.profit), ("Manual exit", 10300, 150000))
            self.assertEqual((replacement.setup.symbol, replacement.fill, replacement.slot), ("BBB", "Close", 1))
            self.assertEqual(replacement.capital, INITIAL_SLOT + sold.profit)
            self.assertEqual(result.account["realized"], sold.profit)
            self.assertEqual(result.account["unrealized"], 0)
            self.assertEqual(ledger.pending_exits(), {})
            self.assertEqual(ledger.history()[-1], previous)

    def test_manual_exit_never_backdates_and_can_be_cancelled(self):
        with tempfile.TemporaryDirectory() as root:
            ledger = Ledger(root)
            held = replace(plan(), entry=10000, mark=10000, opened=self.ranked_on)
            ledger.commit(Session(self.ranked_on, [held], [], 1, 1, 1, ""), None)
            after_close = datetime(2026, 4, 13, 15, 30, tzinfo=IST)
            tuesday = (MONDAY + timedelta(days=1)).isoformat()
            self.assertEqual(ledger.queue_exit(held.key, after_close), ("AAA", tuesday))
            self.assertEqual(ledger.due_exits(MONDAY.isoformat()), frozenset())
            self.assertEqual(ledger.due_exits(tuesday), frozenset({held.key}))
            ledger.cancel_exit(held.key)
            self.assertEqual(ledger.pending_exits(), {})
            with self.assertRaises(MarketError):
                ledger.queue_exit("stale/pick", after_close)

    def test_manual_exit_preserves_earlier_stops_and_waits_for_verified_prices(self):
        held = replace(plan(), entry=10000, mark=10000, opened=self.ranked_on)
        for bars, expected in [({"AAA": quote(low=94)}, "Stop"), ({}, None)]:
            with self.subTest(expected=expected):
                active, exits = advance(MONDAY, [held], bars, [], 3, set(), manual_exits={held.key})
                if expected:
                    self.assertEqual(exits[0].outcome, expected)
                else:
                    self.assertIsNone(active[0].mark)
                    self.assertFalse(exits)
        active, exits = advance(MONDAY, [held], {"AAA": quote()}, [setup("BBB")], 3, set(),
                                manual_exits={held.key})
        self.assertEqual(exits[0].outcome, "Manual exit")
        self.assertEqual((active[0].setup.symbol, active[0].status), ("BBB", "Next open"))

    def test_reinvest_at_close_on_stop_target_and_deadline(self):
        for outcome, bar, sold, sessions in [
            ("Stop", quote(low=94), 9500, 0),
            ("Target", quote(high=116), 11500, 0),
            ("Time exit", quote(close=101), 10100, 14),
        ]:
            with self.subTest(outcome=outcome):
                old = plan() if not sessions else replace(plan(), sessions=sessions, entry=10000, mark=10000)
                active, exits = advance(
                    MONDAY, [old], dict(self.bars, AAA=bar), [], 5, set(),
                    reserves=self.reserves, ranked_on=self.ranked_on, balances=self.balances)
                self.assertEqual((len(active), len(exits)), (1, 1))
                self.assertEqual((exits[0].outcome, exits[0].mark), (outcome, sold))
                new = active[0]
                self.assertEqual((new.setup.symbol, new.fill, new.opened, new.sessions),
                                 ("BBB", "Close", MONDAY.isoformat(), 0))
                self.assertEqual((new.entry, new.stop, new.target, new.profit), (10300, 9800, 12800, 0))
                self.assertEqual(new.quantity, 500 * sold // 10300)
                self.assertEqual(new.capital, 500 * sold)
                funds = balances_after(self.balances, exits)
                realized = 500 * (sold - 10000)
                portfolio_now = portfolio(active, funds)
                self.assertEqual(portfolio_now["cash"], 4 * INITIAL_SLOT + new.capital % new.entry)
                self.assertEqual(portfolio_now["total"], realized)
                self.assertEqual(portfolio_now["unrealized"], 0)
                later, closed = advance(
                    MONDAY + timedelta(days=1), active,
                    {"BBB": quote("BBB", opened=103, high=105, low=101, close=104, previous=103)},
                    [], 3, set(), balances=funds)
                self.assertFalse(closed)
                account = portfolio(later, funds)
                self.assertEqual(account["realized"], realized)
                self.assertEqual(account["value"], CORPUS + realized + new.quantity * 100)
                self.assertAlmostEqual(account["return_pct"], 100 * account["total"] / CORPUS)

    def test_unverified_reserves_and_new_signals_wait_for_open(self):
        for rank_day, bar in [
            (MONDAY.isoformat(), quote("BBB")), (None, quote("BBB")),
            (self.ranked_on, None), (self.ranked_on, quote("BBB", previous=95)),
            (self.ranked_on, dict(quote("BBB"), series="BE")),
            (self.ranked_on, dict(quote("BBB"), isin="CHANGED")),
            (self.ranked_on, quote("BBB", low=60, close=60)),
        ]:
            with self.subTest(day=rank_day, bar=bar):
                active, _ = advance(MONDAY, [plan()], dict(self.bars, BBB=bar), [setup("NOW")], 3,
                                    set(), reserves=self.reserves, ranked_on=rank_day)
                p, = active
                self.assertEqual((p.setup.symbol, p.slot, p.entry, p.capital), ("NOW", 1, None, 4750000))
                self.assertFalse(p.quantity)
                self.assertEqual(portfolio(active, [p.capital] + self.balances[1:])["cash"], 24750000)

    def test_multiple_exits_skip_held_exited_duplicates_and_full_industries(self):
        picks = [replace(plan(), setup=setup(s, industry), slot=i)
                 for i, (s, industry) in enumerate([("AAA", "Bank"), ("BBB", "Bank"),
                                                    ("C", "Tech"), ("D", "Tech"), ("E", "Retail")], 1)]
        bars = {p.setup.symbol: quote(p.setup.symbol) for p in picks}
        bars.update(AAA=quote(low=91), BBB=quote("BBB", high=116))
        reserves = [setup("AAA"), setup("E", "Retail"), setup("F", "Tech"),
                    setup("G"), setup("G"), setup("H")]
        bars.update({s: quote(s) for s in "FGH"})
        active, exits = advance(MONDAY, picks, bars, [], 3, set(),
                                reserves=reserves, ranked_on=self.ranked_on)
        self.assertEqual([p.setup.symbol for p in active], ["G", "H", "C", "D", "E"])
        self.assertEqual([p.capital for p in active[:2]], [4750000, 5750000])
        self.assertEqual(portfolio(active, balances_after(self.balances, exits))["total"], 500000)

    def test_missing_marks_never_manufacture_cash_or_returns(self):
        held = replace(plan(), entry=10000, mark=None, sessions=14)
        self.assertIsNone(portfolio([held], self.balances)["total"])
        active, exits = advance(MONDAY, [held], {}, [setup("C")], 3, set())
        funds = balances_after(self.balances, exits)
        self.assertIsNone(funds[0])
        self.assertEqual(active[0].slot, 2)
        result = portfolio(active, funds)
        self.assertEqual(result["blocked"], [1])
        self.assertIsNone(result["total"])
        self.assertEqual(result["cash"], 4 * INITIAL_SLOT)

    def test_one_share_must_be_affordable(self):
        active, exits = advance(MONDAY, [plan()], {"AAA": quote(opened=50001, high=50001)}, [], 3, set())
        self.assertEqual(exits[0].outcome, "No entry")
        self.assertEqual(balances_after(self.balances, exits), self.balances)
        self.assertFalse(active)

    def test_persist_rankings_and_reinvest_once_on_retry(self):
        with tempfile.TemporaryDirectory() as root:
            ledger = Ledger(root)
            previous = Session(self.ranked_on, [plan()], [], 2, 2, 2, "")
            ledger.commit(previous, None)
            ledger.seed_reserves(self.ranked_on, [setup("REMOVED")] + self.reserves)
            self.assertEqual(ledger.latest(), previous)
            members = pd.DataFrame({"isin": ["INAAA", "INBBB"]}, index=["AAA", "BBB"])
            with patch("swing.tracker.rank_setups", return_value=[setup("CCC", "Retail")]):
                for _ in range(2):
                    record_session(MONDAY, ledger, previous, Mock(), members, set(),
                                   pd.DataFrame([quote("REMOVED"), *self.bars.values()]))
            snapshot = ledger.latest()
            self.assertEqual(len(ledger.history()), 2)
            self.assertEqual(snapshot.account["realized"], -250000)
            self.assertEqual(snapshot.active[0].setup.symbol, "BBB")
            self.assertEqual(snapshot.active[0].ranked_on, self.ranked_on)
            self.assertEqual(snapshot.active[0].capital, 4750000)
            self.assertEqual(snapshot.summary()["portfolio"]["value_inr"], 247500)
            self.assertEqual(ledger.reserves(snapshot.day), [setup("CCC", "Retail")])
