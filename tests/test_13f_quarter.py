import unittest
from scripts.fetch_13f import previous_quarter_filing, apply_quarter_comparison

class QuarterComparisonTest(unittest.TestCase):
    def test_requires_an_immediately_preceding_quarter(self):
        submissions = {"filings": {"recent": {
            "form": ["13F-HR", "13F-HR/A", "13F-HR", "13F-HR"],
            "reportDate": ["2026-09-30", "2026-06-30", "2026-06-30", "2026-03-31"],
            "accessionNumber": ["current", "amendment", "previous", "older"],
        }}}
        self.assertEqual(previous_quarter_filing(submissions, "2026-09-30"), "previous")
        self.assertIsNone(previous_quarter_filing(submissions, "2027-03-31"))

    def test_cusip_comparison_and_partial_filing(self):
        current = {"holdings": [{"cusip": "012345678", "weight": 3},
                                {"cusip": "987654321", "weight": 1},
                                {"cusip": "", "weight": 2}]}
        prior = {"holdings": [{"cusip": "012345678", "weight": 2}], "allHoldingsStored": False}
        apply_quarter_comparison(current, prior)
        self.assertEqual(current["holdings"][0]["change"], 50)
        self.assertNotIn("isNew", current["holdings"][1])
        prior["allHoldingsStored"] = True
        apply_quarter_comparison(current, prior)
        self.assertTrue(current["holdings"][1]["isNew"])
        self.assertNotIn("change", current["holdings"][2])
