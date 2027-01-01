#!/usr/bin/env python3
"""
Fetch and parse official SEC EDGAR Form 13F-HR Information Table XML files
for GuruMap's 13 Superinvestors and update data/holdings.json safely.

Zero external dependencies (Python 3.12+ stdlib only).
"""

from __future__ import annotations

import datetime as dt
import json
import os
import pathlib
import re
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from collections import defaultdict

ROOT = pathlib.Path(__file__).resolve().parent.parent
HOLDINGS_PATH = ROOT / "data" / "holdings.json"
ENTITIES_CONFIG_PATH = ROOT / "config" / "entities.json"

REQUEST_DELAY_SEC = 0.2
TOP_HOLDINGS_LIMIT = 15
STALE_DAYS_THRESHOLD = 110
# SEC began requiring exact-dollar values (instead of thousands) on Jan 3, 2023.
EXACT_DOLLAR_CUTOFF = dt.date(2023, 1, 3)

# Verified SEC EDGAR CIKs for GuruMap's 13 Superinvestors
SUPERINVESTOR_CIKS = [
    ("berkshire", "Warren Buffett", "Berkshire Hathaway", "0001067983"),
    ("pershing", "Bill Ackman", "Pershing Square", "0002026053"),
    ("scion", "Michael Burry", "Scion Asset Management", "0001649339"),
    ("ark", "Cathie Wood", "ARK Invest", "0001697748"),
    ("duquesne", "Stanley Druckenmiller", "Duquesne Family Office", "0001536411"),
    ("appaloosa", "David Tepper", "Appaloosa LP", "0001656456"),
    ("himalaya", "Li Lu", "Himalaya Capital", "0001709323"),
    ("icahn", "Carl Icahn", "Icahn Enterprises", "0000921669"),
    ("oaktree", "Brookfield Corp.", "Combined 13F (includes Oaktree)", "0001001085"),
    ("baupost", "Seth Klarman", "Baupost Group", "0001061768"),
    ("tigerglobal", "Chase Coleman", "Tiger Global", "0001167483"),
    ("thirdpoint", "Dan Loeb", "Third Point", "0001040273"),
    ("thiel", "Peter Thiel", "Thiel Macro LLC", "0001562087"),
]

# Core CUSIP -> (ticker, company, sector) lookup for common 13F issuers
CUSIP_MAP: dict[str, tuple[str, str, str]] = {
    "78462F103": ("SPY", "SPDR S&P 500 ETF", "Index ETF"),
    "464287200": ("IVV", "iShares Core S&P 500 ETF", "Index ETF"),
    "78463V107": ("GLD", "SPDR Gold Shares", "Materials"),
    "874054109": ("TTWO", "Take-Two Interactive", "Communication Services"),
    "037833100": ("AAPL", "Apple Inc.", "Technology"),
    "025816109": ("AXP", "American Express Co.", "Financials"),
    "02079K305": ("GOOGL", "Alphabet Inc.", "Communication Services"),
    "02079K107": ("GOOG", "Alphabet Inc. Class C", "Communication Services"),
    "191216100": ("KO", "The Coca-Cola Co.", "Consumer Staples"),
    "060505104": ("BAC", "Bank of America Corp.", "Financials"),
    "166764100": ("CVX", "Chevron Corp.", "Energy"),
    "674599105": ("OXY", "Occidental Petroleum", "Energy"),
    "615369105": ("MCO", "Moody's Corp.", "Financials"),
    "H1467J104": ("CB", "Chubb Limited", "Financials"),
    "500754106": ("KHC", "Kraft Heinz Co.", "Consumer Staples"),
    "247361702": ("DAL", "Delta Air Lines", "Industrials"),
    "23918K108": ("DVA", "DaVita Inc.", "Healthcare"),
    "526057104": ("LEN", "Lennar Corp.", "Consumer Discretionary"),
    "023135106": ("AMZN", "Amazon.com Inc.", "Consumer Discretionary"),
    "594918104": ("MSFT", "Microsoft Corp.", "Technology"),
    "67066G104": ("NVDA", "NVIDIA Corp.", "Technology"),
    "30303M102": ("META", "Meta Platforms Inc.", "Communication Services"),
    "88160R101": ("TSLA", "Tesla Inc.", "Consumer Discretionary"),
    "90353T100": ("UBER", "Uber Technologies", "Industrials"),
    "92826C839": ("V", "Visa Inc.", "Financials"),
    "78409V104": ("SPGI", "S&P Global Inc.", "Financials"),
    "45866F104": ("ICE", "Intercontinental Exchange", "Financials"),
    "H01301128": ("ALC", "Alcon AG", "Healthcare"),
    "64110L106": ("NFLX", "Netflix Inc.", "Communication Services"),
    "084670702": ("BRK.B", "Berkshire Hathaway", "Financials"),
    "722304102": ("PDD", "PDD Holdings Inc.", "Consumer Discretionary"),
    "874039100": ("TSM", "Taiwan Semiconductor", "Technology"),
    "595112103": ("MU", "Micron Technology", "Technology"),
    "632307104": ("NTRA", "Natera Inc.", "Healthcare"),
    "91332U101": ("U", "Unity Software Inc.", "Technology"),
    "G7997R103": ("STX", "Seagate Technology", "Technology"),
    "457669307": ("INSM", "Insmed Inc.", "Healthcare"),
    "451100101": ("IEP", "Icahn Enterprises", "Financials"),
    "12662P108": ("CVI", "CVR Energy Inc.", "Energy"),
    "126633205": ("UAN", "CVR Partners LP", "Energy"),
    "036752103": ("ELV", "Elevance Health", "Healthcare"),
    "76131D103": ("QSR", "Restaurant Brands Intl.", "Consumer Discretionary"),
    "372460105": ("GPC", "Genuine Parts Co.", "Consumer Discretionary"),
    "31488V107": ("FERG", "Ferguson Enterprises", "Industrials"),
    "95082P105": ("WCC", "WESCO International", "Industrials"),
    "907818108": ("UNP", "Union Pacific Corp.", "Industrials"),
    "G0403H108": ("AON", "Aon plc", "Financials"),
    "12572Q105": ("CME", "CME Group Inc.", "Financials"),
    "82509L107": ("SHOP", "Shopify Inc.", "Technology"),
    "69608A108": ("PLTR", "Palantir Technologies", "Technology"),
    "91324P102": ("UNH", "UnitedHealth Group", "Healthcare"),
    "75886F107": ("REGN", "Regeneron Pharma", "Healthcare"),
    "550021109": ("LULU", "Lululemon Athletica", "Consumer Discretionary"),
    "47215P106": ("JD", "JD.com Inc.", "Consumer Discretionary"),
    "91529Y106": ("UNM", "Unum Group", "Financials"),
    "512807306": ("LRCX", "Lam Research Corp.", "Technology"),
    "81141R100": ("SE", "Sea Ltd.", "Communication Services"),
    "27579R104": ("EWBC", "East West Bancorp", "Financials"),
    "88034P109": ("TME", "Tencent Music Ent.", "Communication Services"),
    "227046109": ("CROX", "Crocs Inc.", "Consumer Discretionary"),
    "35671D857": ("FCX", "Freeport-McMoRan", "Materials"),
}

# Fallback normalized issuer name -> (ticker, sector)
ISSUER_NAME_MAP: list[tuple[str, str, str]] = [
    ("APPLE INC", "AAPL", "Technology"),
    ("MICROSOFT", "MSFT", "Technology"),
    ("NVIDIA", "NVDA", "Technology"),
    ("AMAZON", "AMZN", "Consumer Discretionary"),
    ("ALPHABET", "GOOGL", "Communication Services"),
    ("META PLATFORMS", "META", "Communication Services"),
    ("TESLA", "TSLA", "Consumer Discretionary"),
    ("AMERICAN EXPRESS", "AXP", "Financials"),
    ("BANK OF AMERICA", "BAC", "Financials"),
    ("COCA COLA", "KO", "Consumer Staples"),
    ("COCA-COLA", "KO", "Consumer Staples"),
    ("CHEVRON", "CVX", "Energy"),
    ("OCCIDENTAL PETROLEUM", "OXY", "Energy"),
    ("MOODY", "MCO", "Financials"),
    ("CHUBB", "CB", "Financials"),
    ("KRAFT HEINZ", "KHC", "Consumer Staples"),
    ("BERKSHIRE HATHAWAY", "BRK.B", "Financials"),
    ("UBER TECHNOLOGIES", "UBER", "Industrials"),
    ("TAIWAN SEMICONDUCTOR", "TSM", "Technology"),
    ("MICRON TECHNOLOGY", "MU", "Technology"),
    ("NATERA", "NTRA", "Healthcare"),
    ("UNITY SOFTWARE", "U", "Technology"),
    ("SEAGATE", "STX", "Technology"),
    ("ICAHN ENTERPRISES", "IEP", "Financials"),
    ("CVR ENERGY", "CVI", "Energy"),
    ("ELEVANCE HEALTH", "ELV", "Healthcare"),
    ("RESTAURANT BRANDS", "QSR", "Consumer Discretionary"),
    ("SHOPIFY", "SHOP", "Technology"),
    ("PALANTIR", "PLTR", "Technology"),
    ("PDD HOLDINGS", "PDD", "Consumer Discretionary"),
    ("VISA INC", "V", "Financials"),
    ("NETFLIX", "NFLX", "Communication Services"),
    ("PERSHING SQUARE", "PS", "Financials"),
]


def get_user_agent() -> str:
    return os.environ.get(
        "SEC_USER_AGENT",
        "GuruMap/1.0 (https://jae-hur-01.github.io/gurumap/)",
    ).strip()


def http_get_bytes(url: str, user_agent: str, accept: str = "*/*") -> bytes:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": user_agent,
            "Accept": accept,
        },
    )
    with urllib.request.urlopen(req, timeout=25) as resp:
        return resp.read()


def http_get_json(url: str, user_agent: str) -> dict:
    return json.loads(http_get_bytes(url, user_agent, "application/json").decode("utf-8"))


def quarter_label_from_date(iso_date: str) -> str:
    try:
        d = dt.date.fromisoformat(iso_date)
        q = (d.month - 1) // 3 + 1
        return f"Q{q} {d.year}"
    except ValueError:
        return "Latest 13F"


def format_aum(aum_usd: float) -> tuple[str, float]:
    billions = aum_usd / 1_000_000_000.0
    if billions >= 1.0:
        return (f"${billions:.2f}B" if billions < 10 else f"${billions:.1f}B", round(billions, 2))
    millions = aum_usd / 1_000_000.0
    return (f"${millions:.1f}M", round(billions, 3))


def strip_ns(tag: str) -> str:
    return tag.split("}", 1)[-1] if "}" in tag else tag


def resolve_ticker(cusip: str, issuer_name: str, existing_by_name: dict[str, tuple[str, str]]) -> tuple[str, str, str]:
    c_up = cusip.strip().upper()
    if c_up in CUSIP_MAP:
        return CUSIP_MAP[c_up]

    # Never infer a tradeable ticker from an issuer name or a different share class.
    return ('CUSIP:' + c_up if c_up else 'UNMAPPED', issuer_name.strip(), 'Other')


def pick_infotable_xml(index_json: dict) -> str | None:
    items = index_json.get("directory", {}).get("item", [])
    xml_files = [
        str(it.get("name", ""))
        for it in items
        if str(it.get("name", "")).lower().endswith(".xml")
        and str(it.get("name", "")).lower() != "primary_doc.xml"
    ]
    if not xml_files:
        return None
    for name in xml_files:
        low = name.lower()
        if "infotable" in low or "info_table" in low or "table" in low:
            return name
    return xml_files[0]


def parse_infotable_xml(
    xml_bytes: bytes,
    filed_date: str,
    existing_holdings: list[dict] | None = None,
    top_n: int | None = None,
) -> dict | None:
    """
    Parse SEC 13F Information Table XML bytes.
    Returns aggregated equity-long summary dict or None if no valid holdings.
    """
    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError:
        return None

    # Determine whether values are reported in exact dollars (2023+) or thousands (pre-2023)
    try:
        fdate = dt.date.fromisoformat(filed_date)
        multiplier = 1.0 if fdate >= EXACT_DOLLAR_CUTOFF else 1000.0
    except ValueError:
        multiplier = 1.0

    existing_by_name: dict[str, tuple[str, str]] = {}
    existing_weight_by_ticker: dict[str, float] = {}
    for h in existing_holdings or []:
        tk = str(h.get("ticker", "")).strip()
        co = str(h.get("company", "")).strip().upper()
        sec = str(h.get("sector", "Other")).strip()
        if tk:
            existing_weight_by_ticker[tk] = float(h.get("weight", 0) or 0)
        if co:
            clean_co = re.sub(r"\b(INC|CORP|CO|LTD|PLC|CLASS [ABC])\b\.?", "", co).strip()
            if len(clean_co) >= 4:
                existing_by_name[clean_co] = (tk, sec)

    aggregated: dict[str, dict] = defaultdict(lambda: {"name": "", "value": 0.0, "shares": 0.0})
    options_count = 0

    for elem in root.iter():
        if strip_ns(elem.tag) != "infoTable":
            continue

        fields: dict[str, str] = {}
        shares_val = 0.0
        for child in elem:
            ctag = strip_ns(child.tag)
            if ctag == "shrsOrPrnAmt":
                for sub in child:
                    if strip_ns(sub.tag) == "sshPrnamt" and sub.text:
                        try:
                            shares_val = float(sub.text.replace(",", "").strip())
                        except ValueError:
                            shares_val = 0.0
            else:
                fields[ctag] = (child.text or "").strip()

        put_call = fields.get("putCall", "").upper()
        if put_call in {"PUT", "CALL"}:
            options_count += 1
            continue

        cusip = fields.get("cusip", "").upper()
        name = fields.get("nameOfIssuer", "")
        raw_val = fields.get("value", "0").replace(",", "").strip()
        try:
            value_usd = float(raw_val) * multiplier
        except ValueError:
            continue
        if value_usd <= 0 or not (cusip or name):
            continue

        key = cusip or name.upper()
        aggregated[key]["name"] = aggregated[key]["name"] or name
        aggregated[key]["value"] += value_usd
        aggregated[key]["shares"] += shares_val

    if not aggregated:
        return None

    total_usd = sum(v["value"] for v in aggregated.values())
    if total_usd <= 0:
        return None

    rows = sorted(aggregated.items(), key=lambda kv: kv[1]["value"], reverse=True)
    holdings_out: list[dict] = []
    used_weight = 0.0

    for cusip_key, info in rows[:top_n]:
        weight = round((info["value"] / total_usd) * 100.0, 8)
        if weight <= 0:
            continue
        tk, company, sector = resolve_ticker(cusip_key, info["name"], existing_by_name)
        prev_w = existing_weight_by_ticker.get(tk)
        is_new = prev_w is None and bool(existing_weight_by_ticker)
        holdings_out.append(
            {
                "ticker": tk,
                "company": company,
                "sector": sector,
                "weight": weight,
                "change": None,
                "isNew": False,
                "cusip": cusip_key if len(cusip_key) == 9 else "",
                "valueUSD": info["value"],
                "reportedSharesOrPrincipal": info["shares"],
            }
        )
        used_weight += weight

    remainder = round(100.0 - used_weight, 2)
    if top_n is not None and remainder > 0.05 and len(rows) > top_n:
        holdings_out.append(
            {
                "ticker": "OTHER",
                "company": f"Other ({len(rows) - top_n} positions)",
                "sector": "Other",
                "weight": remainder,
                "change": None,
                "isNew": False,
            }
        )

    aum_str, aum_billions = format_aum(total_usd)
    return {
        "aum": aum_str,
        "aumBillions": aum_billions,
        "totalHoldings": len(rows),
        "allHoldingsStored": top_n is None,
        "reportedValueMultiplier": multiplier,
        "optionsExcluded": options_count,
        "weightBasis": "reported non-option value",
        "longValueUSD": total_usd,
        "holdings": holdings_out,
    }


def load_existing() -> dict:
    if HOLDINGS_PATH.exists():
        try:
            data = json.loads(HOLDINGS_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("investors"), dict):
                return data
        except (OSError, json.JSONDecodeError) as exc:
            print(f"[warn] Failed to parse existing {HOLDINGS_PATH}: {exc}", file=sys.stderr)
    return {
        "updatedAt": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": "verified-seed + sec-edgar-13f-xml",
        "investors": {},
    }



def load_superinvestors(config_path: pathlib.Path = ENTITIES_CONFIG_PATH) -> list[dict]:
    """Load Superinvestor registry from config/entities.json with safe fallback."""
    if config_path.exists():
        try:
            raw = json.loads(config_path.read_text(encoding="utf-8"))
            items = raw.get("superinvestors") if isinstance(raw, dict) else None
            if isinstance(items, list) and items:
                out = []
                for e in items:
                    cik_raw = str(e.get("cik", "")).strip()
                    if not cik_raw or not e.get("id"):
                        continue
                    out.append({
                        "id": str(e["id"]).strip(),
                        "name": str(e.get("name", e["id"])).strip(),
                        "firm": str(e.get("firm", "")).strip(),
                        "cik": cik_raw.zfill(10),
                        "status": str(e.get("status", "active")).strip().lower(),
                        "note": str(e.get("note", "")).strip(),
                        "filerLabel": str(e.get("filerLabel", "")).strip(),
                    })
                if out:
                    return out
        except Exception as exc:
            print(f"[warn] Failed to parse {config_path}: {exc}; using built-in fallback", file=sys.stderr)
    return [
        {"id": eid, "name": name, "firm": firm, "cik": cik, "status": "archived" if eid == "scion" else "active", "note": "", "filerLabel": ""}
        for eid, name, firm, cik in SUPERINVESTOR_CIKS
    ]


def check_13f_health(
    submissions: dict,
    today: dt.date | None = None,
    stale_days: int = STALE_DAYS_THRESHOLD,
) -> tuple[bool, str]:
    """Return (is_stale, reason) if newest 13F* is 13F-NT or latest 13F-HR is older than stale_days."""
    ref_today = today or dt.date.today()
    recent = submissions.get("filings", {}).get("recent", {})
    forms = recent.get("form", [])
    filing_dates = recent.get("filingDate", [])

    newest_13f_form = None
    newest_13f_date = None
    latest_hr_date = None

    for idx, form in enumerate(forms):
        f_upper = str(form or "").upper().strip()
        fdate_str = filing_dates[idx] if idx < len(filing_dates) else ""
        if f_upper.startswith("13F"):
            if newest_13f_form is None:
                newest_13f_form = f_upper
                newest_13f_date = fdate_str
        if f_upper in ("13F-HR", "13F-HR/A") and latest_hr_date is None and fdate_str:
            latest_hr_date = fdate_str
        if newest_13f_form is not None and latest_hr_date is not None:
            break

    if newest_13f_form in ("13F-NT", "13F-NT/A"):
        return True, f"Newest 13F filing is {newest_13f_form} ({newest_13f_date or 'unknown date'}) — holdings may be filed under a parent/successor CIK"

    if not latest_hr_date:
        return True, "No 13F-HR filing found in recent EDGAR submissions"

    try:
        filed_dt = dt.date.fromisoformat(latest_hr_date[:10])
    except ValueError:
        return False, ""

    age_days = (ref_today - filed_dt).days
    if age_days > stale_days:
        return True, f"Latest 13F-HR is {age_days} days old (filed {latest_hr_date}; threshold {stale_days}d)"

    return False, ""


def emit_gh_warning(name: str, cik10: str, reason: str) -> None:
    print(f"::warning title=13F CIK Check::{name} ({cik10}): {reason}")


def find_latest_13f(submissions: dict) -> tuple[str, str, str] | None:
    recent = submissions.get("filings", {}).get("recent", {})
    forms = recent.get("form", [])
    filing_dates = recent.get("filingDate", [])
    report_dates = recent.get("reportDate", [])
    accessions = recent.get("accessionNumber", [])

    for idx, form in enumerate(forms):
        if form == "13F-HR":
            acc = accessions[idx] if idx < len(accessions) else ""
            fdate = filing_dates[idx] if idx < len(filing_dates) else ""
            rdate = report_dates[idx] if idx < len(report_dates) else fdate
            if acc and fdate and rdate and idx < len(report_dates):
                return (acc, fdate, rdate)
    return None


def previous_quarter_filing(submissions: dict, report_date: str) -> str | None:
    current = dt.date.fromisoformat(report_date)
    quarter_start = current.replace(month=((current.month - 1) // 3) * 3 + 1, day=1)
    previous = (quarter_start - dt.timedelta(days=1)).isoformat()
    recent = submissions.get("filings", {}).get("recent", {})
    for form, date, accession in zip(recent.get("form", []), recent.get("reportDate", []),
                                    recent.get("accessionNumber", [])):
        if form == "13F-HR" and date == previous and accession:
            return accession
    return None


def apply_quarter_comparison(current: dict, previous: dict) -> None:
    # Compare reported portfolio weights by security, independent of ticker mappings.
    weights = {h["cusip"]: h["weight"] for h in previous["holdings"] if h.get("cusip")}
    for holding in current["holdings"]:
        cusip = holding.get("cusip")
        if not cusip:
            continue
        weight = weights.get(cusip)
        if weight and weight > 0:
            holding["change"] = round((holding["weight"] / weight - 1) * 100, 4)
        elif previous.get("allHoldingsStored") and cusip not in weights:
            holding["isNew"] = True


def select_figi_ticker(result: dict) -> str | None:
    """Accept only unambiguous US listed equity symbols."""
    candidates = set()
    for item in result.get("data", []):
        if item.get("exchCode") != "US" or item.get("marketSector") != "Equity":
            continue
        if item.get("securityType2") not in {"Common Stock", "Depositary Receipt", "ETP", "REIT", "Preferred Stock"} and item.get("securityType") not in {"Common Stock", "ADR", "GDR", "ETF", "REIT", "Preferred Stock"}:
            continue
        ticker = str(item.get("ticker", "")).upper().replace("/", ".")
        if re.fullmatch(r"[A-Z][A-Z0-9.-]{0,14}", ticker):
            candidates.add(ticker)
    return next(iter(candidates)) if len(candidates) == 1 else None


def enrich_cusips(investors: dict, cache: dict) -> None:
    rows = [h for inv in investors.values()
            if inv.get("verificationStatus") == "xml_parsed"
            for h in inv.get("holdings", []) if h.get("ticker", "").startswith("CUSIP:")]
    ids = sorted({h["cusip"] for h in rows if re.fullmatch(r"[A-Z0-9]{9}", h.get("cusip", ""))})
    now = dt.datetime.now(dt.timezone.utc).date()
    def fresh(c):
        try:
            return (now - dt.date.fromisoformat(cache[c]["checked"])).days < (30 if cache[c].get("ticker") else 7)
        except (KeyError, ValueError, TypeError):
            return False
    pending = [c for c in ids if not fresh(c)]
    # On registration, publish all positions with cached mappings first.
    # Weekly and manual runs complete the remaining external lookups.
    if os.getenv("GURUMAP_REGISTRY_SYNC") == "true":
        weights = defaultdict(float)
        for h in rows:
            weights[h.get("cusip")] += h["weight"]
        pending = sorted(pending, key=weights.get, reverse=True)[:30]
    key = os.getenv("OPENFIGI_API_KEY", "")
    batch_size = 100 if key else 10
    headers = {"Content-Type": "application/json"}
    if key:
        headers["X-OPENFIGI-APIKEY"] = key
    for i in range(0, len(pending), batch_size):
        batch = pending[i:i+batch_size]
        jobs = [{"idType": "ID_CINS" if c[0].isalpha() else "ID_CUSIP",
                 "idValue": c, "exchCode": "US", "marketSecDes": "Equity"} for c in batch]
        req = urllib.request.Request("https://api.openfigi.com/v3/mapping",
                                     data=json.dumps(jobs).encode(), headers=headers)
        for attempt in range(3):
            try:
                with urllib.request.urlopen(req, timeout=30) as response:
                    results = json.load(response)
                if not isinstance(results, list) or len(results) != len(batch):
                    raise ValueError("Unexpected OpenFIGI response")
                for c, result in zip(batch, results):
                    if isinstance(result, dict) and ("data" in result or "warning" in result):
                        cache[c] = {"ticker": select_figi_ticker(result), "checked": now.isoformat()}
                break
            except urllib.error.HTTPError as exc:
                if exc.code == 429 or exc.code >= 500:
                    time.sleep(min(65, int(exc.headers.get("Retry-After", "60")) if str(exc.headers.get("Retry-After", "")).isdigit() else 60))
                else:
                    print(f"[warn] OpenFIGI HTTP {exc.code}")
                    break
            except (OSError, ValueError) as exc:
                print(f"[warn] OpenFIGI: {exc}")
                time.sleep(2 ** attempt)
        time.sleep(0.3 if key else 2.6)
    for inv in investors.values():
        if inv.get("verificationStatus") != "xml_parsed":
            continue
        holdings = inv.get("holdings", [])
        used = {h["ticker"] for h in holdings if not h.get("ticker", "").startswith("CUSIP:")}
        for h in holdings:
            c = h.get("cusip", "")
            ticker = cache.get(c, {}).get("ticker") if fresh(c) else None
            if h.get("ticker", "").startswith("CUSIP:") and ticker and ticker not in used:
                h["ticker"] = ticker
                h["tickerSource"] = "OpenFIGI"
                used.add(ticker)
        inv["mappedWeightPct"] = round(sum(h["weight"] for h in holdings if not h["ticker"].startswith("CUSIP:") and h["ticker"] not in {"OTHER", "UNMAPPED"}), 4)


def validate_value_units(investors: dict) -> None:
    """Flag likely thousand-dollar filings using independent same-quarter CUSIP prices.
    Preserve reported values; record a suspected scale anomaly without correction.
    """
    from statistics import median
    peers = defaultdict(list)
    for key, inv in investors.items():
        if inv.get("verificationStatus") != "xml_parsed":
            continue
        for h in inv.get("holdings", []):
            if h.get("cusip") and h.get("reportedSharesOrPrincipal", 0) > 0 and h.get("valueUSD", 0) > 0:
                peers[(inv.get("reportDate"), h["cusip"])].append(
                    (key, h.get("reportedValueUSD", h["valueUSD"]) / h["reportedSharesOrPrincipal"]))
    for key, inv in investors.items():
        if inv.get("verificationStatus") != "xml_parsed" or inv.get("reportedValueMultiplier") != 1:
            continue
        ratios = []
        for h in inv.get("holdings", []):
            shares = h.get("reportedSharesOrPrincipal", 0)
            raw = h.get("reportedValueUSD", h.get("valueUSD", 0))
            if not shares or not raw or not h.get("cusip"):
                continue
            refs = [p for k, p in peers[(inv.get("reportDate"), h["cusip"])] if k != key]
            if refs:
                ratios.append(median(refs) / (raw / shares))
        matches = sum(980 <= r <= 1020 for r in ratios)
        if len(ratios) >= 5 and matches / len(ratios) >= 0.9:
            inv["valueUnitValidation"] = {"status": "suspected_thousands", "matchedPositions": matches,
                                          "comparedPositions": len(ratios), "medianRatio": round(median(ratios), 3)}
            print(f"[warn] {key}: likely thousand-dollar reporting; {matches}/{len(ratios)} same-quarter comparisons")
        elif inv.get("valueUnitValidation", {}).get("status") != "suspected_thousands":
            inv["valueUnitValidation"] = {"status": "no_scale_anomaly_detected" if len(ratios) >= 5 else "insufficient_peers",
                                          "comparedPositions": len(ratios)}



def sector_from_sic(sic: str) -> str:
    """Conservative SIC-to-GuruMap approximation, not official GICS."""
    if not re.fullmatch(r"\d{4}", str(sic)):
        return "Other"
    n = int(sic)
    if n in {6324,2833,2834,2835,2836,3841,3842,3843,3844,3845,3851,5047,5122,5912} or 8000 <= n < 8100:
        return "Healthcare"
    if n in {7370,7371,7372,7373,7374,7375,7376,7377,7378,7379,3570,3571,3572,3575,3576,3577,3578,3579,3670,3672,3674,3675,3676,3677,3678,3679,5065}:
        return "Technology"
    if 4800 <= n < 4900 or 7800 <= n < 7900 or n in {7311,7312,7319}:
        return "Communication Services"
    if 1300 <= n < 1400 or 2900 <= n < 3000:
        return "Energy"
    if 4910 <= n < 4950 or n == 4971:
        return "Utilities"
    if 6000 <= n < 6400 or 6500 > n >= 6400 or 6700 <= n < 6780 and n not in {6722,6726,6798}:
        return "Financials"
    if 6500 <= n < 6600 or n == 6798:
        return "Real Estate"
    if 1000 <= n < 1300 or 1400 <= n < 1500 or 2600 <= n < 2700 or 3300 <= n < 3400:
        return "Materials"
    if 2000 <= n < 2200 or 5400 <= n < 5500:
        return "Consumer Staples"
    if 2300 <= n < 2400 or 3710 <= n < 3720 or 5600 <= n < 5800 or 5800 <= n < 5900 or 7000 <= n < 7100:
        return "Consumer Discretionary"
    if n in {1520, 1521, 1522, 1530, 1531}:
        return "Consumer Discretionary"
    if 1500 <= n < 1800 or 4000 <= n < 4800 or 4950 <= n < 4970:
        return "Industrials"
    return "Other"


def enrich_sectors(investors: dict, cache: dict, user_agent: str) -> None:
    """Resolve exact ticker/CIK matches, cache results, retain unknowns."""
    # Recompute cached classifications from raw SIC without another API call.
    for entry in cache.values():
        if entry.get("sic") and entry.get("tickerConfirmed", entry.get("sector") != "Other"):
            entry["sector"] = sector_from_sic(entry["sic"])
    rows = [h for inv in investors.values() if inv.get("verificationStatus") == "xml_parsed"
            for h in inv.get("holdings", []) if (h.get("sector") == "Other" or h.get("sectorSource") == "SEC SIC (GuruMap mapping)")
            and re.fullmatch(r"[A-Z][A-Z0-9.-]{0,14}", h.get("ticker", ""))
            and h["ticker"] not in {"OTHER", "UNMAPPED", "CASH"}]
    now = dt.datetime.now(dt.timezone.utc).date()
    def fresh(t):
        try:
            return 0 <= (now - dt.date.fromisoformat(cache[t]["checked"])).days < (90 if cache[t]["sector"] != "Other" else 7)
        except (KeyError, ValueError, TypeError):
            return False
    pending = sorted({h["ticker"] for h in rows if not fresh(h["ticker"])})
    if os.getenv("GURUMAP_REGISTRY_SYNC") == "true":
        pending = pending[:30]
    if pending:
        try:
            registry = http_get_json("https://www.sec.gov/files/company_tickers.json", user_agent)
            lookup = defaultdict(set)
            for item in registry.values():
                lookup[str(item["ticker"]).upper().replace("-", ".")].add(str(int(item["cik_str"])).zfill(10))
            time.sleep(REQUEST_DELAY_SEC)
            profiles = {}
            for ticker in pending:
                ids = lookup.get(ticker.replace("-", "."), set())
                if len(ids) != 1:
                    cache[ticker] = {"sector": "Other", "checked": now.isoformat()}
                    continue
                cik = next(iter(ids))
                try:
                    if cik not in profiles:
                        profiles[cik] = http_get_json(f"https://data.sec.gov/submissions/CIK{cik}.json", user_agent)
                    profile = profiles[cik]
                    sic = str(profile.get("sic", ""))
                    confirmed = ticker.replace("-", ".") in {str(t).upper().replace("-", ".") for t in profile.get("tickers", [])}
                    sector = sector_from_sic(sic) if confirmed else "Other"
                    cache[ticker] = {"sector": sector, "sic": sic, "cik": cik, "tickerConfirmed": confirmed, "checked": now.isoformat()}
                except (OSError, ValueError) as exc:
                    print(f"[warn] Sector lookup {ticker}: {exc}")
                    if isinstance(exc, urllib.error.HTTPError) and exc.code in {403, 429}:
                        break
                finally:
                    time.sleep(REQUEST_DELAY_SEC)
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
            print(f"[warn] SEC sector registry: {exc}")
    for h in rows:
        entry = cache.get(h["ticker"], {})
        if h.get("sectorSource") == "SEC SIC (GuruMap mapping)" and h.get("sectorSic"):
            h["sector"] = sector_from_sic(h["sectorSic"])
        if entry.get("sector") and entry["sector"] != "Other":
            h["sector"] = entry["sector"]
            h["sectorSource"] = "SEC SIC (GuruMap mapping)"
            h["sectorSic"] = entry["sic"]
    # Explicit issuer exceptions to broad SIC categories; align with UI taxonomy.
    overrides = {"MOH":"Healthcare","HUM":"Healthcare","SPCX":"Industrials","TEM":"Healthcare","RBLX":"Communication Services","BIDU":"Communication Services","CTRI":"Industrials","LNG":"Energy","CORZ":"Technology","VRT":"Industrials","TTWO":"Communication Services"}
    for inv in investors.values():
        for h in inv.get("holdings", []):
            if h.get("ticker") in overrides:
                h["sector"] = overrides[h["ticker"]]
                h["sectorSource"] = "GuruMap issuer override"
        if inv.get("verificationStatus") == "xml_parsed":
            inv["sectorCoveragePct"] = round(sum(h["weight"] for h in inv.get("holdings", []) if h.get("sector") not in {None, "", "Other"}), 4)


def main() -> int:
    doc = load_existing()
    investors_map: dict = doc.setdefault("investors", {})
    user_agent = get_user_agent()
    updated_count = 0
    parsed_count = 0
    active_failures = []
    archived_failures = []

    entities = load_superinvestors()
    today_utc = dt.datetime.now(dt.timezone.utc).date()

    for ent in entities:
        investor_id = ent["id"]
        name = ent["name"]
        firm = ent["firm"]
        cik10 = ent["cik"]
        is_archived = ent.get("status") == "archived"
        failures = archived_failures if is_archived else active_failures
        try:
            sub = http_get_json(f"https://data.sec.gov/submissions/CIK{cik10}.json", user_agent)
            time.sleep(REQUEST_DELAY_SEC)

            is_stale, stale_reason = (False, "")
            if not is_archived:
                is_stale, stale_reason = check_13f_health(sub, today=today_utc)
                if is_stale:
                    emit_gh_warning(name, cik10, stale_reason)

            latest = find_latest_13f(sub)
            if not latest:
                failures.append(f"{name}: no 13F-HR found in recent filings")
                print(f"[skip] {name}: no 13F-HR found in recent filings")
                continue

            acc, filed_date, report_date = latest
            existing_entry = investors_map.get(investor_id, {})
            cik_int = str(int(cik10))
            acc_nodashes = acc.replace("-", "")

            idx_url = f"https://www.sec.gov/Archives/edgar/data/{cik_int}/{acc_nodashes}/index.json"
            index_json = http_get_json(idx_url, user_agent)
            time.sleep(REQUEST_DELAY_SEC)

            xml_name = pick_infotable_xml(index_json)
            if not xml_name:
                failures.append(f"{name}: missing information table XML")
                print(f"[skip] {name}: no information table XML in {acc}")
                continue

            xml_url = f"https://www.sec.gov/Archives/edgar/data/{cik_int}/{acc_nodashes}/{xml_name}"
            xml_bytes = http_get_bytes(xml_url, user_agent, "application/xml,text/xml")
            time.sleep(REQUEST_DELAY_SEC)

            parsed = parse_infotable_xml(xml_bytes, filed_date, existing_entry.get("holdings"))
            if not parsed or not parsed.get("holdings"):
                failures.append(f"{name}: empty information table")
                print(f"[warn] {name}: XML parsed empty; preserving existing entry")
                continue

            prior_acc = previous_quarter_filing(sub, report_date)
            if prior_acc:
                try:
                    prior_base = f"https://www.sec.gov/Archives/edgar/data/{cik_int}/{prior_acc.replace('-', '')}"
                    prior_index = http_get_json(f"{prior_base}/index.json", user_agent)
                    time.sleep(REQUEST_DELAY_SEC)
                    prior_file = pick_infotable_xml(prior_index)
                    if prior_file:
                        prior_xml = http_get_bytes(f"{prior_base}/{prior_file}", user_agent, "application/xml,text/xml")
                        time.sleep(REQUEST_DELAY_SEC)
                        previous = parse_infotable_xml(prior_xml, report_date, None)
                        if previous:
                            apply_quarter_comparison(parsed, previous)
                except (OSError, ValueError, ET.ParseError) as exc:
                    print(f"[warn] {name}: previous quarter not comparable ({exc})")

            entry_payload = {
                "name": name,
                "firm": firm,
                "quarter": quarter_label_from_date(report_date),
                "filedDate": filed_date,
                "reportDate": report_date,
                "accessionNumber": acc,
                "cik": cik10,
                "filingType": "13F-HR",
                "verificationStatus": "xml_parsed",
                "informationTableUrl": xml_url,
                "reportedFilerName": sub.get("name", ""),
                "sourceUrl": f"https://www.sec.gov/Archives/edgar/data/{cik_int}/{acc_nodashes}/{acc}-index.htm",
                "status": ent.get("status", "active"),
                "stale": bool(is_stale),
                **({"staleReason": stale_reason} if is_stale and stale_reason else {}),
                **({"filerLabel": ent["filerLabel"]} if ent.get("filerLabel") else {}),
                **({"note": ent["note"]} if ent.get("note") else {}),
                **parsed,
            }
            investors_map[investor_id] = entry_payload
            parsed_count += 1
            updated_count += 1
            print(f"[ok] {name}: {parsed['totalHoldings']} equity longs, {parsed['aum']} ({quarter_label_from_date(report_date)})")
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError) as exc:
            failures.append(f"{name}: {type(exc).__name__}")
            print(f"[warn] Skipped {name} ({cik10}): {exc}", file=sys.stderr)
            time.sleep(REQUEST_DELAY_SEC)

    # Fail closed: never publish a mixed snapshot after an active filer fails.
    # Archived failures are logged but do not block active data updates.
    for failure in archived_failures:
        print(f"[warn] Archived filer: {failure}", file=sys.stderr)
    if active_failures or not parsed_count:
        for failure in active_failures:
            print(f"[error] Active filer: {failure}", file=sys.stderr)
        print("[error] Incomplete 13F sync; preserving previous holdings.json unchanged.", file=sys.stderr)
        return 1

    if updated_count > 0:
        validate_value_units(investors_map)
        enrich_cusips(investors_map, doc.setdefault("cusipMappingCache", {}))
        enrich_sectors(investors_map, doc.setdefault("sectorCache", {}), user_agent)
        doc["source"] = "SEC XML parsed where marked; other snapshots unverified"
        doc["updatedAt"] = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        HOLDINGS_PATH.parent.mkdir(parents=True, exist_ok=True)
        HOLDINGS_PATH.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"[updated] Synced {updated_count} investor(s) into {HOLDINGS_PATH}")
    else:
        print("[info] No investors updated; preserving existing data/holdings.json unchanged.")

    return 0 if parsed_count else 1


if __name__ == "__main__":
    raise SystemExit(main())

