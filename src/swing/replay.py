"""Compare the reward settings on past closes, isolated from the paper ledger."""

import argparse
import json
from collections import deque
from datetime import date, datetime, timedelta
from pathlib import Path
from tempfile import NamedTemporaryFile

import pandas as pd

from .engine import CORPUS, MULTIPLES, advance, balances_after, initial_balances, rank_setups
from .market import HISTORY_DAYS, MarketError, NSEMarket, get_holidays, get_members
from .tracker import DATA_DIR, IST, current_quotes, last_due


def simulate(start, end, market, members, holidays):
    """Reuse each day's ranking across three independent five-slot portfolios."""
    data = market.history(end, members.index, holidays, days=HISTORY_DAYS + (end - start).days)
    by_day = {date.fromisoformat(s): frame for s, frame in data.groupby("date")}
    window = deque(maxlen=201)
    positions = {multiple: [] for multiple in MULTIPLES}
    balances = {multiple: initial_balances() for multiple in MULTIPLES}
    reserves, ranked_on = [], None
    trades = []
    sessions = 0
    for offset in range((end - min(by_day)).days + 1):
        day = min(by_day) + timedelta(days=offset)
        if day in by_day:
            window.append(by_day[day])
        if day < start or day.weekday() >= 5 or day in holidays:
            continue
        if day not in by_day or len(window) < 201:
            raise MarketError(f"Insufficient NSE history on {day}.")
        quotes, _ = current_quotes(day, market.bars(day), members)
        ranked = rank_setups(pd.concat(window, ignore_index=True), members)
        sessions += 1
        for multiple in MULTIPLES:
            positions[multiple], exits = advance(
                day, positions[multiple], quotes, ranked, multiple, holidays,
                reserves=reserves, ranked_on=ranked_on, balances=balances[multiple])
            balances[multiple] = balances_after(balances[multiple], exits)
            for pick in exits:
                trades.append({
                    "R:R": f"1:{multiple}", "Stock": pick.setup.symbol, "Score": pick.setup.score,
                    "Selected": pick.picked, "Opened": pick.opened, "Exited": day.isoformat(),
                    "Entry ₹": pick.entry / 100 if pick.entry else None, "Stop ₹": pick.stop / 100,
                    "Target ₹": pick.target / 100, "Exit ₹": pick.mark / 100 if pick.mark else None,
                    "Outcome": pick.outcome, "Return %": pick.change, "Note": pick.note,
                    "Quantity": pick.quantity, "P/L ₹": pick.profit / 100 if pick.profit is not None else None,
                    "Entry fill": pick.fill, "Ranked on": pick.ranked_on or pick.picked,
                })
        reserves, ranked_on = ranked, day.isoformat()
    return {"corpus": CORPUS, "start": start.isoformat(), "end": end.isoformat(), "sessions": sessions,
            "universe_date": datetime.now(IST).date().isoformat(), "members": len(members),
            "trades": trades}


def summary(trades):
    rows = []
    for multiple in MULTIPLES:
        group = [t for t in trades if t["R:R"] == f"1:{multiple}"]
        returns = [t["Return %"] for t in group if t["Return %"] is not None]
        rows.append({
            "R:R": f"1:{multiple}", "Priced exits": len(returns),
            "Unpriced expiries": sum(t["Outcome"] == "Expired unpriced" for t in group),
            "Positive": sum(value > 0 for value in returns),
            "Targets": sum(t["Outcome"] == "Target" for t in group),
            "Stops": sum(t["Outcome"] == "Stop" for t in group),
            "Time exits": sum(t["Outcome"] == "Time exit" for t in group),
            "Mean return": f"{sum(returns) / len(returns):+.2f}%" if returns else "—",
        })
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", type=date.fromisoformat, required=True)
    parser.add_argument("--end", type=date.fromisoformat, required=True)
    args = parser.parse_args()
    if args.start > args.end or args.end > last_due(datetime.now(IST)):
        parser.error("Use a chronological date range ending on a completed trading day.")
    market = NSEMarket(DATA_DIR / "archive")
    report = simulate(args.start, args.end, market, get_members(), get_holidays())
    with NamedTemporaryFile(mode="w", dir=DATA_DIR, delete=False, encoding="utf-8") as scratch:
        json.dump(report, scratch, allow_nan=False)
    Path(scratch.name).replace(DATA_DIR / "replay.json")
    print(pd.DataFrame(summary(report["trades"])).to_string(index=False))
