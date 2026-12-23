#!/usr/bin/env python3
"""
Fetch trailing 3M / 6M / 1Y / 2Y total returns (adjusted close) via yfinance
for all unique tickers in GuruMap (data/holdings.json + embedded index.html
entities + supported ETFs + default My Portfolio tickers) and compute weighted
entity returns with coverage percentages.

Writes: data/returns.json
Requires: yfinance, pandas (free, no API key required)
"""

from __future__ import annotations

import datetime as dt
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pandas as pd

try:
    import yfinance as yf
except ImportError as exc:
    print(f"ERROR: yfinance is required ({exc}). Install with: pip install yfinance pandas", file=sys.stderr)
    sys.exit(1)

ROOT = Path(__file__).resolve().parent.parent
HOLDINGS_PATH = ROOT / "data" / "holdings.json"
INDEX_HTML_PATH = ROOT / "index.html"
OUTPUT_PATH = ROOT / "data" / "returns.json"

PERIODS: List[Tuple[str, int]] = [
    ("3M", 91),
    ("6M", 182),
    ("1Y", 365),
    ("2Y", 730),
]

SUPPORTED_ETFS = ["VOO", "SPY", "QQQ", "VTI", "SCHD", "SMH", "SOXX", "ARKK"]
DEFAULT_MY_PORTFOLIO = ["AAPL", "AXP", "BAC", "KO", "CVX", "OXY", "AMZN", "VOO"]
SKIP_TICKERS = {
    "",
    "OTHER",
    "CASH",
    "USD",
    "OTHER/CASH",
    "MONEYMARKET",
    "UNKNOWN",
    "N/A",
    "NONE",
    "BONDS",
    "TBILLS",
}


def normalize_for_yf(ticker: str) -> str:
    """Convert GuruMap canonical tickers (e.g., BRK.B) to Yahoo Finance format (BRK-B)."""
    t = ticker.strip().upper()
    if t.endswith(".UN"):
        t = t[:-3]
    return t.replace(".", "-")


def is_valid_ticker(ticker: str) -> bool:
    t = ticker.strip().upper()
    if not t or t in SKIP_TICKERS:
        return False
    if "OTHER" in t and len(t) <= 12:
        return False
    if "CASH" in t and len(t) <= 12:
        return False
    return bool(re.match(r"^[A-Z0-9.\-]{1,10}$", t))


def parse_embedded_entities_from_html(html_path: Path) -> Dict[str, List[dict]]:
    """
    Best-effort extraction of embedded MEGAFUNDS / CONGRESS / SUPERINVESTORS
    holdings from index.html so all 28 entities get real yfinance returns.
    """
    entities: Dict[str, List[dict]] = {}
    if not html_path.exists():
        return entities

    text = html_path.read_text(encoding="utf-8", errors="ignore")
    # Match each entity object block containing id: '...' and makeHoldings([...])
    block_pattern = re.compile(
        r"id\s*:\s*['\"]([a-z0-9_\-]+)['\"].*?holdings\s*:\s*makeHoldings\(\s*\[(.*?)\]\s*\)",
        re.DOTALL,
    )
    pair_pattern = re.compile(r"\[\s*['\"]([A-Za-z0-9.\-/ ]+)['\"]\s*,\s*([0-9.]+)")

    for m in block_pattern.finditer(text):
        ent_id = m.group(1)
        holdings_raw = m.group(2)
        parsed = []
        for pm in pair_pattern.finditer(holdings_raw):
            ticker = pm.group(1).strip().upper()
            weight = float(pm.group(2))
            if ticker and weight > 0:
                parsed.append({"ticker": ticker, "weight": weight})
        if parsed and ent_id not in entities:
            entities[ent_id] = parsed
    return entities


def load_entities_and_tickers() -> Tuple[Dict[str, List[dict]], List[str]]:
    entities: Dict[str, List[dict]] = {}

    # 1. Start with embedded entities (covers Mega Funds, Congress, and fallback Superinvestors)
    embedded = parse_embedded_entities_from_html(INDEX_HTML_PATH)
    entities.update(embedded)

    # 2. Override Superinvestors with live data/holdings.json if available
    if HOLDINGS_PATH.exists():
        with HOLDINGS_PATH.open("r", encoding="utf-8") as f:
            raw = json.load(f)
        investors = raw.get("investors", {})
        if isinstance(investors, dict):
            for inv_id, inv_data in investors.items():
                holdings = inv_data.get("holdings", [])
                cleaned = []
                for h in holdings:
                    t = str(h.get("ticker", "")).strip().upper()
                    w = float(h.get("weight", 0) or 0)
                    if t and w > 0:
                        cleaned.append({"ticker": t, "weight": w})
                if cleaned:
                    entities[inv_id] = cleaned

    # 3. Collect unique valid tickers
    ticker_set = set()
    for t in SUPPORTED_ETFS + DEFAULT_MY_PORTFOLIO:
        if is_valid_ticker(t):
            ticker_set.add(t.upper())

    for holdings in entities.values():
        for h in holdings:
            t = str(h.get("ticker", "")).strip().upper()
            if is_valid_ticker(t):
                ticker_set.add(t)

    return entities, sorted(ticker_set)


def extract_close_series(df: pd.DataFrame, yf_symbol: str, single_mode: bool = False) -> Optional[pd.Series]:
    if df is None or df.empty:
        return None
    try:
        if single_mode:
            if "Close" in df.columns:
                s = df["Close"]
            elif "Adj Close" in df.columns:
                s = df["Adj Close"]
            else:
                return None
        elif isinstance(df.columns, pd.MultiIndex):
            if yf_symbol in df.columns.get_level_values(0):
                sub = df[yf_symbol]
                s = sub["Close"] if "Close" in sub.columns else sub.get("Adj Close")
            elif "Close" in df.columns.get_level_values(0) and yf_symbol in df["Close"].columns:
                s = df["Close"][yf_symbol]
            else:
                return None
        else:
            s = df["Close"] if "Close" in df.columns else df.get("Adj Close")
        if s is None:
            return None
        s = s.dropna()
        if isinstance(s, pd.DataFrame):
            s = s.iloc[:, 0].dropna()
        return s if len(s) >= 2 else None
    except Exception:
        return None


def download_prices(tickers: List[str], start_date: dt.date, end_date: dt.date) -> Tuple[Dict[str, pd.Series], List[str]]:
    yf_map = {t: normalize_for_yf(t) for t in tickers}
    series_map: Dict[str, pd.Series] = {}
    failed: List[str] = []

    batch_size = 40
    for i in range(0, len(tickers), batch_size):
        batch = tickers[i : i + batch_size]
        yf_syms = [yf_map[t] for t in batch]
        print(f"Downloading batch {i // batch_size + 1} ({len(batch)} tickers)...")
        try:
            df = yf.download(
                tickers=yf_syms,
                start=start_date.isoformat(),
                end=(end_date + dt.timedelta(days=1)).isoformat(),
                auto_adjust=True,
                progress=False,
                group_by="ticker",
                threads=True,
            )
            single_mode = len(batch) == 1
            for t in batch:
                s = extract_close_series(df, yf_map[t], single_mode=single_mode)
                if s is not None:
                    series_map[t] = s
                else:
                    failed.append(t)
        except Exception as exc:
            print(f"  Batch download warning: {exc}", file=sys.stderr)
            failed.extend(batch)

    # Single-ticker retry for missed tickers (handles occasional transient Yahoo drops)
    still_failed: List[str] = []
    if failed:
        print(f"Retrying {len(failed)} missed tickers individually...")
        for t in failed:
            sym = yf_map[t]
            try:
                hist = yf.Ticker(sym).history(
                    start=start_date.isoformat(),
                    end=(end_date + dt.timedelta(days=1)).isoformat(),
                    auto_adjust=True,
                )
                s = extract_close_series(hist, sym, single_mode=True)
                if s is not None:
                    series_map[t] = s
                else:
                    still_failed.append(t)
            except Exception:
                still_failed.append(t)

    return series_map, still_failed


def compute_trailing_returns(series: pd.Series) -> Tuple[Dict[str, Optional[float]], Optional[dt.date]]:
    idx = pd.to_datetime(series.index)
    if getattr(idx, "tz", None) is not None:
        idx = idx.tz_localize(None)
    s = pd.Series(series.values, index=idx).sort_index()

    last_date = s.index[-1]
    last_price = float(s.iloc[-1])
    if last_price <= 0:
        return {label: None for label, _ in PERIODS}, last_date.date()

    out: Dict[str, Optional[float]] = {}
    for label, days in PERIODS:
        target = last_date - pd.Timedelta(days=days)
        prior = s.loc[:target]
        if not prior.empty:
            base_price = float(prior.iloc[-1])
            base_date = prior.index[-1]
            # Ensure base observation is reasonably close to target window
            if (target - base_date).days <= 20 and base_price > 0:
                out[label] = round(((last_price / base_price) - 1.0) * 100.0, 2)
                continue
        # Fallback if stock has slightly shorter history than full window (e.g., recent IPO)
        first_date = s.index[0]
        if (first_date - target).days <= 15:
            base_price = float(s.iloc[0])
            out[label] = round(((last_price / base_price) - 1.0) * 100.0, 2) if base_price > 0 else None
        else:
            out[label] = None
    return out, last_date.date()


def compute_entity_returns(
    entities: Dict[str, List[dict]],
    ticker_returns: Dict[str, Dict[str, Optional[float]]],
) -> Dict[str, dict]:
    result: Dict[str, dict] = {}
    for ent_id, holdings in entities.items():
        # Filter non-ticker buckets for weight normalization
        equity_holdings = [h for h in holdings if is_valid_ticker(h["ticker"])]
        total_eq_weight = sum(h["weight"] for h in equity_holdings)
        ent_entry: dict = {}

        coverage_1y = 0.0
        for label, _ in PERIODS:
            w_sum = 0.0
            r_sum = 0.0
            for h in equity_holdings:
                t = h["ticker"].upper()
                ret = ticker_returns.get(t, {}).get(label)
                if ret is not None:
                    w_sum += h["weight"]
                    r_sum += h["weight"] * ret
            if w_sum > 0:
                ent_entry[label] = round(r_sum / w_sum, 2)
            else:
                ent_entry[label] = None
            if label == "1Y" and total_eq_weight > 0:
                coverage_1y = round((w_sum / total_eq_weight) * 100.0, 1)

        ent_entry["coveragePct"] = coverage_1y
        result[ent_id] = ent_entry
    return result


def main() -> None:
    today = dt.date.today()
    # ~2.1 years covers 2Y trailing window plus weekends/holidays buffer
    start_date = today - dt.timedelta(days=775)

    entities, tickers = load_entities_and_tickers()
    print(f"Loaded {len(entities)} entities and {len(tickers)} unique valid tickers.")

    series_map, failed = download_prices(tickers, start_date, today)
    print(f"Fetched price history for {len(series_map)}/{len(tickers)} tickers.")
    if failed:
        print(f"Skipped/unavailable tickers ({len(failed)}): {', '.join(failed[:25])}")

    ticker_returns: Dict[str, Dict[str, Optional[float]]] = {}
    latest_dates: List[dt.date] = []
    for t, s in sorted(series_map.items()):
        rets, as_of = compute_trailing_returns(s)
        ticker_returns[t] = rets
        if as_of:
            latest_dates.append(as_of)

    as_of_date = max(latest_dates).isoformat() if latest_dates else today.isoformat()
    entity_returns = compute_entity_returns(entities, ticker_returns)

    payload = {
        "updatedAt": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "asOfDate": as_of_date,
        "source": "yfinance (adjusted close)",
        "isEstimate": False,
        "periods": [label for label, _ in PERIODS],
        "benchmark": "SPY",
        "tickerCount": len(ticker_returns),
        "entityCount": len(entity_returns),
        "tickers": ticker_returns,
        "entities": entity_returns,
    }

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT_PATH.open("w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, sort_keys=False)
        f.write("\n")

    print(f"Wrote {OUTPUT_PATH} (asOfDate={as_of_date}, tickers={len(ticker_returns)}, entities={len(entity_returns)}).")


if __name__ == "__main__":
    main()
