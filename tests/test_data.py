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
    def test_sector_mapping(self):
        from unittest.mock import patch
        for sic, sector in {"3674":"Technology","2834":"Healthcare","6021":"Financials","6798":"Real Estate","4911":"Utilities","1311":"Energy","4813":"Communication Services","1000":"Materials","5411":"Consumer Staples","5812":"Consumer Discretionary","4213":"Industrials","6726":"Other","9999":"Other","":"Other"}.items():
            self.assertEqual(fetch_13f.sector_from_sic(sic),sector)
        holdings = [{"ticker":t,"sector":s,"weight":w} for t,s,w in [
            ("TEST","Other",40),("MISMATCH","Other",10),("AMBIG","Other",10),
            ("CUSIP:123456789","Other",10),("KNOWN","Energy",30)]]
        data={"a":{"verificationStatus":"xml_parsed","holdings":holdings}}
        registry={str(i):{"ticker":t,"cik_str":c} for i,(t,c) in enumerate([("TEST",1),("MISMATCH",2),("AMBIG",3),("AMBIG",4)])}
        cache={}
        with patch.object(fetch_13f,"http_get_json",side_effect=[registry,{"tickers":["MISMATCHED"],"sic":"3674"},{"tickers":["TEST"],"sic":"3674"}]) as get, patch.object(fetch_13f.time,"sleep"):
            fetch_13f.enrich_sectors(data,cache,"test")
            self.assertEqual(get.call_count,3)
        self.assertEqual(holdings[0]["sector"],"Technology")
        self.assertEqual(holdings[0]["sectorSic"],"3674")
        self.assertEqual(holdings[1]["sector"],"Other")
        self.assertEqual(holdings[2]["sector"],"Other")
        self.assertEqual(holdings[3]["sector"],"Other")
        self.assertEqual(holdings[4]["sector"],"Energy")
        self.assertEqual(data["a"]["sectorCoveragePct"],70)
        holdings[0]["sector"]="Other"
        with patch.object(fetch_13f,"http_get_json") as get:
            fetch_13f.enrich_sectors(data,cache,"test")
            get.assert_not_called()
        self.assertEqual(holdings[0]["sector"],"Technology")
    def test_homebuilding_and_cached_sector_migration(self):
        from unittest.mock import patch
        import datetime as dt
        for sic in ("1520","1521","1522","1530","1531"):
            self.assertEqual(fetch_13f.sector_from_sic(sic),"Consumer Discretionary")
        for sic in ("1540","1541","1542","1600","1623","1731"):
            self.assertEqual(fetch_13f.sector_from_sic(sic),"Industrials")
        today=dt.datetime.now(dt.timezone.utc).date().isoformat()
        cache={"NVR":{"sic":"1531","sector":"Industrials","checked":today},
               "LEN.B":{"sic":"1520","sector":"Industrials","checked":today},
               "BAD":{"sic":"1531","sector":"Other","checked":today,"tickerConfirmed":False}}
        holdings=[{"ticker":"NVR","sector":"Industrials","sectorSource":"SEC SIC (GuruMap mapping)","sectorSic":"1531","weight":40},
                  {"ticker":"LEN.B","sector":"Other","weight":30},
                  {"ticker":"LEN","sector":"Consumer Discretionary","weight":20},
                  {"ticker":"BAD","sector":"Other","weight":10}]
        data={"a":{"verificationStatus":"xml_parsed","holdings":holdings}}
        with patch.object(fetch_13f,"http_get_json") as get:
            fetch_13f.enrich_sectors(data,cache,"test")
            get.assert_not_called()
        self.assertEqual([h["sector"] for h in holdings],["Consumer Discretionary"]*3+["Other"])
        self.assertEqual(data["a"]["sectorCoveragePct"],90)
        self.assertEqual(cache["NVR"]["sector"],"Consumer Discretionary")
        self.assertEqual(cache["BAD"]["sector"],"Other")
    def test_signal_source_integrity(self):
        import fetch_signals
        official="https://www.sec.gov/Archives/edgar/data/1067983/000119312526503585/index.htm"
        for url,tier,category,expected in [
            (official,"13F-HR","filing","filing"),
            (official,"News","filing","media"),
            ("https://www.fool.com/article","News","filing","media"),
            ("https://sec-api.io/article","13F-HR","filing","media"),
            ("https://www.sec.gov.evil.example/Archives/edgar/data/1067983/000119312526503585/index.htm","13F-HR","filing","media"),
            ("https://disclosures-clerk.house.gov/public_disc/ptr-pdfs/2026/20033725.pdf","Congressional PTR","filing","filing")]:
            result=fetch_signals._normalize_signal_tags(dict(url=url,tier=tier,category=category,deltaWeight=10))
            self.assertEqual(result["category"],expected)
            self.assertEqual(result["deltaWeight"],0)
        self.assertEqual(fetch_signals.merge_signals([{"id":"s7"},{"id":"s9"}],[]),[])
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


class FilingEventTests(unittest.TestCase):
    def test_accession_dedup_and_neutral_action(self):
        import fetch_signals
        base = "https://www.sec.gov/Archives/edgar/data/1562087/000131586326000787/"
        common = dict(investorId="thiel", tier="13F-HR", category="filing", dateISO="2026-11-16")
        summary = dict(common, id="summary", ticker="SOXX", action="New Buy", url=base+"index.htm")
        filing = dict(common, id="filing", ticker="13F", action="Added", url=base+"primary.xml")
        result = fetch_signals.merge_signals([summary], [filing])
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["id"], "filing")
        self.assertEqual(result[0]["action"], "Filed")
