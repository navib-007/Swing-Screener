"""Official NSE end-of-day inputs for the swing tracker."""

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from io import BytesIO, StringIO
from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import BadZipFile, ZipFile

import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

INDEX_URL = "https://nsearchives.nseindia.com/content/indices/ind_niftytotalmarket_list.csv"
CALENDAR_URL = "https://www.nseindia.com/api/holiday-master?type=trading"
ARCHIVE_URL = "https://nsearchives.nseindia.com/content/cm/BhavCopy_NSE_CM_0_0_0_{:%Y%m%d}_F_0000.csv.zip"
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


def get_holidays():
    try:
        entries = json.loads(download(CALENDAR_URL))["CM"]
        return {datetime.strptime(row["tradingDate"], "%d-%b-%Y").date() for row in entries}
    except (KeyError, ValueError, TypeError) as exc:
        raise MarketError("The NSE trading calendar could not be read.") from exc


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
