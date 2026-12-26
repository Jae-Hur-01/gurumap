"""Build the delayed Arena price feed from Finazon's daily US bars."""
import json
import math
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

SYMBOLS = ("NVDA", "TSLA", "SOXL", "AAPL", "MSFT", "AMZN",
           "GOOGL", "KO", "BAC", "AXP", "AMD", "VOO")
ENDPOINT = "https://api.finazon.io/v2.1/finazon/us_stocks_essential/time_series"
EASTERN = ZoneInfo("America/New_York")
HISTORY_DAYS = 450


def fetch_bars(symbol, key, now):
    params = urlencode({
        "ticker": symbol, "interval": "1d", "page_size": 500,
        "start_at": int((now - timedelta(days=HISTORY_DAYS + 7)).timestamp()),
        "prepost": "false", "adjust": "splits",
    })
    request = Request(f"{ENDPOINT}?{params}", headers={"Authorization": f"apikey {key}"})
    try:
        with urlopen(request, timeout=30) as response:
            return json.load(response)["data"]
    except HTTPError as error:
        raise ValueError(f"Finazon request for {symbol} returned HTTP {error.code}") from None
    except (URLError, TimeoutError, KeyError, ValueError):
        raise ValueError(f"Invalid or unavailable Finazon response for {symbol}") from None


def session_date(timestamp):
    utc = datetime.fromtimestamp(timestamp, timezone.utc)
    # Vendors may label daily bars with a UTC date or an Eastern opening time.
    if (utc.hour, utc.minute, utc.second) == (0, 0, 0):
        return utc.date().isoformat()
    return utc.astimezone(EASTERN).date().isoformat()


def build_feed(bars, dates):
    series = {}
    expected = set(dates)
    for symbol in SYMBOLS:
        closes = {}
        for bar in bars[symbol]:
            day = session_date(bar["t"])
            if day not in expected:
                continue
            price = bar["c"]
            if (day in closes or isinstance(price, bool) or not isinstance(price, (int, float))
                    or not math.isfinite(price) or price <= 0):
                raise ValueError(f"Invalid close for {symbol} on {day}")
            closes[day] = price
        series[symbol] = closes

    # Data can start after our requested window. Once all tickers overlap,
    # any missing session fails the refresh. The last good file stays in place.
    first_common = max(min(prices, default="9999") for prices in series.values())
    available = [day for day in dates if day >= first_common]
    if len(available) < 22:
        raise ValueError("Insufficient complete session history")
    rows = []
    for day in available:
        missing = [symbol for symbol in SYMBOLS if day not in series[symbol]]
        if missing:
            raise ValueError(f"Missing {day} closes for {', '.join(missing)}")
        rows.append({"date": day, "closes": {symbol: series[symbol][day] for symbol in SYMBOLS}})
    return {"source": "Finazon", "sessions": rows}


def main():
    key = os.environ.get("FINAZON_API_KEY")
    if not key:
        raise ValueError("FINAZON_API_KEY is required")
    import exchange_calendars

    now = datetime.now(timezone.utc)
    last = now.astimezone(EASTERN).date() - timedelta(days=1)
    first = last - timedelta(days=HISTORY_DAYS)
    calendar = exchange_calendars.get_calendar(
        "XNYS", start=(first - timedelta(days=7)).isoformat(), end=(last + timedelta(days=7)).isoformat()
    )
    dates = [session.date().isoformat() for session in calendar.sessions_in_range(first.isoformat(), last.isoformat())]
    bars = {}
    for index, symbol in enumerate(SYMBOLS):
        if index:
            time.sleep(13)
        bars[symbol] = fetch_bars(symbol, key, now)
    feed = build_feed(bars, dates)
    target = Path("data/arena-closes.json")
    pending = target.with_suffix(".tmp")
    pending.write_text(json.dumps(feed, separators=(",", ":")) + "\n", encoding="utf-8")
    pending.replace(target)
    print(f"Prepared {len(feed['sessions'])} sessions through {feed['sessions'][-1]['date']}")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, TypeError) as error:
        sys.exit(str(error))
