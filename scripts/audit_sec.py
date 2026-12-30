"""Cross-check the match archive against EDGAR, independently of feed selection."""
import datetime as dt
import json
import os
import pathlib
import re
import time
import urllib.request
import xml.etree.ElementTree as ET

from fetch_signals import ROOT, LOOKBACK_DAYS, get_user_agent, parse_activity

TIERS = {"4": "Form 4", "SCHEDULE 13D": "Schedule 13D", "SCHEDULE 13G": "Schedule 13G"}


def read_sec(url):
    request = urllib.request.Request(url, headers={"User-Agent": get_user_agent()})
    for attempt in range(3):
        time.sleep(0.25 if not attempt else 3 * attempt)
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                raw = response.read(4_000_001)
            if len(raw) > 4_000_000:
                raise ValueError("response too large")
            return raw
        except OSError:
            if attempt == 2:
                raise


def filings(entity, cutoff, read):
    cik = str(entity["cik"]).zfill(10)
    recent = json.loads(read(f"https://data.sec.gov/submissions/CIK{cik}.json"))
    if int(recent["cik"]) != int(cik):
        raise ValueError("CIK mismatch")
    table = recent["filings"]["recent"]
    if not table["form"] or (len(table["form"]) >= 1000 and min(table["filingDate"]) > cutoff):
        raise ValueError("incomplete submission window")
    fields = ("form", "filingDate", "accessionNumber", "primaryDocument")
    for form, date, accession, document in zip(*(table[f] for f in fields), strict=True):
        if date < cutoff or form == "4/A":
            continue
        tier = TIERS.get(form.removesuffix("/A"))
        if not tier:
            continue
        number = accession.replace("-", "")
        name = document.split("/")[-1]
        if not re.fullmatch(r"[0-9]{18}", number) or not re.fullmatch(r"[\w.-]+\.xml", name, re.I):
            raise ValueError(f"unexpected filing path for {accession}")
        url = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{number}/{name}"
        yield number, date, tier, url


def audit(entities, snapshots, archive, today, read=read_sec):
    issues = []
    report = ["## SEC match coverage", "", "Manager | Since | XML checked | With activity | Findings",
              "---|---|---:|---:|---:"]
    floor = (today - dt.timedelta(days=LOOKBACK_DAYS)).isoformat()
    for entity in entities:
        key = entity["id"]
        if entity.get("status") == "archived":
            report.append(f"{key} | archived | — | — | —")
            continue
        start = len(issues)
        checked = expected = 0
        cutoff = floor
        try:
            date = dt.date.fromisoformat(snapshots[key]["reportDate"])
            if date > today:
                raise ValueError("future report date")
            cutoff = max(floor, date.isoformat())
            for number, filed, tier, url in filings(entity, cutoff, read):
                try:
                    raw = read(url)
                    root = ET.fromstring(raw)
                    if root.tag.split("}")[-1] != ("ownershipDocument" if tier == "Form 4" else "edgarSubmission"):
                        raise ValueError("unexpected XML root")
                    events = parse_activity(raw, entity["cik"], tier, entity["firm"])
                    checked += 1
                    if not events:
                        continue
                    expected += 1
                    saved = archive.get(f"edgar-{key}-{number}")
                    if not saved:
                        issues.append(f"{key} missing {tier} · {url}")
                    elif (saved.get("activity") != events or saved.get("dateISO") != filed
                          or saved.get("investorId") != key or saved.get("tier") != tier
                          or f"/{number}/" not in saved.get("url", "")):
                        issues.append(f"{key} content mismatch · {url}")
                except (OSError, ValueError, ET.ParseError, LookupError) as exc:
                    issues.append(f"{key} unverified · {url} · {exc}")
        except (OSError, ValueError, LookupError, TypeError) as exc:
            issues.append(f"{key} submission check incomplete · {exc}")
        report.append(f"{key} | {cutoff} | {checked} | {expected} | {len(issues)-start}")
    return report, issues


def main():
    def load(path):
        return json.loads((ROOT / path).read_text(encoding="utf-8"))

    entities = load("config/entities.json")["superinvestors"]
    if not entities:
        raise ValueError("empty manager registry")
    report, issues = audit(entities, load("data/holdings.json")["investors"],
                           load("data/signals.json")["filingActivity"], dt.datetime.now(dt.timezone.utc).date())
    report.extend(["", "Checks supported primary XML activity. Excludes Form 4/A and separate exhibits.",
                   "", f"Findings: {len(issues)}", *[f"- {issue}" for issue in issues]])
    summary = "\n".join(report)
    print(summary)
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with pathlib.Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as out:
            print(summary, file=out)
    return int(bool(issues))


if __name__ == "__main__":
    raise SystemExit(main())
