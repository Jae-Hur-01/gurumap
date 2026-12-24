#!/usr/bin/env python3
"""
Fetch recent public media mentions for GuruMap's "Media & Fun" baskets
(Jim Cramer + Jeon In-gu / 전인구) using only Python standard library + free
public RSS feeds (no API keys, no paid dependencies).

Outputs: data/media_holdings.json
NOTE: These are illustrative equal-weight public-mention baskets for
entertainment/comparison ONLY — NOT SEC 13F filings or verified personal holdings.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import re
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path
from typing import Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parent.parent
OUTPUT_PATH = ROOT / "data" / "media_holdings.json"

JIM_CRAMER_RSS = (
    "https://news.google.com/rss/search?"
    "q=%22Jim+Cramer%22+(%22Charitable+Trust%22+OR+%22Investing+Club%22+OR+%22Mad+Money%22)"
    "&hl=en-US&gl=US&ceid=US:en"
)
TRUMP_MEDIA_RSS = (
    "https://news.google.com/rss/search?"
    "q=%22Donald+Trump%22+(stock+OR+portfolio+OR+disclosure+OR+DJT+OR+Nvidia+OR+Apple+OR+Intel)"
    "&hl=en-US&gl=US&ceid=US:en"
)

JEON_INGU_RSS = (
    "https://news.google.com/rss/search?"
    "q=%22%EC%A0%84%EC%9D%B8%EA%B5%AC%22+%EB%AF%B8%EA%B5%AD%EC%A3%BC%EC%8B%9D+OR+%22%EC%A0%84%EC%9D%B8%EA%B5%AC%EA%B2%BD%EC%A0%9C%EC%97%B0%EA%B5%AC%EC%86%8C%22"
    "&hl=ko&gl=KR&ceid=KR:ko"
)
# Optional: set JEON_INGU_CHANNEL_ID in env/secrets to also scan YouTube channel RSS
JEON_INGU_CHANNEL_ID = os.environ.get("JEON_INGU_CHANNEL_ID", "").strip()

USER_AGENT = "GuruMap-MediaBot/1.0 (+https://github.com/Jae-Hur-01/gurumap)"

# ~85+ major US equities/ETFs (company names -> canonical ticker; avoids ambiguous 1-2 letter words)
EN_NAME_TO_TICKER: List[Tuple[str, str]] = [
    ("trump media", "DJT"),
    ("nvidia", "NVDA"),
    ("apple", "AAPL"),
    ("microsoft", "MSFT"),
    ("alphabet", "GOOGL"),
    ("google", "GOOGL"),
    ("amazon", "AMZN"),
    ("meta platforms", "META"),
    ("facebook", "META"),
    ("broadcom", "AVGO"),
    ("crowdstrike", "CRWD"),
    ("eli lilly", "LLY"),
    ("palo alto", "PANW"),
    ("wells fargo", "WFC"),
    ("goldman sachs", "GS"),
    ("capital one", "COF"),
    ("boeing", "BA"),
    ("costco", "COST"),
    ("starbucks", "SBUX"),
    ("home depot", "HD"),
    ("salesforce", "CRM"),
    ("micron", "MU"),
    ("intel", "INTC"),
    ("tesla", "TSLA"),
    ("palantir", "PLTR"),
    ("ge vernova", "GEV"),
    ("ge aerospace", "GE"),
    ("netflix", "NFLX"),
    ("oracle", "ORCL"),
    ("tsmc", "TSM"),
    ("taiwan semiconductor", "TSM"),
    ("asml", "ASML"),
    ("advanced micro", "AMD"),
    ("qualcomm", "QCOM"),
    ("texas instruments", "TXN"),
    ("applied materials", "AMAT"),
    ("lam research", "LRCX"),
    ("marvell", "MRVL"),
    ("arista", "ANET"),
    ("servicenow", "NOW"),
    ("snowflake", "SNOW"),
    ("datadog", "DDOG"),
    ("zscaler", "ZS"),
    ("cloudflare", "NET"),
    ("super micro", "SMCI"),
    ("berkshire", "BRK.B"),
    ("jpmorgan", "JPM"),
    ("bank of america", "BAC"),
    ("citigroup", "C"),
    ("morgan stanley", "MS"),
    ("blackrock", "BLK"),
    ("american express", "AXP"),
    ("mastercard", "MA"),
    ("visa", "V"),
    ("paypal", "PYPL"),
    ("coinbase", "COIN"),
    ("robinhood", "HOOD"),
    ("microstrategy", "MSTR"),
    ("strategy inc", "MSTR"),
    ("walmart", "WMT"),
    ("target", "TGT"),
    ("lowes", "LOW"),
    ("lowe's", "LOW"),
    ("chipotle", "CMG"),
    ("mcdonald", "MCD"),
    ("coca-cola", "KO"),
    ("pepsico", "PEP"),
    ("procter & gamble", "PG"),
    ("nike", "NKE"),
    ("disney", "DIS"),
    ("uber", "UBER"),
    ("airbnb", "ABNB"),
    ("booking", "BKNG"),
    ("spotify", "SPOT"),
    ("shopify", "SHOP"),
    ("unitedhealth", "UNH"),
    ("abbvie", "ABBV"),
    ("johnson & johnson", "JNJ"),
    ("merck", "MRK"),
    ("pfizer", "PFE"),
    ("danaher", "DHR"),
    ("thermo fisher", "TMO"),
    ("exxon", "XOM"),
    ("chevron", "CVX"),
    ("occidental", "OXY"),
    ("conocophillips", "COP"),
    ("caterpillar", "CAT"),
    ("deere", "DE"),
    ("eaton", "ETN"),
    ("honeywell", "HON"),
    ("lockheed", "LMT"),
    ("duolingo", "DUOL"),
    ("vistra", "VST"),
    ("constellation energy", "CEG"),
    ("linde", "LIN"),
    ("adobe", "ADBE"),
    ("intuit", "INTU"),
    ("ibm", "IBM"),
]

# Explicit 3-5 letter ticker tokens safe to match with word boundaries
EN_SAFE_TICKERS = {
    "DJT", "VIG", "NVDA", "AAPL", "MSFT", "GOOGL", "GOOG", "AMZN", "META", "AVGO",
    "CRWD", "LLY", "PANW", "WFC", "COF", "COST", "SBUX", "CRM",
    "INTC", "TSLA", "PLTR", "GEV", "NFLX", "ORCL", "TSM", "ASML",
    "AMD", "QCOM", "TXN", "AMAT", "LRCX", "MRVL", "ANET", "SNOW",
    "DDOG", "SMCI", "JPM", "BAC", "BLK", "AXP", "PYPL", "COIN",
    "HOOD", "MSTR", "WMT", "TGT", "CMG", "MCD", "PEP", "NKE",
    "DIS", "UBER", "ABNB", "BKNG", "SPOT", "SHOP", "UNH", "ABBV",
    "JNJ", "MRK", "PFE", "DHR", "TMO", "XOM", "CVX", "OXY",
    "COP", "CAT", "ETN", "HON", "LMT", "DUOL", "VST", "CEG",
    "LIN", "ADBE", "INTU", "IBM", "SPY", "QQQ", "VOO", "VTI",
    "SCHD", "SMH", "SOXX", "IBIT", "GLD", "SLV", "ARKK",
}

# Korean + English keyword mapping for Jeon In-gu / Korean US-stock news
KO_KEYWORDS_TO_TICKER: List[Tuple[str, str]] = [
    ("엔비디아", "NVDA"),
    ("테슬라", "TSLA"),
    ("애플", "AAPL"),
    ("마이크로소프트", "MSFT"),
    ("구글", "GOOGL"),
    ("알파벳", "GOOGL"),
    ("아마존", "AMZN"),
    ("메타", "META"),
    ("브로드컴", "AVGO"),
    ("인텔", "INTC"),
    ("팔란티어", "PLTR"),
    ("일라이릴리", "LLY"),
    ("일라이 릴리", "LLY"),
    ("코스트코", "COST"),
    ("마이크론", "MU"),
    ("코인베이스", "COIN"),
    ("비트코인", "IBIT"),
    ("슈드", "SCHD"),
    ("s&p500", "VOO"),
    ("s&p 500", "VOO"),
    ("나스닥", "QQQ"),
    ("넷플릭스", "NFLX"),
    ("오라클", "ORCL"),
    ("tsmc", "TSM"),
    ("asml", "ASML"),
    ("amd", "AMD"),
    ("버크셔", "BRK.B"),
    ("보잉", "BA"),
    ("스타벅스", "SBUX"),
    ("월마트", "WMT"),
    ("어도비", "ADBE"),
    ("세일즈포스", "CRM"),
    ("크라우드스트라이크", "CRWD"),
    ("아이온큐", "IONQ"),
    ("로빈후드", "HOOD"),
    ("마이크로스트래티지", "MSTR"),
]


def _normalize_ticker(t: str) -> str:
    return "GOOGL" if t == "GOOG" else t


def extract_tickers_en(title: str) -> List[str]:
    """Extract canonical US equity tickers from an English news headline."""
    if not title:
        return []
    found = set()
    low = title.lower()

    for phrase, ticker in EN_NAME_TO_TICKER:
        if re.search(r"(?<![a-z0-9])" + re.escape(phrase) + r"(?![a-z0-9])", low):
            found.add(_normalize_ticker(ticker))

    for m in re.finditer(r"\$?([A-Z]{2,5})\b", title):
        tok = m.group(1)
        if tok in EN_SAFE_TICKERS:
            found.add(_normalize_ticker(tok))

    # Avoid false positive: 'meta' in lowercase context is rare in headlines, already handled
    return sorted(found)


def extract_tickers_ko(title: str) -> List[str]:
    """Extract canonical US equity tickers from a Korean or mixed KO/EN headline."""
    if not title:
        return []
    found = set()
    low = title.lower()

    for kw, ticker in KO_KEYWORDS_TO_TICKER:
        if kw in low:
            found.add(_normalize_ticker(ticker))

    for t in extract_tickers_en(title):
        found.add(t)

    return sorted(found)


def fetch_rss_items(url: str, timeout: int = 15) -> List[Dict[str, str]]:
    """Fetch RSS/Atom items using stdlib urllib + ElementTree."""
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = resp.read()
    root = ET.fromstring(data)
    items: List[Dict[str, str]] = []

    # RSS 2.0 <item>
    for item in root.findall(".//item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        pub = (item.findtext("pubDate") or "").strip()
        if title:
            items.append({"title": title, "url": link, "published": pub})

    # Atom <entry> (for YouTube channel RSS)
    if not items:
        ns = {"atom": "http://www.w3.org/2005/Atom"}
        for entry in root.findall(".//atom:entry", ns):
            title = (entry.findtext("atom:title", default="", namespaces=ns) or "").strip()
            link_el = entry.find("atom:link", ns)
            link = link_el.attrib.get("href", "") if link_el is not None else ""
            pub = (entry.findtext("atom:published", default="", namespaces=ns) or "").strip()
            if title:
                items.append({"title": title, "url": link, "published": pub})

    return items


def build_equal_weight_holdings(counts: Counter, max_count: int) -> List[Dict[str, object]]:
    top = counts.most_common(max_count)
    n = len(top)
    if n == 0:
        return []
    base = round(100.0 / n, 1)
    holdings = []
    for i, (ticker, cnt) in enumerate(top):
        weight = base
        holdings.append({"ticker": ticker, "weight": weight, "mentions": int(cnt)})
    # Adjust rounding remainder on first item so weights sum strictly to 100.0
    total = round(sum(h["weight"] for h in holdings), 1)
    diff = round(100.0 - total, 1)
    holdings[0]["weight"] = round(holdings[0]["weight"] + diff, 1)
    return holdings


def load_previous() -> Dict[str, dict]:
    if not OUTPUT_PATH.exists():
        return {}
    try:
        raw = json.loads(OUTPUT_PATH.read_text(encoding="utf-8"))
        return raw.get("entities", {}) if isinstance(raw, dict) else {}
    except Exception:
        return {}


def scan_entity(
    items: List[Dict[str, str]],
    extractor,
    max_tickers: int,
    min_required: int,
    source_label: str,
    prev_entry: Optional[dict],
) -> dict:
    counts: Counter = Counter()
    sample_headlines: List[Dict[str, str]] = []

    for it in items:
        matched = extractor(it["title"])
        if matched:
            for t in matched:
                counts[t] += 1
            if len(sample_headlines) < 3:
                sample_headlines.append({
                    "title": it["title"][:160],
                    "url": it.get("url", ""),
                })

    if len(counts) < min_required and prev_entry and prev_entry.get("holdings"):
        # Preserve previous basket on quiet news weeks so UI never blanks out
        preserved = dict(prev_entry)
        preserved["articleCount"] = len(items)
        preserved["preservedPrevious"] = True
        return preserved

    holdings = build_equal_weight_holdings(counts, max_tickers)
    return {
        "source": source_label,
        "articleCount": len(items),
        "mentionCount": int(sum(h["mentions"] for h in holdings)),
        "preservedPrevious": False,
        "holdings": holdings,
        "sampleHeadlines": sample_headlines,
    }


def main() -> None:
    today = dt.date.today().isoformat()
    now_iso = dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    prev_entities = load_previous()

    # 1. Jim Cramer (EN Google News RSS)
    try:
        cramer_items = fetch_rss_items(JIM_CRAMER_RSS)
        print(f"Fetched {len(cramer_items)} RSS items for jim_cramer.")
    except (urllib.error.URLError, ET.ParseError, TimeoutError, OSError) as exc:
        print(f"WARN: jim_cramer RSS fetch failed: {exc}", file=sys.stderr)
        cramer_items = []

    jim_cramer = scan_entity(
        items=cramer_items,
        extractor=extract_tickers_en,
        max_tickers=10,
        min_required=4,
        source_label="Public news RSS mentions (not 13F)",
        prev_entry=prev_entities.get("jim_cramer"),
    )

    # 2. Jeon In-gu / 전인구 (KO Google News RSS + optional YouTube channel RSS)
    jeon_items: List[Dict[str, str]] = []
    if JEON_INGU_CHANNEL_ID:
        yt_url = f"https://www.youtube.com/feeds/videos.xml?channel_id={JEON_INGU_CHANNEL_ID}"
        try:
            yt_items = fetch_rss_items(yt_url)
            print(f"Fetched {len(yt_items)} YouTube RSS items for jeon_ingu.")
            jeon_items.extend(yt_items)
        except (urllib.error.URLError, ET.ParseError, TimeoutError, OSError) as exc:
            print(f"WARN: jeon_ingu YouTube RSS fetch failed: {exc}", file=sys.stderr)

    try:
        ko_items = fetch_rss_items(JEON_INGU_RSS)
        print(f"Fetched {len(ko_items)} Korean news RSS items for jeon_ingu.")
        jeon_items.extend(ko_items)
    except (urllib.error.URLError, ET.ParseError, TimeoutError, OSError) as exc:
        print(f"WARN: jeon_ingu Korean RSS fetch failed: {exc}", file=sys.stderr)

    jeon_ingu = scan_entity(
        items=jeon_items,
        extractor=extract_tickers_ko,
        max_tickers=8,
        min_required=4,
        source_label="Public media mention themes (not personal holdings)",
        prev_entry=prev_entities.get("jeon_ingu"),
    )


    # 3. Donald Trump (neutral EN media summary RSS — NOT raw OGE filing scraping)
    try:
        trump_rss_items = fetch_rss_items(TRUMP_MEDIA_RSS)
        print(f"Fetched {len(trump_rss_items)} RSS items for trump.")
    except (urllib.error.URLError, ET.ParseError, TimeoutError, OSError) as exc:
        print(f"WARN: trump RSS fetch failed: {exc}", file=sys.stderr)
        trump_rss_items = []

    trump_entry = scan_entity(
        items=trump_rss_items,
        extractor=extract_tickers_en,
        max_tickers=10,
        min_required=4,
        source_label="Public media reporting summary (not raw OGE filing)",
        prev_entry=prev_entities.get("trump"),
    )

    payload = {
        "updatedAt": now_iso,
        "asOfDate": today,
        "isStarter": False,
        "note": "Illustrative equal-weight public media mention baskets — NOT SEC 13F filings or verified personal holdings.",
        "entities": {
            "jim_cramer": jim_cramer,
            "jeon_ingu": jeon_ingu,
            "trump": trump_entry,
        },
    }

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {OUTPUT_PATH} (jim_cramer={len(jim_cramer.get('holdings', []))}, jeon_ingu={len(jeon_ingu.get('holdings', []))}, trump={len(trump_entry.get('holdings', []))}).")


if __name__ == "__main__":
    main()
