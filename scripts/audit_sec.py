"""Cross-check the match archive against EDGAR, independently of feed selection."""
import argparse
import datetime as dt
from collections import Counter
import json
import os
import pathlib
import re
import time
import urllib.request
import xml.etree.ElementTree as ET

from fetch_signals import ROOT, LOOKBACK_DAYS, get_user_agent, parse_activity, exhibit_rows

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
        if date < cutoff:
            continue
        tier = TIERS.get(form.removesuffix("/A"))
        if not tier:
            continue
        number = accession.replace("-", "")
        name = document.split("/")[-1]
        if not re.fullmatch(r"[0-9]{18}", number) or not re.fullmatch(r"[\w.-]+\.xml", name, re.I):
            raise ValueError(f"unexpected filing path for {accession}")
        url = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{number}/{name}"
        yield number, date, tier, url, form, document


def trade_keys(events):
    return Counter((e["date"], e["kind"], e.get("symbol"), e.get("security"), float(e["shares"]))
                   for e in events if e["kind"] in ("buy", "sell"))


def amendment_matches(root, events, originals):
    original_date = root.findtext(".//dateOfOriginalSubmission")
    issuer = root.findtext(".//issuerCik")
    candidates = originals.get((original_date, issuer), [])
    return bool(issuer and trade_keys(events) and len(candidates) == 1
                and trade_keys(events) == trade_keys(candidates[0]))


def check_exhibits(root, number, url, read, covered):
    """Look for transaction references even if the primary stake parser returned nothing."""
    accession = f"{number[:10]}-{number[10:12]}-{number[12:]}"
    directory = url.rsplit("/", 1)[0]
    index = directory + "/" + accession + "-index.htm"
    description = " ".join(n.text or "" for n in root.iter()
                           if n.tag.split("}")[-1] == "transactionDesc")
    references = re.findall(r"\b(?:exhibit|schedule|annex|appendix)\s+(?!13[DG]\b)([A-Z]\b|\d+(?:\.\d+)*)",
                            description, re.I)
    found = set()
    for label, row in exhibit_rows(read(index)):
        link = re.search(r"""href=["']/Archives/edgar/data/\d+/(\d{18})/([\w.-]+)["']""", row, re.I)
        if not link or link[1] != number or "primary_doc.xml" in label:
            continue
        matching = {ref for ref in references if re.search(
            r"\b(?:ex(?:hibit)?|schedule|annex|appendix)[\s._-]*" +
            re.escape(ref).replace(r"\.", "[._-]") + r"(?!\w|\.\d)", label, re.I)}
        if not matching and not re.search(r"\b(transactions?|trades?|purchases? and sales?|trading history)\b", label, re.I):
            continue
        found.update(matching)
        target = directory + "/" + link[2]
        if (number, link[2]) not in covered:
            yield "unverified transaction exhibit · " + target
    if set(references) - found:
        yield "unresolved transaction reference · " + index


def audit(entities, snapshots, archive, today, read=read_sec, exhibits=(), repairs=None):
    issues = []
    report = ["## SEC match coverage", "", "Manager | Since | XML checked | With activity | Findings",
              "---|---|---:|---:|---:"]
    floor = (today - dt.timedelta(days=LOOKBACK_DAYS)).isoformat()
    for entity in entities:
        key = entity["id"]
        if entity.get("status") == "archived":
            report.append(f"{key} | archived | — | — | —")
            continue
        pending = {}
        originals = {}
        amendments = []
        covered = {tuple(row["url"].rsplit("/", 2)[-2:]) for row in exhibits if row.get("investorId") == key
                   and row.get("tier") == "Schedule 13D" and trade_keys(row.get("activity", []))}
        start = len(issues)
        checked = expected = 0
        cutoff = floor
        try:
            date = dt.date.fromisoformat(snapshots[key]["reportDate"])
            if date > today:
                raise ValueError("future report date")
            cutoff = max(floor, date.isoformat())
            for number, filed, tier, url, form, document in filings(entity, cutoff, read):
                try:
                    raw = read(url)
                    root = ET.fromstring(raw)
                    if root.tag.split("}")[-1] != ("ownershipDocument" if tier == "Form 4" else "edgarSubmission"):
                        raise ValueError("unexpected XML root")
                    events = parse_activity(raw, entity["cik"], tier, entity["firm"])
                    checked += 1
                    if form == "4/A":
                        amendments.append((root, events, url))
                        continue
                    if form == "4":
                        originals.setdefault((filed, root.findtext(".//issuerCik")), []).append(events)
                    if tier == "Schedule 13D":
                        for message in check_exhibits(root, number, url, read, covered):
                            issues.append(f"{key} {message}")
                    if not events:
                        continue
                    expected += 1
                    saved = archive.get(f"edgar-{key}-{number}")
                    if saved is None and repairs is not None and re.fullmatch(
                            r"(?:xsl[\w-]+/)?[\w.-]+\.xml", document, re.I):
                        # Use the same presentation URL as ingestion to avoid duplicate transactions.
                        pending[f"edgar-{key}-{number}"] = dict(
                            investorId=key, tier=tier, dateISO=filed, activity=events,
                            url=url.rsplit("/", 1)[0] + "/" + document)
                    elif not saved:
                        issues.append(f"{key} missing {tier} · {url}")
                    elif (saved.get("activity") != events or saved.get("dateISO") != filed
                          or saved.get("investorId") != key or saved.get("tier") != tier
                          or f"/{number}/" not in saved.get("url", "")):
                        issues.append(f"{key} content mismatch · {url}")
                except (OSError, ValueError, ET.ParseError, LookupError) as exc:
                    issues.append(f"{key} unverified · {url} · {exc}")
        except (OSError, ValueError, LookupError, TypeError) as exc:
            issues.append(f"{key} submission check incomplete · {exc}")
        for root, events, url in amendments:
            if amendment_matches(root, events, originals):
                report.append(f"{key} 4/A | [unchanged trade quantities]({url}) | — | — | 0")
            else:
                issues.append(f"{key} Form 4/A needs review · {url}")
        if pending:
            if len(issues) == start:
                repairs.update(pending)
            else:
                for row in pending.values():
                    issues.append(f"{key} repair deferred pending review · {row['url']}")
        report.append(f"{key} | {cutoff} | {checked} | {expected} | {len(issues)-start}")
    return report, issues


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repair", action="store_true")
    parser.add_argument("--findings-file", type=pathlib.Path)
    args = parser.parse_args()

    def load(path):
        return json.loads((ROOT / path).read_text(encoding="utf-8"))

    entities = load("config/entities.json")["superinvestors"]
    if not entities:
        raise ValueError("empty manager registry")
    signals = load("data/signals.json")
    exhibits = load("config/match_filings.json") + list(signals.get("scheduleA", {}).values())
    repairs = {} if args.repair else None
    report, issues = audit(entities, load("data/holdings.json")["investors"],
                           signals["filingActivity"], dt.datetime.now(dt.timezone.utc).date(), exhibits=exhibits, repairs=repairs)
    if repairs:
        signals["filingActivity"].update(repairs)
        signals["updatedAt"] = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        path = ROOT / "data/signals.json"
        temp = path.with_suffix(".json.tmp")
        temp.write_text(json.dumps(signals, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        temp.replace(path)
        report.extend(["", "Restored in candidate data:", *[f"- {key}" for key in repairs]])
    if args.findings_file:
        args.findings_file.write_text("\n".join(f"- {line}" for line in sorted(issues)), encoding="utf-8")
    report.extend(["", "Checks primary XML, Form 4/A trade changes and referenced 13D transaction exhibits.",
                   "", f"Findings: {len(issues)}", *[f"- {issue}" for issue in issues]])
    summary = "\n".join(report)
    print(summary)
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with pathlib.Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as out:
            print(summary, file=out)
    return int(bool(issues))


if __name__ == "__main__":
    raise SystemExit(main())
