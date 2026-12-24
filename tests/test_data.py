import unittest, sys, types
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import fetch_13f
sys.modules.setdefault('yfinance', types.ModuleType('yfinance'))
import fetch_returns

class DataTests(unittest.TestCase):
    def test_xml(self):
        xml = b'''<informationTable><infoTable><nameOfIssuer>APPLE</nameOfIssuer><cusip>037833100</cusip><value>60</value></infoTable><infoTable><nameOfIssuer>UNKNOWN</nameOfIssuer><cusip>123456789</cusip><value>40</value></infoTable><infoTable><nameOfIssuer>APPLE</nameOfIssuer><cusip>037833100</cusip><value>100</value><putCall>Put</putCall></infoTable></informationTable>'''
        r=fetch_13f.parse_infotable_xml(xml,'2026-11-16',top_n=1)
        self.assertEqual(r['holdings'][0]['weight'],60)
        self.assertEqual(r['holdings'][1]['weight'],40)
        self.assertEqual(r['optionsExcluded'],1)
        self.assertIsNone(r['holdings'][0]['change'])
        self.assertEqual(fetch_13f.resolve_ticker('123456789','APPLE',{})[0],'CUSIP:123456789')
    def test_full_holdings(self):
        rows = ''.join(f'<infoTable><nameOfIssuer>Issuer {i}</nameOfIssuer><cusip>{i:09d}</cusip><value>{i+1}</value></infoTable>' for i in range(30))
        xml = ('<informationTable>' + rows + '</informationTable>').encode()
        r = fetch_13f.parse_infotable_xml(xml, '2026-11-16')
        self.assertEqual(r['totalHoldings'], 30)
        self.assertEqual(len(r['holdings']), 30)
        self.assertTrue(r['allHoldingsStored'])
        self.assertAlmostEqual(sum(h['weight'] for h in r['holdings']), 100, places=5)
        self.assertNotIn('OTHER', [h['ticker'] for h in r['holdings']])
        self.assertEqual(r['reportedValueMultiplier'], 1)
    def test_figi_mapping(self):
        a = {"exchCode":"US", "marketSector":"Equity", "securityType":"Common Stock", "ticker":"BRK/B"}
        self.assertEqual(fetch_13f.select_figi_ticker({"data":[a,a]}), "BRK.B")
        self.assertIsNone(fetch_13f.select_figi_ticker({"data":[a,dict(a,ticker="BRK/A")]}))
        self.assertIsNone(fetch_13f.select_figi_ticker({"data":[dict(a,exchCode="LN")]}))
        self.assertIsNone(fetch_13f.select_figi_ticker({"warning":"No identifier found"}))
    def test_value_unit_validation(self):
        def filing(scale, date="2026-09-30", count=6):
            return {"verificationStatus": "xml_parsed", "reportedValueMultiplier": 1,
                    "reportDate": date, "holdings": [
                        {"cusip": f"{i:09d}", "valueUSD": 100 * scale,
                         "reportedSharesOrPrincipal": 1000, "weight": 100 / count}
                        for i in range(count)]}
        data = {"suspect": filing(1), "peer1": filing(1000), "peer2": filing(1000),
                "old": filing(1, "2026-06-30"), "small": filing(1, count=3)}
        fetch_13f.validate_value_units(data)
        self.assertEqual(data["suspect"]["valueUnitValidation"]["status"], "suspected_thousands")
        self.assertEqual(data["suspect"]["holdings"][0]["valueUSD"], 100)
        self.assertEqual(data["peer1"]["valueUnitValidation"]["status"], "no_scale_anomaly_detected")
        self.assertEqual(data["old"]["valueUnitValidation"]["status"], "insufficient_peers")
        self.assertEqual(data["small"]["valueUnitValidation"]["status"], "insufficient_peers")
    def test_coverage(self):
        e={'x':[{'ticker':'AAPL','weight':60},{'ticker':'OTHER','weight':40}]}
        r=fetch_returns.compute_entity_returns(e,{'AAPL':{'1Y':10}})['x']
        self.assertEqual(r['1Y'],10)
        self.assertEqual(r['coverageByPeriod']['1Y'],60)
        self.assertEqual(r['coverageByPeriod']['3M'],0)
        self.assertIsNone(r['3M'])
        e={'x':[{'ticker':'AAPL','weight':100}]}
        self.assertEqual(fetch_returns.compute_entity_returns(e,{'AAPL':{'1Y':0}})['x']['coveragePct'],100)
if __name__=='__main__': unittest.main()
