"""Run with python -m unittest discover -s scripts -p test_audit_sec.py."""
import datetime as dt
import json
import unittest

from audit_sec import audit


class CoverageTests(unittest.TestCase):
    def setUp(self):
        self.entities = [{"id": "example", "firm": "Example", "cik": "0000000001"}]
        self.snapshots = {"example": {"reportDate": "2026-09-30"}}
        self.archive = {}
        self.recent = {"form": ["4"] * 3, "filingDate": ["2026-10-05"] * 3,
                       "accessionNumber": [f"0000000001-26-{n:06}" for n in range(3)],
                       "primaryDocument": ["xslF345X06/ownership.xml"] * 3}

    def read(self, url):
        if url.endswith(".json"):
            return json.dumps({"cik": "1", "filings": {"recent": self.recent}}).encode()
        return b"""<ownershipDocument><issuer><issuerName>Example</issuerName>
            <issuerTradingSymbol>EX</issuerTradingSymbol></issuer>
            <rptOwnerCik>1</rptOwnerCik><nonDerivativeTransaction>
            <transactionCoding><transactionCode>P</transactionCode></transactionCoding>
            <transactionDate><value>2026-10-01</value></transactionDate>
            <transactionAmounts><transactionShares><value>10</value></transactionShares>
            <transactionAcquiredDisposedCode><value>A</value></transactionAcquiredDisposedCode>
            </transactionAmounts></nonDerivativeTransaction></ownershipDocument>"""

    def findings(self, read=None):
        return audit(self.entities, self.snapshots, self.archive, dt.date(2026, 12, 30),
                     read or self.read)[1]

    def test_checks_beyond_two_visible_filings(self):
        self.assertEqual(len(self.findings()), 3)
        self.recent["filingDate"][2] = "2026-09-29"
        self.assertEqual(len(self.findings()), 2)

    def test_unavailable_documents_are_not_clean(self):
        def unavailable(url):
            if url.endswith(".xml"):
                raise TimeoutError("offline")
            return self.read(url)
        self.assertEqual(sum("unverified" in issue for issue in self.findings(unavailable)), 3)

    def test_wrong_manager(self):
        self.entities[0]["cik"] = "2"
        self.assertIn("CIK mismatch", self.findings()[0])

class ReviewTests(unittest.TestCase):
    def test_amendment(self):
        from audit_sec import amendment_matches, ET
        root = ET.fromstring("<doc><dateOfOriginalSubmission>2026-11-12</dateOfOriginalSubmission><issuerCik>1</issuerCik></doc>")
        trade = dict(kind="sell", date="2026-11-10", symbol="CTRI", shares="100")
        originals = {("2026-11-12", "1"): [[trade]]}
        self.assertTrue(amendment_matches(root, [trade], originals))
        self.assertFalse(amendment_matches(root, [dict(trade, shares="101")], originals))
        self.assertFalse(amendment_matches(root, [trade], {}))

    def test_untracked_exhibit(self):
        from audit_sec import check_exhibits, ET
        number = "000089914026001108"
        url = f"https://www.sec.gov/Archives/edgar/data/1040273/{number}/primary_doc.xml"
        root = ET.fromstring("<doc><transactionDesc>Exhibit 99.3 describes purchases</transactionDesc></doc>")
        def read(_):
            return f'<tr><td><a href="/Archives/edgar/data/1040273/{number}/ex99-3.htm">ex99-3.htm</a></td></tr>'.encode()
        self.assertIn("ex99-3.htm", next(check_exhibits(root, number, url, read, set())))
        self.assertFalse(list(check_exhibits(root, number, url, read, {(number, "ex99-3.htm")})))

class RecoveryTests(unittest.TestCase):
    def test_restore_and_retry(self):
        case = CoverageTests()
        case.setUp()
        repairs = {}
        def run():
            return audit(case.entities, case.snapshots, case.archive, dt.date(2026, 12, 30),
                         case.read, repairs=repairs)[1]
        self.assertFalse(run())
        self.assertEqual(len(repairs), 3)
        case.archive.update(repairs)
        repairs.clear()
        self.assertFalse(run())
        self.assertFalse(repairs)
        case.archive.pop(next(iter(case.archive)))
        next(iter(case.archive.values()))["activity"][0]["shares"] = "999"
        self.assertEqual(len(run()), 2)
        self.assertFalse(repairs)
