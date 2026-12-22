"""Swing dashboard. Read paper snapshots and delegate updates to the existing tracker."""

from base64 import b64encode
from dataclasses import asdict
from datetime import date, datetime
import json
import logging
from pathlib import Path
import sqlite3
from tempfile import NamedTemporaryFile

from apscheduler.schedulers.background import BackgroundScheduler
import streamlit as st

from swing.engine import MAX_SESSIONS, MULTIPLES, SLOTS, advance, rank_setups
from swing.market import (ARCHIVE_URL, MarketError, NSEMarket, download, get_holidays,
                          get_members, read_bars)
from swing.replay import summary as replay_summary
from swing.tracker import IST, UPDATE_HOUR, Ledger, last_due, refresh, scheduled_update

ASSETS = Path(__file__).with_name("dashboard")
component = st.components.v2.component(
    "swing_dashboard", html='<div id="screenipy"></div>',
    css=(ASSETS / "dashboard.css").read_text(encoding="utf-8"),
    js=(ASSETS / "dashboard.js").read_text(encoding="utf-8"),
)


@st.cache_resource
def start_tracker():
    """A single scheduler serves all tabs and browser sessions in this process."""
    scheduler = BackgroundScheduler(timezone=IST)
    scheduler.add_job(scheduled_update, "cron", day_of_week="mon-fri", hour=UPDATE_HOUR,
                      minute=0, id="swing-close", misfire_grace_time=6 * 3600, coalesce=True)
    now = datetime.now(IST)
    latest = Ledger().latest()
    if now.weekday() < 5 and (not latest or latest.day < last_due(now).isoformat()):
        scheduler.add_job(scheduled_update, "date", id="swing-catch-up")
    scheduler.start()
    return scheduler


def position(pick, day):
    """Use paise for all money and preserve missing prices as nulls."""
    return dict(day=day, symbol=pick.setup.symbol, status=pick.status, slot=pick.slot,
                entry=pick.entry, last=pick.mark, reference=pick.setup.reference,
                quantity=pick.quantity, cost=pick.cost, capital=pick.capital, total=pick.profit,
                fill=pick.fill, ranked=pick.ranked_on or pick.picked,
                pnl=pick.mark - pick.entry if pick.change is not None else None,
                change=pick.change, stop=pick.stop, target=pick.target, multiple=pick.multiple,
                score=pick.setup.score, picked=pick.picked, opened=pick.opened,
                deadline=pick.deadline, note=pick.note, sessions=pick.sessions)


@st.cache_data(max_entries=12, show_spinner=False)
def closing_prices(archive, day, securities):
    """Use only the validated, local exchange archives through this snapshot."""
    files = sorted(path for path in archive.glob("????????.zip")
                   if path.stem <= day.replace("-", ""))[-20:]
    result = {symbol: [] for symbol, _ in securities}
    for path in files:
        session = datetime.strptime(path.stem, "%Y%m%d").date()
        try:
            bars = read_bars(path.read_bytes(), session)
        except (MarketError, OSError):
            continue
        for symbol, isin in securities:
            rows = bars[(bars.symbol == symbol) & (bars["isin"] == isin)]
            if not rows.empty:
                price = rows.sort_values("series").iloc[-1].close
                result[symbol].append([session.isoformat(), round(price * 100)])
    return result


def check_close(latest):
    """If already caught up, recheck the official file without replaying a trade."""
    day = date.fromisoformat(latest.day)
    bars = read_bars(download(ARCHIVE_URL.format(day)), day)
    for p in latest.active:
        if p.note or p.outcome:
            continue
        rows = bars[(bars.symbol == p.setup.symbol) & (bars["isin"] == p.setup.isin)]
        if rows.empty or round(rows.sort_values("series").iloc[-1].close * 100) != (p.mark or p.basis):
            raise MarketError(f"NSE close differs for {p.setup.symbol}. Saved levels retained.")


def weekly_scan(ledger, latest):
    """Rank a fresh shortlist independently of current holdings."""
    day = date.fromisoformat(latest.day)
    members = get_members()
    holidays = get_holidays()
    history = NSEMarket(ledger.root / "archive").history(day, members.index, holidays)
    ranked = rank_setups(history, members)
    # Preview the plans for an empty portfolio using the tracker’s selection rules.
    multiple = ledger.multiple()
    shortlist, _ = advance(day, [], {}, ranked, multiple, holidays)
    report = {"day": latest.day, "count": len(ranked), "members": len(members),
              "scanned_at": datetime.now(IST).isoformat(), "multiple": multiple,
              "rows": [dict(asdict(p.setup), stop=p.stop, target=p.target, deadline=p.deadline)
                       for p in shortlist]}
    # Never mix a manual shortlist with the immutable positions ledger.
    with NamedTemporaryFile(mode="w", dir=ledger.root, delete=False, encoding="utf-8") as temp:
        json.dump(report, temp, allow_nan=False)
    Path(temp.name).replace(ledger.root / "last_scan.json")
    return report


def handle_action():
    action = st.session_state["swing_board"].get("action") or {}
    kind = action.get("type")
    feedback = {"type": kind, "id": action.get("id")}
    try:
        ledger = Ledger()
        if kind == "reward":
            if action.get("value") not in MULTIPLES:
                raise ValueError("Invalid risk setting.")
            ledger.set_multiple(action["value"])
            feedback["message"] = f"New picks will use 1:{action['value']}. Current targets stay fixed."
        elif kind in ("queue-exit", "cancel-exit"):
            pick_key = action.get("value")
            if not isinstance(pick_key, str):
                raise MarketError("Select an open paper position first.")
            if kind == "queue-exit":
                symbol, eligible = ledger.queue_exit(pick_key)
                earliest = date.fromisoformat(eligible).strftime("%d %b %Y")
                feedback["message"] = f"{symbol} queued for the first verified NSE close from {earliest}."
            else:
                ledger.cancel_exit(pick_key)
                feedback["message"] = "Pending paper exit cancelled."
        elif kind in ("prices", "scan"):
            before = ledger.latest()
            latest = refresh(ledger)
            unchanged = before and before.day == latest.day
            if kind == "scan":
                weekly_scan(ledger, latest)
            else:
                if unchanged:
                    check_close(latest)
                verb = "Verified" if unchanged else "Updated"
                feedback["message"] = f"{verb} NSE closing prices for {date.fromisoformat(latest.day):%d %b %Y}."
        else:
            return
    except (OSError, MarketError, ValueError, sqlite3.Error) as exc:
        logging.warning("Dashboard action failed: %s", exc)
        feedback["error"] = str(exc) if isinstance(exc, MarketError) else "Update failed. Please try again."
    st.session_state["feedback"] = feedback


@st.cache_data(show_spinner=False, max_entries=3)
def read_study(path, modified):
    study = json.loads(path.read_text(encoding="utf-8"))
    study["summary"] = replay_summary(study["trades"])
    return study


def dashboard_data(ledger):
    history = ledger.history()
    check = ledger.last_check()
    # A timed fragment rerun can replace the callback render before it reaches the browser.
    data = dict(page="weekly", feedback=st.session_state.get("feedback"),
                multiple=ledger.multiple(), multiples=MULTIPLES, slots=SLOTS,
                maxSessions=MAX_SESSIONS, warning=check[1] if check else "")
    if not history:
        return data

    last = history[0]
    if last.day < last_due(datetime.now(IST)).isoformat() and not data["warning"]:
        data["warning"] = "Update pending. Showing the most recent completed session."
    pending_exits = ledger.pending_exits()
    data.update(day=last.day, account=last.account, balances=last.balances,
                accounts={s.day: s.account for s in history},
                updated=datetime.fromisoformat(last.updated).strftime("%I:%M %p").lstrip("0"),
                members=last.members, quoted=last.quoted, qualified=last.qualified,
                active=[dict(position(p, last.day), setup=asdict(p.setup),
                             key=p.key, pending_exit=pending_exits.get(p.key)) for p in last.active],
                exits=[position(p, last.day) for p in last.exits],
                log=[position(p, s.day) for s in history for p in s.exits + s.active])
    securities = tuple((p.setup.symbol, p.setup.isin) for p in last.active)
    data["prices"] = closing_prices(ledger.root / "archive", last.day, securities) if securities else {}
    scan_path = ledger.root / "last_scan.json"
    if scan_path.exists():
        try:
            data["scan"] = json.loads(scan_path.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            logging.warning("Previous shortlist unavailable.")
    path = ledger.root / "replay.json"
    if path.exists():
        try:
            data["study"] = read_study(path, path.stat().st_mtime_ns)
        except (OSError, KeyError, ValueError, TypeError):
            logging.warning("Historical test unavailable.")
    return data


@st.fragment(run_every="60s")
def tracker_view():
    component(key="swing_board", data=dashboard_data(Ledger()), on_action_change=handle_action)


def render(page="weekly"):
    font = b64encode((ASSETS / "inter-latin.woff2").read_bytes()).decode()
    st.html(f"<style>@font-face{{font-family:SwingInter;font-weight:100 900;font-display:swap;"
            f"src:url(data:font/woff2;base64,{font}) format('woff2')}}"
            + (ASSETS / "shell.css").read_text() + "</style>")
    start_tracker()
    if page == "weekly":
        tracker_view()
    else:
        component(key="tools_nav", data={"page": page})
