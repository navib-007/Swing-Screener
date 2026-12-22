"""Long-only ranking and daily bar simulation. All trade prices are integer paise."""

from collections import Counter
from dataclasses import dataclass, replace
from datetime import date, timedelta

import numpy as np
import pandas as pd

from classes.ScreenipyTA import ScreenerTA

SLOTS = 5
CORPUS = 250_000 * 100  # paise
INITIAL_SLOT = CORPUS // SLOTS
MULTIPLES = (3, 5, 10)
MAX_DAYS = 21
MAX_SESSIONS = 15
MIN_TURNOVER = 100_000_000  # ₹10 crore
MAX_REFERENCE_GAP = 0.03


@dataclass(frozen=True)
class Setup:
    symbol: str
    name: str
    industry: str
    isin: str
    score: float
    reference: int
    risk: int
    atr: float
    swing_low: float
    rsi: float
    volume_ratio: float
    momentum: float
    distance_high: float
    sma50: float
    sma200: float
    turnover_cr: float
    base_range: float


def rank_setups(history, members):
    """Rank complete EQ series as of the last close, using only trailing data."""
    symbols = members.index[members.series.eq("EQ")]
    history = history.loc[history.symbol.isin(symbols)]
    dates = sorted(history.date.unique())[-201:]
    if len(dates) < 201:
        return []

    def matrix(field):
        return history.pivot(index="date", columns="symbol", values=field).reindex(dates)

    closes = matrix("close")
    highs = matrix("high")
    lows = matrix("low")
    volume = matrix("volume")
    last = closes.iloc[-1]
    eligible = members.loc[closes.columns]
    same_security = matrix("isin").eq(eligible["isin"], axis=1).all()
    # Raw exchange bars can span splits or other capital actions.
    reference_gap = matrix("previous").iloc[1:].div(closes.shift().iloc[1:]).sub(1).abs()
    clean = closes.notna().all() & same_security & reference_gap.le(MAX_REFERENCE_GAP).all()
    sma20 = closes.tail(20).mean()
    sma50 = closes.tail(50).mean()
    sma200 = closes.tail(200).mean()
    returns = last.div(closes.iloc[-21]).sub(1)
    turnover = matrix("turnover").tail(20).mean()
    relative_volume = volume.iloc[-1] / volume.iloc[-21:-1].mean()
    high_gap = last.div(highs.iloc[-21:-1].max()).sub(1)
    base_range = highs.iloc[-11:-1].max() / lows.iloc[-11:-1].min() - 1
    swing_low = lows.tail(5).min()
    true_ranges = np.maximum(highs.values[1:], closes.values[:-1]) - np.minimum(
        lows.values[1:], closes.values[:-1]
    )
    # Compute both risk distances from integer paise. Round up only once so
    # binary floating-point noise cannot add a paisa to an exact distance.
    tr_sum = pd.Series(np.rint(true_ranges[-14:] * 100).sum(axis=0), index=closes.columns)
    atr = tr_sum / (14 * 100)
    low_distance = ((last - swing_low) * 100).round()
    risk_paise = np.ceil(np.maximum(1.5 * tr_sum / 14, low_distance + tr_sum / 140))
    liquid = clean & last.ge(100) & turnover.ge(MIN_TURNOVER)
    candidates = liquid & (
        last.gt(sma20) & last.gt(sma50) & sma20.gt(closes.iloc[-25:-5].mean())
        & returns.gt(0) & high_gap.between(-0.05, 0.03)
        & risk_paise.gt(0) & risk_paise.le(7 * last)
    )
    # The two percentiles use the full liquid comparison group before trend filters.
    score = (
        35 * returns.where(liquid).rank(pct=True)
        + 25 * relative_volume.where(liquid).rank(pct=True)
        + 20 * (1 - high_gap.abs() / 0.05).clip(0, 1)
        + 10 * (sma50 > sma200)
        + 10 * (1 - base_range / 0.15).clip(0, 1)
    )
    setups = []
    for symbol in closes.columns[candidates]:
        rsi = np.asarray(ScreenerTA.RSI(closes[symbol], timeperiod=14))[-1]
        if not 50 <= rsi <= 65:
            continue
        member = eligible.loc[symbol]
        setups.append(Setup(
            symbol=symbol, name=member["name"], industry=member.industry, isin=member["isin"],
            score=round(float(score[symbol]), 2),
            reference=round(last[symbol] * 100), risk=int(risk_paise[symbol]),
            atr=round(atr[symbol], 2), swing_low=swing_low[symbol],
            rsi=round(rsi, 1), volume_ratio=round(relative_volume[symbol], 2),
            momentum=round(returns[symbol] * 100, 2), distance_high=round(high_gap[symbol] * 100, 2),
            sma50=round(sma50[symbol], 2), sma200=round(sma200[symbol], 2),
            turnover_cr=round(turnover[symbol] / 10_000_000, 1),
            base_range=round(base_range[symbol] * 100, 2),
        ))
    return sorted(setups, key=lambda setup: (-setup.score, setup.symbol))


def cutoff(picked, holidays):
    day = picked + timedelta(days=MAX_DAYS)
    while day.weekday() >= 5 or day in holidays:
        day -= timedelta(days=1)
    return day


@dataclass(frozen=True)
class Pick:
    setup: Setup
    slot: int
    picked: str
    deadline: str
    multiple: int
    entry: int | None = None
    opened: str | None = None
    mark: int | None = None
    sessions: int = 0
    outcome: str = ""
    note: str = ""
    price_review: bool = False
    capital: int = INITIAL_SLOT  # slot cash immediately before entry
    ranked_on: str | None = None  # previous ranking for an exit-day close fill

    @property
    def quantity(self):
        return self.capital // self.entry if self.entry else 0

    @property
    def cost(self):
        return self.quantity * (self.entry or 0)

    @property
    def profit(self):
        if not self.quantity or self.mark is None:
            return None
        return self.quantity * (self.mark - self.entry)

    @property
    def fill(self):
        if self.entry is None:
            return None
        return "Close" if self.ranked_on else "Open"

    @property
    def key(self):
        return f"{self.picked}/{self.setup.symbol}"

    @property
    def basis(self):
        return self.entry or self.setup.reference

    @property
    def stop(self):
        return self.basis - self.setup.risk

    @property
    def target(self):
        return self.basis + self.multiple * self.setup.risk

    @property
    def change(self):
        if self.entry and self.mark:
            return 100 * (self.mark / self.entry - 1)
        return None

    @property
    def status(self):
        if self.outcome:
            return self.outcome
        if self.note:
            return "Check price"
        return "Open" if self.entry else "Next open"

    @classmethod
    def from_record(cls, record):
        return cls(**{**record, "setup": Setup(**record["setup"])})


def evaluate(pick, day, bar, holidays):
    """Mark one prior plan. Opening gaps precede intraday highs and lows."""
    last_day = min(date.fromisoformat(pick.deadline), cutoff(date.fromisoformat(pick.picked), holidays))
    due = day >= last_day or pick.sessions + 1 >= MAX_SESSIONS
    pick = replace(pick, deadline=last_day.isoformat(), sessions=pick.sessions + 1)
    previous_close = pick.mark if pick.entry is not None else pick.setup.reference
    if bar is not None and previous_close is not None:
        changed = (bar["isin"] != pick.setup.isin or
                   abs(round(bar["previous"] * 100) - previous_close) > previous_close * MAX_REFERENCE_GAP)
        if changed:
            pick = replace(pick, price_review=True)
    if pick.price_review or bar is None or bar["isin"] != pick.setup.isin or day > last_day:
        note = ("ISIN or reference price changed. Check NSE corporate actions before comparing levels."
                if pick.price_review else "Price unavailable. Check NSE prices.")
        return replace(pick, mark=None, note=note,
                       outcome="Expired unpriced" if due else "")
    opened, high, low, closed = (round(bar[k] * 100) for k in ("open", "high", "low", "close"))
    if pick.entry is None:
        if opened > pick.capital:
            return replace(pick, outcome="No entry", note="One share exceeds available slot cash.")
        if opened <= pick.setup.risk:
            return replace(pick, outcome="No entry", note="Opening price below risk distance.")
        pick = replace(pick, entry=opened, opened=day.isoformat())
    pick = replace(pick, mark=closed, note="")
    if opened <= pick.stop:
        return replace(pick, mark=opened, outcome="Stop", note="Gap at open")
    if opened >= pick.target:
        return replace(pick, mark=opened, outcome="Target", note="Gap at open")
    if low <= pick.stop:
        note = "Both touched. Stop counted first." if high >= pick.target else ""
        return replace(pick, mark=pick.stop, outcome="Stop", note=note)
    if high >= pick.target:
        return replace(pick, mark=pick.target, outcome="Target")
    if due:
        return replace(pick, outcome="Time exit")
    return pick


def initial_balances():
    return [INITIAL_SLOT] * SLOTS


def balances_after(balances, exits):
    """Slot capital at cost. Realize a gain or loss only once, on exit."""
    result = list(balances)
    for pick in exits:
        if pick.entry is not None:
            # Never recycle proceeds from an unpriced sale.
            slot = pick.slot - 1
            result[slot] = result[slot] + pick.profit if pick.profit is not None else None
    return result


def portfolio(active, balances, corpus=None, reserve=0):
    """Reconcile current holdings to contributed capital in integer paise."""
    corpus = CORPUS if corpus is None else corpus
    invested = sum(p.cost for p in active)
    priced = all(p.profit is not None for p in active if p.entry is not None)
    unrealized = sum(p.profit or 0 for p in active) if priced else None
    cash = sum(v for v in balances if v is not None) - invested + reserve
    realized = sum(balances) + reserve - corpus if None not in balances else None
    total = realized + unrealized if None not in (realized, unrealized) else None
    return dict(corpus=corpus, reserve=reserve, invested=invested, cash=cash, realized=realized,
                unrealized=unrealized, total=total, value=corpus + total if total is not None else None,
                return_pct=100 * total / corpus if total is not None else None,
                blocked=[i for i, v in enumerate(balances, 1) if v is None])


def _replacement_price(setup, bar):
    if not bar or bar["series"] != "EQ" or bar["isin"] != setup.isin:
        return None
    # No fill across a discontinuity or at a price that breaches the risk limit.
    previous = round(bar["previous"] * 100)
    if abs(previous - setup.reference) > setup.reference * MAX_REFERENCE_GAP:
        return None
    close = round(bar["close"] * 100)
    return close if setup.risk * 100 <= 7 * close else None


def advance(day, previous, bars, ranked, multiple, holidays, *,
            reserves=(), ranked_on=None, balances=None, manual_exits=()):
    """Mark old holdings first. Only earlier signals can fill at this close."""
    if multiple not in MULTIPLES:
        raise ValueError("Choose a reward multiple of 3, 5 or 10.")
    active, exits = [], []
    blocked = {p.setup.symbol for p in previous}
    for pick in previous:
        marked = evaluate(pick, day, bars.get(pick.setup.symbol), holidays)
        # Stops and targets can fill earlier in the session. A manual exit uses the verified close.
        if pick.key in manual_exits and pick.quantity and not marked.outcome and marked.mark is not None:
            marked = replace(marked, outcome="Manual exit", note="At the NSE close")
        (exits if marked.outcome else active).append(marked)

    funds = balances_after(balances if balances is not None else initial_balances(), exits)
    sectors = Counter(p.setup.industry for p in active)
    vacant = sorted(slot for slot in set(range(1, SLOTS + 1)) - {p.slot for p in active}
                    if funds[slot - 1])
    closed_slots = {p.slot for p in exits if p.outcome in ("Stop", "Target", "Time exit", "Manual exit")}
    today = day.isoformat()
    deadline = cutoff(day, holidays).isoformat()

    def fill(candidates, same_day):
        for setup in candidates:
            if not vacant:
                break
            if setup.symbol in blocked or sectors[setup.industry] >= 2:
                continue
            price = _replacement_price(setup, bars.get(setup.symbol)) if same_day else setup.reference
            if not price:
                continue
            slot = next((i for i in vacant if (not same_day or i in closed_slots)
                         and funds[i - 1] >= price), None)
            if slot is None:
                continue
            new = Pick(setup, slot, today, deadline, multiple, capital=funds[slot - 1])
            if same_day:
                # The day's high/low occurred before the close entry. Never use
                # those prices to stop out the new position retroactively.
                new = replace(new, entry=price, opened=today, mark=price, ranked_on=ranked_on)
            active.append(new)
            vacant.remove(slot)
            blocked.add(setup.symbol)
            sectors[setup.industry] += 1

    if closed_slots and ranked_on and ranked_on < today:
        fill(reserves, True)
    # Signals using this session's closing data can enter at the next open only.
    fill(ranked, False)
    return sorted(active, key=lambda p: p.slot), exits
