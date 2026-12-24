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
