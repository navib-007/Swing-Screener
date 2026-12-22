"""Persistent weekday tracker. From src, run `python -m swing.tracker` to refresh."""

import argparse
import json
import logging
import os
import sqlite3
from contextlib import closing
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from .engine import (CORPUS, MULTIPLES, SLOTS, Pick, Setup, advance, balances_after, initial_balances,
                     portfolio, rank_setups)
from .market import MarketError, NSEMarket, get_holidays, get_members

IST = ZoneInfo("Asia/Kolkata")
UPDATE_HOUR = 18
MARKET_CLOSE = time(15, 30)
FUNDED_CORPUS = 500_000 * 100
DATA_DIR = Path(os.getenv("SCREENIPY_SWING_DIR", Path(__file__).resolve().parents[1] / ".swing"))
logger = logging.getLogger(__name__)


@dataclass
class Session:
    day: str
    active: list[Pick]
    exits: list[Pick]
    members: int
    quoted: int
    qualified: int
    updated: str
    # Legacy snapshots start with the original allocation in each slot.
    balances: list[int | None] = field(default_factory=initial_balances)

    corpus: int = CORPUS
    reserve: int = 0

    @property
    def account(self):
        return portfolio(self.active, self.balances, self.corpus, self.reserve)

    @classmethod
    def decode(cls, payload):
        value = json.loads(payload)
        for field in ("active", "exits"):
            value[field] = [Pick.from_record(row) for row in value[field]]
        return cls(**value)

    def summary(self):
        def describe(pick):
            return {
                "symbol": pick.setup.symbol, "status": pick.status, "slot": pick.slot,
                "shares": pick.quantity, "fill": pick.fill, "opened": pick.opened,
                "ranked_on": pick.ranked_on or pick.picked,
                "cost_inr": pick.cost / 100,
                "pnl_inr": pick.profit / 100 if pick.profit is not None else None,
                "entry_or_reference": pick.basis / 100, "stop": pick.stop / 100,
                "target": pick.target / 100, "reward": pick.multiple,
                "mark_or_exit": pick.mark / 100 if pick.mark else None,
                "return_pct": round(pick.change, 2) if pick.change is not None else None,
                "selected": pick.picked, "deadline": pick.deadline, "note": pick.note,
            }
        account = self.account
        totals = {key + "_inr": account[key] / 100 if account[key] is not None else None
                  for key in ("corpus", "cash", "invested", "realized", "unrealized", "total", "value")}
        pct = account["return_pct"]
        totals.update(return_pct=round(pct, 2) if pct is not None else None,
                      unpriced_slots=account["blocked"])
        return {"date": self.day, "portfolio": totals,
                "active": [describe(p) for p in self.active], "exits": [describe(p) for p in self.exits]}


class Ledger:
    """One immutable, atomic snapshot per trading date. Jobs can safely retry."""

    def __init__(self, root=DATA_DIR):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.path = self.root / "tracker.sqlite3"
        with closing(self.connect()) as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS sessions(day TEXT PRIMARY KEY, payload TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS reserves(day TEXT PRIMARY KEY, payload TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS preferences(
                    effective TEXT PRIMARY KEY, multiple INTEGER CHECK(multiple IN (3,5,10))
                );
                CREATE TABLE IF NOT EXISTS capital_contribution(
                    id INTEGER PRIMARY KEY CHECK(id=1), effective TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS manual_exits(
                    pick_key TEXT PRIMARY KEY, eligible_from TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS checks(
                    id INTEGER PRIMARY KEY CHECK(id=1), checked TEXT, message TEXT
                );
            """)

    def connect(self):
        return sqlite3.connect(self.path, timeout=30)

    def schedule_contribution(self, now=None):
        """Schedule the contribution once without editing existing sessions."""
        tomorrow = (now or datetime.now(IST)).astimezone(IST).date() + timedelta(days=1)
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            latest, = db.execute("SELECT MAX(day) FROM sessions").fetchone()
            if latest:
                tomorrow = max(tomorrow, date.fromisoformat(latest) + timedelta(days=1))
            db.execute("INSERT OR IGNORE INTO capital_contribution VALUES (1, ?)", (tomorrow.isoformat(),))
            return db.execute("SELECT effective FROM capital_contribution WHERE id=1").fetchone()[0]

    @staticmethod
    def _corpus_on(db, day):
        effective = db.execute("SELECT effective FROM capital_contribution WHERE id=1").fetchone()
        return FUNDED_CORPUS if effective and day >= effective[0] else CORPUS

    def corpus_on(self, day):
        with closing(self.connect()) as db:
            return self._corpus_on(db, day)

    def history(self):
        with closing(self.connect()) as db:
            return [Session.decode(row[0]) for row in db.execute(
                "SELECT payload FROM sessions ORDER BY day DESC")]

    @staticmethod
    def _latest(db):
        row = db.execute("SELECT payload FROM sessions ORDER BY day DESC LIMIT 1").fetchone()
        return Session.decode(row[0]) if row else None

    def latest(self):
        with closing(self.connect()) as db:
            return self._latest(db)

    def queue_exit(self, pick_key, now=None):
        """Schedule a close that has not happened yet, even when the ledger is behind."""
        local = (now or datetime.now(IST)).astimezone(IST)
        eligible = local.date() + timedelta(days=local.time() >= MARKET_CLOSE)
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            latest = self._latest(db)
            pick = next((p for p in latest.active if p.key == pick_key), None) if latest else None
            if not pick or not pick.quantity:
                raise MarketError("This paper position is no longer open. Refresh the dashboard.")
            eligible = max(eligible, date.fromisoformat(latest.day) + timedelta(days=1))
            while eligible.weekday() >= 5:
                eligible += timedelta(days=1)
            db.execute("INSERT OR IGNORE INTO manual_exits VALUES (?, ?)", (pick.key, eligible.isoformat()))
            saved, = db.execute("SELECT eligible_from FROM manual_exits WHERE pick_key=?", (pick.key,)).fetchone()
            return pick.setup.symbol, saved

    def cancel_exit(self, pick_key):
        with closing(self.connect()) as db, db:
            deleted = db.execute("DELETE FROM manual_exits WHERE pick_key=?", (pick_key,)).rowcount
            if not deleted:
                raise MarketError("This exit is no longer queued. Refresh the dashboard.")

    def pending_exits(self):
        with closing(self.connect()) as db:
            return dict(db.execute("SELECT pick_key, eligible_from FROM manual_exits"))

    @staticmethod
    def _due_exits(db, day):
        return frozenset(key for key, in db.execute(
            "SELECT pick_key FROM manual_exits WHERE eligible_from <= ?", (day,)))

    def due_exits(self, day):
        with closing(self.connect()) as db:
            return self._due_exits(db, day)

    def last_check(self):
        with closing(self.connect()) as db:
            return db.execute("SELECT checked, message FROM checks WHERE id=1").fetchone()

    def check(self, message):
        with closing(self.connect()) as db, db:
            db.execute("INSERT OR REPLACE INTO checks VALUES (1, ?, ?)",
                       (datetime.now(IST).isoformat(timespec="seconds"), message))

    def set_multiple(self, multiple, now=None):
        if multiple not in MULTIPLES:
            raise ValueError("Unsupported reward multiple.")
        now = now or datetime.now(IST)
        with closing(self.connect()) as db, db:
            db.execute("INSERT OR REPLACE INTO preferences VALUES (?, ?)", (now.isoformat(), multiple))

    def multiple(self, at=None):
        at = at or datetime.now(IST)
        with closing(self.connect()) as db:
            row = db.execute(
                "SELECT multiple FROM preferences WHERE effective <= ? ORDER BY effective DESC LIMIT 1",
                (at.isoformat(),),
            ).fetchone()
            return row[0] if row else MULTIPLES[0]

    def reserves(self, day):
        with closing(self.connect()) as db:
            row = db.execute("SELECT payload FROM reserves WHERE day=?", (day,)).fetchone()
        return [Setup(**s) for s in json.loads(row[0])] if row else []

    @staticmethod
    def _store_reserves(db, day, ranked):
        payload = json.dumps([asdict(s) for s in ranked], allow_nan=False)
        db.execute("INSERT OR IGNORE INTO reserves VALUES (?, ?)", (day, payload))

    def seed_reserves(self, day, ranked):
        """Prime the latest existing session without modifying its saved picks."""
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT MAX(day) FROM sessions").fetchone()[0] != day:
                raise MarketError("Only the latest completed close can supply standby stocks.")
            self._store_reserves(db, day, ranked)

    def commit(self, session, previous, ranked=None, *, manual_exits=frozenset()):
        payload = json.dumps(asdict(session), allow_nan=False)
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT day, payload FROM sessions ORDER BY day DESC LIMIT 1").fetchone()
            latest = row[0] if row else None
            if latest == session.day:
                return Session.decode(row[1])
            if latest != (previous.day if previous else None) or (latest and latest > session.day):
                raise MarketError("The tracker was updated concurrently. Refresh again.")
            if session.corpus != self._corpus_on(db, session.day):
                raise MarketError("The capital contribution changed during the update. Refresh again.")
            if manual_exits != self._due_exits(db, session.day):
                raise MarketError("The manual exit queue changed during the update. Refresh again.")
            db.execute("INSERT INTO sessions VALUES (?, ?)", (session.day, payload))
            db.executemany("DELETE FROM manual_exits WHERE pick_key=?", ((p.key,) for p in session.exits))
            if ranked is not None:
                self._store_reserves(db, session.day, ranked)
            return session


def last_due(now):
    """The most recent weekday whose scheduled update time has passed."""
    local = now.astimezone(IST)
    day = local.date()
    if local.hour < UPDATE_HOUR:
        day -= timedelta(days=1)
    while day.weekday() >= 5:
        day -= timedelta(days=1)
    return day


def current_quotes(day, bars, members):
    if bars is None:
        raise MarketError(f"NSE has not published a cash-market file for {day}. Retry later.")
    current = bars.sort_values("series", ascending=False).drop_duplicates("symbol").set_index("symbol")
    quoted = current.index.intersection(members.index)
    quoted = quoted[(current.loc[quoted, "series"] == "EQ")
                    & (current.loc[quoted, "isin"] == members.loc[quoted, "isin"])]
    if len(quoted) < 0.9 * len(members):
        raise MarketError(f"Only {len(quoted)} of {len(members)} constituents have prices on {day}.")
    return current.to_dict("index"), len(quoted)


def record_session(day, ledger, previous, market, members, holidays, bars):
    current, quoted = current_quotes(day, bars, members)
    history = market.history(day, members.index, holidays)
    ranked = rank_setups(history, members)
    reward = ledger.multiple(datetime.combine(day, time(UPDATE_HOUR), IST))
    corpus = ledger.corpus_on(day.isoformat())
    balances = previous.balances if previous else initial_balances()
    previous_corpus = previous.corpus if previous else CORPUS
    reserve = previous.reserve if previous else 0
    if corpus != previous_corpus:
        top_up = (corpus - previous_corpus) // SLOTS
        reserve += top_up * balances.count(None)
        balances = [balance + top_up if balance is not None else None for balance in balances]
    # Prevent a former index constituent from entering as a new holding.
    reserves = [s for s in ledger.reserves(previous.day)
                if s.symbol in members.index and s.isin == members.at[s.symbol, "isin"]] if previous else []
    manual_exits = ledger.due_exits(day.isoformat())
    active, exits = advance(day, previous.active if previous else [], current, ranked,
                            reward, holidays, reserves=reserves, balances=balances,
                            ranked_on=previous.day if previous else None, manual_exits=manual_exits)
    if corpus == FUNDED_CORPUS:
        # A missing exit price leaves proceeds unknown, but spare cash is known.
        reserve += sum(balances[p.slot - 1] - p.cost for p in exits
                       if p.entry is not None and p.profit is None)
    session = Session(day.isoformat(), active, exits, len(members), quoted, len(ranked),
                      datetime.now(IST).isoformat(timespec="seconds"),
                      balances_after(balances, exits), corpus=corpus, reserve=reserve)
    return ledger.commit(session, previous, ranked, manual_exits=manual_exits)


def refresh(ledger, now=None):
    """Replay each missed session in order, stopping at any unpublished daily file."""
    end = last_due(now or datetime.now(IST))
    previous = ledger.latest()
    if previous and previous.day >= end.isoformat():
        return previous
    try:
        holidays = get_holidays()
        if previous:
            day = date.fromisoformat(previous.day) + timedelta(days=1)
        else:
            day = end
            while day.weekday() >= 5 or day in holidays:
                day -= timedelta(days=1)
        market = NSEMarket(ledger.root / "archive")
        members = None
        while day <= end:
            if day.weekday() < 5 and day not in holidays:
                bars = market.bars(day)
                if bars is None:
                    raise MarketError(f"NSE has not published a cash-market file for {day}. Retry later.")
                if members is None:
                    members = get_members()
                previous = record_session(day, ledger, previous, market, members, holidays, bars)
            day += timedelta(days=1)
        ledger.check(f"NSE holiday on {end}. Showing the previous close." if end in holidays else "")
        return previous
    except (MarketError, OSError, sqlite3.Error) as exc:
        ledger.check(str(exc))
        raise


def scheduled_update():
    try:
        session = refresh(Ledger())
        logger.info("Swing tracker through %s", session.day)
    except Exception:
        logger.exception("Swing update failed. Previous snapshots are preserved.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fund-500k", action="store_true",
                        help="Schedule the one-time contribution to reach ₹5 lakh")
    args = parser.parse_args()
    ledger = Ledger()
    try:
        if args.fund_500k:
            effective = ledger.schedule_contribution()
            print(f"₹2,50,000 contribution scheduled for the first completed NSE session on or after {effective} (IST).")
        else:
            print(json.dumps(refresh(ledger).summary(), indent=2))
    except MarketError as error:
        raise SystemExit(str(error)) from error
