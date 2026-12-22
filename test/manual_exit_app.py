"""Run the dashboard with fixed NSE quotes for the browser check."""
from datetime import datetime, timedelta
from unittest.mock import Mock, patch

import pandas as pd

from swing.tracker import IST, Ledger, Session, record_session
from test_swing import FRIDAY, MONDAY, plan, quote, setup
from ui import swing
from dataclasses import replace


class ExampleLedger(Ledger):
    def queue_exit(self, pick_key, now=None):
        return super().queue_exit(pick_key, datetime(2026, 4, 13, 14, tzinfo=IST))


def completed_close(ledger):
    previous = ledger.latest()
    if previous.day >= MONDAY.isoformat():
        return previous
    members = pd.DataFrame({"isin": ["INAAA", "INBBB"]}, index=["AAA", "BBB"])
    bars = pd.DataFrame([quote(high=104, close=103), quote("BBB")])
    with patch("swing.tracker.rank_setups", return_value=[setup("BBB")]):
        return record_session(MONDAY, ledger, previous, Mock(), members, set(), bars)


def example_closes(archive, day, securities):
    return {symbol: [((FRIDAY - timedelta(days=19-i)).isoformat(), 8100+100*i) for i in range(20)]
            for symbol, _ in securities}


ledger = ExampleLedger()
if not ledger.latest():
    held = replace(plan(), entry=9800, mark=10000, opened=FRIDAY.isoformat(), sessions=1)
    ledger.commit(Session(FRIDAY.isoformat(), [held], [], 2, 2, 2, "2026-04-10T18:00:00+05:30"), None)
    ledger.seed_reserves(FRIDAY.isoformat(), [setup("BBB")])

swing.Ledger = ExampleLedger
swing.start_tracker = lambda: None
swing.refresh = completed_close
swing.closing_prices = example_closes
swing.render()
