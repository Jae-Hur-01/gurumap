"""Build equal-weight themes from public news headlines, never personal holdings."""
from email.utils import parsedate_to_datetime
from html import unescape
from http.client import IncompleteRead
from zoneinfo import ZoneInfo
from urllib.parse import urlencode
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

THEMES = {
    "america_first": ('"Trump" ("US tariffs" OR "trade war" OR "reshoring" OR "US manufacturing" OR "tariff") (stocks OR shares OR companies)', "Trump Policy Watch", "POLICY"),
    "wall_street_tv": ('"Jim Cramer" ("Mad Money" OR "Lightning Round")', "Jim Cramer Watch", "MEDIA"),
    "kr_retail": ('"서학개미" (순매수 OR 매수 OR 보유 OR 보관액 OR 인기)', "서학개미 인기주", "KR-MEDIA"),
}


def theme_url(key):
    query, _, _ = THEMES[key]
    hl, gl = ("ko", "KR") if key == "kr_retail" else ("en", "US")
    return "https://news.google.com/rss/search?" + urlencode(
        dict(q=query+" when:30d", hl=hl, gl=gl, ceid=gl+":"+hl))


def matches_theme(key, title):
    if key == "kr_retail":
        return bool(re.search(r"서학\s*개미", title) and re.search("매수|보유|보관|인기", title))
    if key == "america_first":
        return bool(re.search(r"\bTrump\b", title, re.I) and re.search(r"tariff|trade war|reshor|trade deal|trade office|u\.?s\.? manufacturing", title, re.I))
    return bool(re.search(r"\bCramer", title, re.I) and re.search("Mad Money|Lightning Round", title, re.I))


USER_AGENT = "GuruMap-MediaBot/1.0 (+https://github.com/Jae-Hur-01/gurumap)"

# ~85+ major US equities/ETFs (company names -> canonical ticker; avoids ambiguous 1-2 letter words)
EN_NAME_TO_TICKER: List[Tuple[str, str]] = [
    ("ford", "F"), ("general motors", "GM"), ("gm", "GM"),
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
    "SOXL", "VIG", "NVDA", "AAPL", "MSFT", "GOOGL", "GOOG", "AMZN", "META", "AVGO",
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

# Korean + English keyword mapping for Korean US-stock news
KO_KEYWORDS_TO_TICKER: List[Tuple[str, str]] = [
    ("엔비디아", "NVDA"),
    ("속슬", "SOXL"), ("테슬라", "TSLA"),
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


MAD_FEED = "https://feeds.simplecast.com/TkQfZXMD"
MAD_SHOW = "https://podcasts.apple.com/us/podcast/mad-money-w-jim-cramer/id147247199"


def mad_money(xml, today):
    channel = ET.fromstring(xml).find("channel")
    if channel is None or channel.findtext("title") != "Mad Money w/ Jim Cramer":
        raise ValueError("Unexpected Mad Money feed")
    episodes = {}
    names = [(name, symbol) for name, symbol in EN_NAME_TO_TICKER
             if symbol not in {"TGT", "V", "BKNG", "OXY", "CAT", "F", "GM", "INTC", "MU"}]
    names += [("paychex","PAYX"), ("cisco","CSCO"), ("lyft","LYFT"),
              ("micron technology","MU"), ("ford motor","F"), ("general motors","GM")]
    for item in channel.findall("item"):
        try:
            date = parsedate_to_datetime(item.findtext("pubDate") or "").astimezone(ZoneInfo("America/New_York")).date()
        except (ValueError, TypeError, OverflowError):
            continue
        if not 0 <= (today - date).days < 30:
            continue
        title = (item.findtext("title") or "").strip()
        if not title:
            continue
        desc = re.sub("<[^>]*>", " ", item.findtext("description") or "")
        copy = title + " " + unescape(desc).split("Mad Money Disclaimer")[0]
        symbols = {sym for name,sym in names if re.search(r"\b"+re.escape(name)+r"\b",copy,re.I)}
        symbols.update(_normalize_ticker(s) for s in re.findall(r"\b[A-Z]{3,5}\b",copy)
                       if s in (EN_SAFE_TICKERS - {"CAT","COP","HON","LIN"}) | {"CSCO","PAYX","LYFT"})
        if symbols:
            episodes[title.casefold()] = max(episodes.get(title.casefold(), (dt.date.min,)), (date,title,sorted(symbols)))
    counts, sources = Counter(), []
    for date,title,symbols in sorted(episodes.values(),reverse=True):
        counts.update(symbols)
        sources.append(dict(title=title[:180], date=date.isoformat(), tickers=symbols, url=MAD_SHOW))
    if len(counts)<5 or len(sources)<2:
        raise ValueError("Insufficient Mad Money coverage")
    holdings = build_equal_weight_holdings(counts, 10)
    return dict(basis="mad-money-rss", asOfDate=today.isoformat(), source="CNBC · Mad Money",
                articleCount=len(sources), mentionCount=sum(h["mentions"] for h in holdings),
                preservedPrevious=False, holdings=holdings, sampleHeadlines=sources)


def refresh_mad_money(previous, today):
    try:
        with urllib.request.urlopen(MAD_FEED, timeout=30) as response:
            result = mad_money(response.read(16_000_000), today)
        if previous and previous.get("sampleHeadlines") and result["sampleHeadlines"][0]["date"] < previous["sampleHeadlines"][0].get("date", previous.get("asOfDate","")):
            raise ValueError("Older feed")
        return result
    except (OSError, ET.ParseError, ValueError, IncompleteRead) as exc:
        print(f"::warning::Mad Money retained: {exc}")
        if previous and previous.get("holdings") and previous.get("basis") in ("mad-money-rss","mad-money-20261202"):
            return dict(previous, preservedPrevious=True)
        return dict(build_theme("wall_street_tv", [], None, ""), preservedPrevious=True)


def build_theme(key, items, previous, date):
    # Reviewed fallback only. General news RSS never supplies broadcast mentions.
    if key == "wall_street_tv":
        return {
            "basis": "mad-money-20261202", "asOfDate": "2026-12-02",
            "source": "Mad Money · Berkshire segment", "articleCount": 0,
            "mentionCount": 5, "preservedPrevious": False,
            "holdings": build_equal_weight_holdings(Counter(["AAPL","AXP","KO","GOOGL","BAC"]), 5),
            "sampleHeadlines": [{"title": "Mad Money · 2026-12-02",
                                 "url": "https://www.youtube.com/watch?v=9rPLGSpSa-k"}]
        }
    unique = {}
    for item in items:
        title = item["title"]
        if matches_theme(key, title):
            unique.setdefault(" ".join(title.rsplit(" - ", 1)[0].casefold().split()), item)
    extract = extract_tickers_ko if key == "kr_retail" else extract_tickers_en
    entry = scan_entity(list(unique.values()), extract, 10, 2, THEMES[key][1], previous)
    if len(entry["holdings"]) < 2:
        raise ValueError(f"Insufficient coverage for {key}")
    if not entry["preservedPrevious"]:
        entry["asOfDate"] = date
    return entry


def main() -> None:
    today = dt.date.today().isoformat()
    now_iso = dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    prev_entities = load_previous()

    entities = {}
    for key, (_, label, _) in THEMES.items():
        if key == "wall_street_tv":
            entities[key] = refresh_mad_money(prev_entities.get(key), dt.date.fromisoformat(today))
            continue
        try:
            items = fetch_rss_items(theme_url(key))
        except (OSError, ET.ParseError) as exc:
            print(f"{key}: {exc}", file=sys.stderr)
            items = []
        entities[key] = build_theme(key, items, prev_entities.get(key), today)
    if all(x.get("preservedPrevious") for x in entities.values()):
        print("No fresh themes, retaining the prior snapshot")
        return
    payload = dict(updatedAt=now_iso, asOfDate=today, isStarter=False,
                   note="Headlines and dated broadcast mentions, equal weights. Not holdings or trading rankings.",
                   entities=entities)
    OUTPUT_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")


if __name__ == "__main__":
    main()
