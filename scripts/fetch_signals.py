#!/usr/bin/env python3
"""
Fetch recent SEC EDGAR filings for GuruMap's 13 Superinvestors and merge them
cleanly into data/signals.json without wiping existing verified seed items.

Zero external dependencies (Python 3.12+ stdlib only).
"""

from __future__ import annotations

import datetime as dt
import json
import os
import pathlib
import sys
import time
import urllib.error
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
SIGNALS_PATH = ROOT / "data" / "signals.json"
ENTITIES_CONFIG_PATH = ROOT / "config" / "entities.json"

MAX_SIGNALS = 40
REQUEST_DELAY_SEC = 0.2
LOOKBACK_DAYS = 180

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
    ("oaktree", "Howard Marks", "Oaktree Capital", "0001001085"),
    ("baupost", "Seth Klarman", "Baupost Group", "0001061768"),
    ("tigerglobal", "Chase Coleman", "Tiger Global", "0001167483"),
    ("thirdpoint", "Dan Loeb", "Third Point", "0001040273"),
    ("thiel", "Peter Thiel", "Thiel Macro LLC", "0001562087"),
]

TARGET_FORMS = {
    "13F-HR": ("13D/13G", "Added", "Quarterly 13F-HR"),
    "13F-HR/A": ("13D/13G", "Added", "Amended 13F-HR/A"),
    "SC 13D": ("13D/13G", "New Buy", "Activist 13D (>5%)"),
    "SC 13D/A": ("13D/13G", "Added", "Amended 13D/A"),
    "SC 13G": ("13D/13G", "New Buy", "Passive 13G (>5%)"),
    "SC 13G/A": ("13D/13G", "Added", "Amended 13G/A"),
    "4": ("Form 4", "Added", "Insider Form 4"),
}



def load_superinvestors(config_path: pathlib.Path = ENTITIES_CONFIG_PATH) -> list[dict]:
    """Load Superinvestor registry from config/entities.json with safe fallback."""
    if config_path.exists():
        try:
            raw = json.loads(config_path.read_text(encoding="utf-8"))
            items = raw.get("superinvestors") if isinstance(raw, dict) else None
            if isinstance(items, list) and items:
                return [
                    {
                        "id": str(e["id"]).strip(),
                        "name": str(e.get("name", e["id"])).strip(),
                        "firm": str(e.get("firm", "")).strip(),
                        "cik": str(e.get("cik", "")).strip().zfill(10),
                        "status": str(e.get("status", "active")).strip().lower(),
                    }
                    for e in items if e.get("id") and e.get("cik")
                ]
        except Exception as exc:
            print(f"[warn] Failed to parse {config_path}: {exc}; using built-in fallback", file=sys.stderr)
    return [
        {"id": eid, "name": name, "firm": firm, "cik": cik, "status": "archived" if eid == "scion" else "active"}
        for eid, name, firm, cik in SUPERINVESTOR_CIKS
    ]


def get_user_agent() -> str:
    return os.environ.get(
        "SEC_USER_AGENT",
        "GuruMap/1.0 (https://jae-hur-01.github.io/gurumap/)",
    ).strip()


def format_display_date(iso_date: str) -> str:
    try:
        d = dt.date.fromisoformat(iso_date)
        return d.strftime("%b %-d, %Y")
    except ValueError:
        return iso_date


def parse_sort_key(signal: dict) -> str:
    raw = str(signal.get("dateISO") or "").strip()
    if len(raw) >= 10:
        return raw[:10]
    rel = str(signal.get("relativeDate") or "").strip()
    for fmt in ("%b %d, %Y", "%B %d, %Y"):
        try:
            return dt.datetime.strptime(rel, fmt).date().isoformat()
        except ValueError:
            continue
    return "1970-01-01"


def load_existing() -> dict:
    if SIGNALS_PATH.exists():
        try:
            data = json.loads(SIGNALS_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("signals"), list):
                return data
        except (OSError, json.JSONDecodeError) as exc:
            print(f"[warn] Failed to parse existing {SIGNALS_PATH}: {exc}", file=sys.stderr)
    return {
        "updatedAt": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": "verified-seed + github-actions",
        "signals": [],
    }


def fetch_edgar_submissions(cik10: str, user_agent: str) -> dict:
    url = f"https://data.sec.gov/submissions/CIK{cik10}.json"
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": user_agent,
            "Accept": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def extract_recent_signals(
    investor_id: str,
    investor_name: str,
    firm: str,
    cik10: str,
    payload: dict,
    cutoff_date: dt.date,
) -> list[dict]:
    recent = payload.get("filings", {}).get("recent", {})
    forms = recent.get("form", [])
    filing_dates = recent.get("filingDate", [])
    accessions = recent.get("accessionNumber", [])
    primary_docs = recent.get("primaryDocument", [])
    report_dates = recent.get("reportDate", [])

    cik_int = str(int(cik10))
    out: list[dict] = []

    for idx, form in enumerate(forms):
        if form not in TARGET_FORMS:
            continue
        fdate = filing_dates[idx] if idx < len(filing_dates) else ""
        if not fdate:
            continue
        try:
            if dt.date.fromisoformat(fdate) < cutoff_date:
                continue
        except ValueError:
            continue

        acc = accessions[idx] if idx < len(accessions) else ""
        acc_nodashes = acc.replace("-", "")
        pdoc = primary_docs[idx] if idx < len(primary_docs) else ""
        rdate = report_dates[idx] if idx < len(report_dates) else ""
        if not acc_nodashes:
            continue

        if pdoc:
            filing_url = f"https://www.sec.gov/Archives/edgar/data/{cik_int}/{acc_nodashes}/{pdoc}"
        else:
            filing_url = f"https://www.sec.gov/Archives/edgar/data/{cik_int}/{acc_nodashes}/{acc}-index.htm"

        tier, action, form_label = TARGET_FORMS[form]
        ticker = "13F" if form.startswith("13F") else ("FORM4" if form == "4" else "13D/G")
        period_note = f" (period ended {rdate})" if rdate else ""

        out.append(
            {
                "id": f"edgar-{investor_id}-{acc_nodashes}",
                "investorId": investor_id,
                "ticker": ticker,
                "action": action,
                "tier": tier,
                "deltaWeight": 0,
                "headline": f"{firm} filed SEC Form {form}{period_note} with EDGAR.",
                "source": f"SEC EDGAR · Form {form}",
                "relativeDate": format_display_date(fdate),
                "dateISO": fdate,
                "impactNote": form_label,
                "url": filing_url,
                "linkLabel": "SEC Filing",
            }
        )
        if len(out) >= 2:
            break

    return out


def merge_signals(existing: list[dict], fetched: list[dict], max_items: int = MAX_SIGNALS) -> list[dict]:
    seen_ids: set[str] = set()
    seen_urls: set[str] = set()
    merged: list[dict] = []

    for item in existing + fetched:
        if not isinstance(item, dict):
            continue
        sig_id = str(item.get("id") or "").strip()
        sig_url = str(item.get("url") or "").strip()
        if sig_id and sig_id in seen_ids:
            continue
        if sig_url and sig_url in seen_urls and sig_id.startswith("edgar-"):
            continue
        if sig_id:
            seen_ids.add(sig_id)
        if sig_url:
            seen_urls.add(sig_url)
        merged.append(item)

    merged.sort(key=parse_sort_key, reverse=True)
    return merged[:max_items]


def main() -> int:
    existing_doc = load_existing()
    existing_signals = existing_doc.get("signals", [])
    user_agent = get_user_agent()
    cutoff = dt.date.today() - dt.timedelta(days=LOOKBACK_DAYS)

    fetched: list[dict] = []
    successes = 0

    for ent in load_superinvestors():
        investor_id, name, firm, cik10 = ent["id"], ent["name"], ent["firm"], ent["cik"]
        if ent.get("status") == "archived":
            print(f"[skip] {name} ({cik10}): archived entity")
            continue
        try:
            payload = fetch_edgar_submissions(cik10, user_agent)
            items = extract_recent_signals(investor_id, name, firm, cik10, payload, cutoff)
            fetched.extend(items)
            successes += 1
            print(f"[ok] {name} ({cik10}): {len(items)} recent filing(s)")
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError) as exc:
            print(f"[warn] Skipped {name} ({cik10}): {exc}", file=sys.stderr)
        time.sleep(REQUEST_DELAY_SEC)

    if successes == 0 and existing_signals:
        print("[info] No EDGAR endpoints reachable; preserving existing data/signals.json unchanged.")
        return 0

    merged = merge_signals(existing_signals, fetched)
    updated_doc = {
        "updatedAt": existing_doc.get("updatedAt", ""),
        "source": "verified-seed + github-actions",
        "signals": merged,
    }

    if merged != existing_signals:
        updated_doc["updatedAt"] = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        SIGNALS_PATH.parent.mkdir(parents=True, exist_ok=True)
        SIGNALS_PATH.write_text(json.dumps(updated_doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"[updated] Wrote {len(merged)} signals to {SIGNALS_PATH}")
    else:
        print(f"[unchanged] No new filings beyond existing {len(existing_signals)} signals.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
