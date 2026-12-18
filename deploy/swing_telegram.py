#!/usr/bin/python3
"""Private Telegram close reports for the Oracle swing-screener container."""
import argparse
import fcntl
import getpass
import http.client
import json
import os
import re
import secrets
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")
STATE = Path("/var/lib/swing-telegram")
PROGRAM = Path("/usr/local/sbin/swing-telegram")
UNITS = Path("/etc/systemd/system")

SERVICE = """[Unit]
Description=Send the Swing Screener paper trading report
Wants=docker.service
After=docker.service network-online.target
Wants=network-online.target

[Service]
Type=oneshot
ExecStart=/usr/bin/python3 -I /usr/local/sbin/swing-telegram send
UMask=0077
NoNewPrivileges=true
PrivateTmp=true
ProtectHome=true
ProtectSystem=strict
ReadWritePaths=/var/lib/swing-telegram
"""
TIMER = """[Unit]
Description=Check for a new NSE close after the swing tracker runs

[Timer]
OnCalendar=Mon..Fri *-*-* 18:10,45:00 Asia/Kolkata
Persistent=true
AccuracySec=1s

[Install]
WantedBy=timers.target
"""

# Run inside the existing container. Use its accounting and a read-only connection.
READ = """
import json, sqlite3
from swing.tracker import DATA_DIR, Session
uri = (DATA_DIR / 'tracker.sqlite3').resolve().as_uri() + '?mode=ro'
with sqlite3.connect(uri, uri=True, timeout=10) as db:
    db.execute('BEGIN')
    rows = db.execute('SELECT payload FROM sessions ORDER BY day DESC LIMIT 2')
    sessions = [Session.decode(row[0]).summary() for row in rows]
    check = db.execute('SELECT message FROM checks WHERE id=1').fetchone()
print(json.dumps([sessions, check[0] if check else '']))
"""


def snapshot():
    result = subprocess.run(
        ["docker", "exec", "swing-screener", "python", "-c", READ],
        capture_output=True, text=True, check=True, timeout=40)
    return json.loads(result.stdout)


def money(amount, signed=False):
    if amount is None:
        return "unavailable"
    sign = "-" if amount < 0 else "+" if signed and amount > 0 else ""
    return f"{sign}₹{abs(amount):,.2f}"


def report(sessions):
    latest = sessions[0]
    day = latest["date"]
    account = latest["portfolio"]
    total = account["total_inr"]
    before = sessions[1]["portfolio"]["total_inr"] if len(sessions) > 1 else None
    daily = total - before if None not in (total, before) else None
    lines = [f"Swing Screener • Paper portfolio • {day}",
             f"Value {money(account['value_inr'])}",
             f"Day P/L {money(daily, True)}   Overall P/L {money(total, True)}",
             f"Realized {money(account['realized_inr'], True)}   Open {money(account['unrealized_inr'], True)}",
             "", f"Active picks ({len(latest['active'])}/5)"]
    for pick in latest["active"]:
        label = pick["status"]
        if pick["opened"] == day and label == "Open":
            label = "New entry"
        elif pick["selected"] == day and label == "Next open":
            label = "New • next open"
        lines.append(f"{pick['symbol']} • {label} • P/L {money(pick['pnl_inr'], True)}")
        if pick["note"]:
            lines.append(pick["note"])
            continue
        basis = "Entry" if pick["opened"] else "Reference"
        lines.append(f"{basis} {money(pick['entry_or_reference'])} · Stop {money(pick['stop'])}"
                     f" · Target {money(pick['target'])} · 1:{pick['reward']}")
        close = f"Close {money(pick['mark_or_exit'])} · " if pick["opened"] else ""
        lines.append(f"{close}Deadline {pick['deadline']}")
    lines.extend(["", "Session exits"])
    for pick in latest["exits"]:
        lines.append(f"{pick['symbol']} • {pick['status']} • {money(pick['mark_or_exit'])}"
                     f" • P/L {money(pick['pnl_inr'], True)}")
    if not latest["exits"]:
        lines.append("None")
    return "\n".join(lines)


def api(token, method, **params):
    # Never print the token-bearing request path or Telegram response body.
    conn = http.client.HTTPSConnection("api.telegram.org", timeout=20)
    try:
        conn.request("POST", f"/bot{token}/{method}", json.dumps(params),
                     {"Content-Type": "application/json"})
        response = conn.getresponse()
        if response.status != 200:
            raise SystemExit(f"Telegram {method} failed (HTTP {response.status}). "
                             "Check the token, bot permissions and connection.")
        data = json.loads(response.read())
        if not data.get("ok"):
            raise SystemExit(f"Telegram rejected {method}.")
        return data["result"]
    except (OSError, http.client.HTTPException, ValueError, KeyError):
        raise SystemExit(f"Telegram {method} failed. Check network access to api.telegram.org.") from None
    finally:
        conn.close()


def send(config, text):
    api(config["token"], "sendMessage", chat_id=config["chat"], text=text, protect_content=True)


def pair():
    if not sys.stdin.isatty():
        raise SystemExit("Run install in an interactive SSH terminal.")
    token = getpass.getpass("Paste your BotFather token (hidden) and press Enter: ").strip()
    if not re.fullmatch(r"[0-9]+:[A-Za-z0-9_-]+", token):
        raise SystemExit("Invalid token format. Copy just the token from BotFather.")
    name = api(token, "getMe")["username"]
    if api(token, "getWebhookInfo").get("url"):
        raise SystemExit("This bot already has a webhook. Create a dedicated bot.")
    challenge = "/start " + secrets.token_hex(8)
    print(f"Open https://t.me/{name} in Telegram. Tap Start, then send this exact message privately:")
    print(challenge)
    input("After sending it, press Enter here: ")
    updates = api(token, "getUpdates", timeout=4, allowed_updates=["message"])
    chats = set()
    for update in updates:
        msg = update.get("message", {})
        chat = msg.get("chat", {})
        if (msg.get("text") == challenge and chat.get("type") == "private"
                and chat.get("id") == msg.get("from", {}).get("id")):
            chats.add(chat["id"])
    if len(chats) != 1:
        raise SystemExit("Could not verify one private chat. Rerun install and send the new /start message.")
    config = {"token": token, "chat": chats.pop()}
    pin = f"{secrets.randbelow(1000000):06d}"
    send(config, f"Swing Screener pairing code {pin}. Enter it only in your own Oracle terminal.")
    if input("Enter the six-digit Telegram code to enable paper portfolio reports: ").strip() != pin:
        raise SystemExit("Code did not match. No configuration changed.")
    return config


def write_file(path, content, mode=0o600):
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as tmp:
        tmp.write(content)
        os.fchmod(tmp.fileno(), mode)
    os.replace(tmp.name, path)


def install():
    sessions, _ = snapshot()
    if not sessions:
        raise SystemExit("No saved portfolio. Run the tracker first.")
    config = pair()
    STATE.mkdir(mode=0o700, exist_ok=True)
    STATE.chmod(0o700)
    write_file(STATE / "config.json", json.dumps(config))
    write_file(PROGRAM, Path(__file__).read_text(), 0o700)
    write_file(UNITS / "swing-telegram.service", SERVICE, 0o644)
    write_file(UNITS / "swing-telegram.timer", TIMER, 0o644)
    for args in (["daemon-reload"], ["enable", "--now", "swing-telegram.timer"]):
        subprocess.run(["systemctl", *args], check=True)
    print("Private chat verified. Weekday checks enabled at 6:10 and 6:45 PM IST.")
    print("To send a sample of your saved portfolio, run sudo swing-telegram test")


def scheduled(config, now):
    if now.weekday() >= 5 or (now.hour, now.minute) < (18, 10):
        return
    day = now.date().isoformat()
    marker = STATE / "sent"
    previous = marker.read_text() if marker.exists() else ""
    if previous == day:
        print("Already sent today's report.")
        return
    try:
        sessions, message = snapshot()
    except (OSError, subprocess.SubprocessError, ValueError):
        sessions, message = [], ""
    if sessions and sessions[0]["date"] == day:
        key, text = day, report(sessions)
    elif message.startswith(f"NSE holiday on {day}."):
        print("NSE holiday. Skipping the report.")
        return
    elif (now.hour, now.minute) < (18, 45):
        print("Waiting for the 6:35 PM tracker retry.")
        return
    else:
        key = day + "-pending"
        last = sessions[0]["date"] if sessions else "unavailable"
        text = (f"Swing Screener • {day}\nNo confirmed close for today. "
                f"Last saved session: {last}. Check the Oracle tracker.")
    if previous != key:
        send(config, text)
        write_file(marker, key)
        print(f"Telegram accepted {key}.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("install", "send", "test"))
    cmd = parser.parse_args().command
    if os.geteuid() != 0:
        raise SystemExit("Use sudo to run this command.")
    os.umask(0o077)
    if cmd == "install":
        install()
        return
    config = json.loads((STATE / "config.json").read_text())
    if cmd == "test":
        sessions, _ = snapshot()
        if not sessions:
            raise SystemExit("No saved session to send.")
        send(config, "TEST • Latest saved close\n" + report(sessions))
        print("Test report accepted by Telegram.")
        return
    with (STATE / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        scheduled(config, datetime.now(IST))


if __name__ == "__main__":
    try:
        main()
    except (OSError, subprocess.SubprocessError, ValueError, KeyError) as exc:
        raise SystemExit(f"{type(exc).__name__}. Check Docker, swing-screener and systemd.") from None
