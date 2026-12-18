"""NSE end-of-day prices, index members and trading holidays."""

import logging
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from io import BytesIO, StringIO
from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import BadZipFile, ZipFile
from zoneinfo import ZoneInfo

import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

INDEX_URL = "https://archives.nseindia.com/content/indices/ind_niftytotalmarket_list.csv"
CALENDAR_URL = "https://www.nseindia.in/api/holiday-master?type=trading"
UPSTOX_CALENDAR_URL = "https://api.upstox.com/v2/market/holidays"
ARCHIVE_URL = "https://archives.nseindia.com/content/cm/BhavCopy_NSE_CM_0_0_0_{:%Y%m%d}_F_0000.csv.zip"
logger = logging.getLogger(__name__)
# NSE holiday-master CM segment, retrieved 18 Dec 2026. Also covers catch-up
# across New Year, when the online feeds switch to the new calendar.
NSE_2026 = frozenset(date.fromisoformat(day) for day in (
    "2026-01-15", "2026-01-26", "2026-02-15", "2026-03-03", "2026-03-21",
    "2026-03-26", "2026-03-31", "2026-04-03", "2026-04-14", "2026-05-01",
    "2026-05-28", "2026-06-26", "2026-08-15", "2026-09-14", "2026-10-02",
    "2026-10-20", "2026-11-08", "2026-11-10", "2026-11-24", "2026-12-25",
))
HISTORY_DAYS = 320
FIELDS = {
    "TradDt": "date", "TckrSymb": "symbol", "SctySrs": "series", "ISIN": "isin",
    "OpnPric": "open", "HghPric": "high", "LwPric": "low", "ClsPric": "close",
    "PrvsClsgPric": "previous", "TtlTradgVol": "volume", "TtlTrfVal": "turnover",
}


class MarketError(Exception):
    """An incomplete or unavailable market input must never masquerade as a new close."""


def download(url, *, optional=False):
    retries = Retry(total=2, backoff_factor=0.5, status_forcelist=(429, 500, 502, 503, 504))
    try:
        with requests.Session() as session:
            session.mount("https://", HTTPAdapter(max_retries=retries))
            response = session.get(url, timeout=(5, 15))
            if optional and response.status_code == 404:
                return None
            response.raise_for_status()
            return response.content
    except requests.RequestException as exc:
        raise MarketError(f"NSE request failed for {url} ({type(exc).__name__}).") from exc


def get_members():
    try:
        data = pd.read_csv(StringIO(download(INDEX_URL).decode("utf-8-sig")))
        data = data.rename(columns={"Symbol": "symbol", "Industry": "industry",
                                    "Company Name": "name", "ISIN Code": "isin", "Series": "series"})
        members = data.set_index("symbol", verify_integrity=True)[["industry", "name", "isin", "series"]]
    except (ValueError, KeyError) as exc:
        raise MarketError("The NSE constituent file could not be read.") from exc
    # The published list can briefly exceed 750 during index changes.
    if not 730 <= len(members) <= 780 or members.isna().any().any():
        raise MarketError("NSE returned an incomplete Nifty Total Market list.")
    return members


def _calendar_dates(url):
    # A single short request per source keeps a blocked host from delaying the scan.
    response = requests.get(url, timeout=(4, 7))
    response.raise_for_status()
    payload = response.json()
    if url == CALENDAR_URL:
        return {datetime.strptime(row["tradingDate"], "%d-%b-%Y").date()
                for row in payload["CM"]}
    if payload["status"] != "success":
        raise ValueError("Upstox holiday feed unavailable")
    return {date.fromisoformat(row["date"]) for row in payload["data"]
            if row["holiday_type"] == "TRADING_HOLIDAY" and "NSE" in row["closed_exchanges"]}


def get_holidays():
    year = datetime.now(ZoneInfo("Asia/Kolkata")).year
    for source, url in (("NSE", CALENDAR_URL), ("Upstox", UPSTOX_CALENDAR_URL)):
        try:
            dates = _calendar_dates(url)
            # Both endpoints publish an annual list. A partial or stale list
            # could turn a market holiday into a missing-price error.
            quarters = {(day.month - 1) // 3 for day in dates if day.year == year}
            if len(quarters) != 4:
                raise ValueError("Incomplete trading calendar")
        except (requests.RequestException, KeyError, ValueError, TypeError) as exc:
            logger.warning("%s trading calendar unavailable (%s)", source, type(exc).__name__)
            continue
        if source == "Upstox":
            logger.warning("Using Upstox NSE trading holidays for %s", year)
        if year == 2027 and not any(day.year == 2026 for day in dates):
            dates.update(NSE_2026)
        return dates
    if year == 2026:
        logger.warning("Using the saved 2026 NSE trading calendar")
        return set(NSE_2026)
    raise MarketError(f"No verified NSE trading calendar available for {year}. Retry later.")


def read_bars(payload, day):
    try:
        with ZipFile(BytesIO(payload)) as archive:
            with archive.open(archive.namelist()[0]) as stream:
                data = pd.read_csv(stream, usecols=list(FIELDS)).rename(columns=FIELDS)
        if not data["date"].eq(day.isoformat()).all():
            raise MarketError(f"Unexpected trading date in the {day} NSE file.")
        data = data.loc[data.series.isin(["EQ", "BE", "BZ"])].copy()
        numeric = ["open", "high", "low", "close", "previous", "volume", "turnover"]
        data[numeric] = data[numeric].apply(pd.to_numeric, errors="coerce")
        valid = (data[numeric].gt(0).all(axis=1)
                 & data.high.ge(data[["open", "close"]].max(axis=1))
                 & data.low.le(data[["open", "close"]].min(axis=1)))
        data = data.loc[valid].drop_duplicates(["symbol", "series"])
        if len(data) < 1000:
            raise MarketError(f"Incomplete NSE price file for {day}.")
        return data
    except (BadZipFile, IndexError, KeyError, ValueError) as exc:
        raise MarketError(f"Invalid NSE price file for {day}.") from exc


class NSEMarket:
    def __init__(self, cache: Path):
        self.cache = cache
        self.cache.mkdir(parents=True, exist_ok=True)

    def bars(self, day):
        path = self.cache / f"{day:%Y%m%d}.zip"
        if path.exists():
            return read_bars(path.read_bytes(), day)
        payload = download(ARCHIVE_URL.format(day), optional=True)
        if payload is None:
            return None
        data = read_bars(payload, day)
        with NamedTemporaryFile(dir=self.cache, delete=False) as scratch:
            scratch.write(payload)
        Path(scratch.name).replace(path)
        return data

    def history(self, end, symbols, holidays, days=HISTORY_DAYS):
        """Use all published history, including special sessions on non-business days."""
        dates = [end - timedelta(days=i) for i in range(days - 1, -1, -1)]

        def load(day):
            # Special trading sessions can occur on a declared holiday or weekend.
            closed = self.cache / f"{day:%Y%m%d}.closed"
            if closed.exists():
                return None
            bars = self.bars(day)
            if bars is None:
                if day.weekday() >= 5 or day in holidays:
                    closed.touch()
                return None
            return bars.loc[bars.symbol.isin(symbols) & bars.series.eq("EQ")]

        with ThreadPoolExecutor(max_workers=5) as pool:
            frames = [frame for frame in pool.map(load, dates) if frame is not None]
        if len(frames) < 201 or frames[-1].empty or frames[-1].date.iloc[0] != end.isoformat():
            raise MarketError(f"Not enough NSE history through {end}.")
        return pd.concat(frames, ignore_index=True)
