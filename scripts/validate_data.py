#!/usr/bin/env python3
"""
GuruMap Automated Data Validation Script (pure Python stdlib).
Checks JSON schema, ISO dates, duplicate tickers, weight sums,
filing classifications, and missing share prices across data/*.json.
"""
from __future__ import annotations

import datetime as dt
import json
import pathlib
import sys
from collections import Counter

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
VALID_TIERS = {"13F-HR", "Schedule 13D", "Schedule 13G", "Form 4", "Congressional PTR", "News"}
CONGRESS_IDS = {"pelosi", "tuberville", "khanna", "crenshaw", "gottheimer"}


def check_iso_date(val: str) -> bool:
    if not val:
        return False
    try:
        dt.date.fromisoformat(val[:10])
        return True
    except ValueError:
        return False


def validate_holdings(path: pathlib.Path, warnings: list[str], errors: list[str]) -> None:
    if not path.exists():
        warnings.append(f"[skip] {path.name} not found")
        return
    doc = json.loads(path.read_text(encoding="utf-8"))
    investors = doc.get("investors", {})
    if not isinstance(investors, dict) or not investors:
        errors.append(f"{path.name}: missing or empty 'investors' map")
        return
    for eid, info in investors.items():
        if info.get("verificationStatus") == "xml_parsed":
            for key in ("cik", "accessionNumber", "reportDate", "filedDate", "sourceUrl", "informationTableUrl", "reportedFilerName"):
                if not info.get(key):
                    errors.append(f"{path.name}/{eid}: XML provenance missing {key}")
            if not check_iso_date(info.get("reportDate", "")) or not check_iso_date(info.get("filedDate", "")):
                errors.append(f"{path.name}/{eid}: invalid filing dates")
            elif info["reportDate"] > info["filedDate"]:
                errors.append(f"{path.name}/{eid}: report date after filing date")
        else:
            warnings.append(f"{path.name}/{eid}: unverified snapshot")
        holdings = info.get("holdings", [])
        if not isinstance(holdings, list):
            errors.append(f"{path.name}/{eid}: 'holdings' is not a list")
            continue
        tickers = [str(h.get("ticker", "")).upper() for h in holdings]
        dups = [t for t, c in Counter(tickers).items() if t and c > 1]
        if dups:
            errors.append(f"{path.name}/{eid}: duplicate tickers {dups}")
        wsum = sum(float(h.get("weight", 0) or 0) for h in holdings)
        if holdings and not (50.0 <= wsum <= 105.0):
            warnings.append(f"{path.name}/{eid}: partial/unusual weight sum {wsum:.1f}% (label as Top Holdings if partial)")
        fdate = info.get("filedDate") or info.get("reportDate") or ""
        if fdate and not check_iso_date(str(fdate)):
            warnings.append(f"{path.name}/{eid}: non-ISO filedDate '{fdate}'")


def validate_signals(path: pathlib.Path, warnings: list[str], errors: list[str]) -> None:
    if not path.exists():
        warnings.append(f"[skip] {path.name} not found")
        return
    doc = json.loads(path.read_text(encoding="utf-8"))
    signals = doc.get("signals", [])
    if not isinstance(signals, list):
        errors.append(f"{path.name}: 'signals' is not a list")
        return
    for s in signals:
        sid = s.get("id", "?")
        tier = str(s.get("tier", ""))
        src = str(s.get("source", "")).lower()
        inv_id = str(s.get("investorId", "")).lower()
        if tier not in VALID_TIERS:
            warnings.append(f"{path.name}/{sid}: legacy/unexpected tier '{tier}'")
        if tier == "13D/13G" and "13f" in src:
            errors.append(f"{path.name}/{sid}: 13F filing misclassified as 13D/13G")
        if tier == "Form 4" and (inv_id in CONGRESS_IDS or "ptr" in src):
            errors.append(f"{path.name}/{sid}: Congressional PTR misclassified as Form 4")
        if s.get("dateISO") and not check_iso_date(str(s["dateISO"])):
            errors.append(f"{path.name}/{sid}: invalid dateISO '{s['dateISO']}'")


def validate_returns(path: pathlib.Path, warnings: list[str], errors: list[str]) -> None:
    if not path.exists():
        warnings.append(f"[skip] {path.name} not found")
        return
    doc = json.loads(path.read_text(encoding="utf-8"))
    tickers = doc.get("tickers", {})
    if not isinstance(tickers, dict):
        errors.append(f"{path.name}: 'tickers' is not a dict")
        return
    missing_price = [k for k, v in tickers.items() if isinstance(v, dict) and v.get("price") is None]
    if missing_price:
        warnings.append(f"{path.name}: {len(missing_price)}/{len(tickers)} tickers missing 'price' (run fetch_returns.py for live closes)")
    if doc.get("isEstimate") is True:
        warnings.append(f"{path.name}: marked isEstimate=true (UI should show 'Mixed / Estimated')")


def validate_media(path: pathlib.Path, warnings: list[str], errors: list[str]) -> None:
    if not path.exists():
        warnings.append(f"[skip] {path.name} not found")
        return
    doc = json.loads(path.read_text(encoding="utf-8"))
    entities = doc.get("entities", {})
    if not isinstance(entities, dict):
        errors.append(f"{path.name}: 'entities' is not a dict")
        return
    for eid, info in entities.items():
        hs = info.get("holdings", [])
        if isinstance(hs, list) and hs:
            tickers = [str(h.get("ticker", "")).upper() for h in hs]
            dups = [t for t, c in Counter(tickers).items() if t and c > 1]
            if dups:
                errors.append(f"{path.name}/{eid}: duplicate tickers {dups}")


def main() -> int:
    data_dir = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else DATA_DIR
    warnings: list[str] = []
    errors: list[str] = []

    validate_holdings(data_dir / "holdings.json", warnings, errors)
    validate_signals(data_dir / "signals.json", warnings, errors)
    if (data_dir / "returns.json").exists():
        errors.append("Public returns.json must remain absent while market data is paused")
    validate_media(data_dir / "media_holdings.json", warnings, errors)

    print(f"=== GuruMap Data Validation ({data_dir}) ===")
    for w in warnings:
        print("WARN:", w)
    for e in errors:
        print("ERROR:", e)
    print(f"Summary: {len(errors)} error(s), {len(warnings)} warning(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
