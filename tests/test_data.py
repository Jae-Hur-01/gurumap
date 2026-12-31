import unittest, sys, types
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import fetch_13f
sys.modules.setdefault('yfinance', types.ModuleType('yfinance'))
import fetch_returns

class DataTests(unittest.TestCase):
    def test_fund_cusips(self):
        for cusip, ticker in [('78462F103','SPY'), ('464287200','IVV'), ('78463V107','GLD')]:
            self.assertEqual(fetch_13f.resolve_ticker(cusip,'',{})[0], ticker)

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


class SyncFailureTests(unittest.TestCase):
    def run_sync(self, outcomes, archived=False):
        from unittest.mock import patch
        from tempfile import TemporaryDirectory
        import json
        from contextlib import ExitStack
        entities = [
            {"id": "a", "name": "A", "firm": "A", "cik": "0000000001"},
            {"id": "b", "name": "B", "firm": "B", "cik": "0000000002",
             "status": "archived" if archived else "active"},
        ]
        parsed = {"holdings": [{"ticker": "AAPL", "weight": 100}], "totalHoldings": 1, "aum": "$1B"}
        latest = ("0000000001-26-000001", "2026-11-16", "2026-09-30")
        original = '{"investors":{"a":{"old":true},"b":{"old":true}}}'
        with TemporaryDirectory() as directory, ExitStack() as stack:
            path = Path(directory) / "holdings.json"
            path.write_text(original)
            def mock_get(url, *args):
                if "submissions" in url:
                    outcome = outcomes[0 if "0000000001" in url else 1]
                    if outcome == "network":
                        raise OSError("offline")
                    return {"outcome": outcome}
                return {}
            current = {"outcome": ""}
            def mock_latest(sub):
                current["outcome"] = sub["outcome"]
                return None if current["outcome"] == "missing_filing" else latest
            mocks = {
                "HOLDINGS_PATH": path,
                "load_existing": lambda: json.loads(path.read_text()),
                "load_superinvestors": lambda: entities,
                "get_user_agent": lambda: "test",
                "http_get_json": mock_get,
                "check_13f_health": lambda *a, **kw: (False, ""),
                "find_latest_13f": mock_latest,
                "pick_infotable_xml": lambda *a: None if current["outcome"] == "missing_xml" else "table.xml",
                "http_get_bytes": lambda *a: b"<xml/>",
                "parse_infotable_xml": lambda *a: None if current["outcome"] == "empty" else parsed,
                "validate_value_units": lambda *a: None,
                "enrich_cusips": lambda *a: None,
                "enrich_sectors": lambda *a: None,
            }
            for key, value in mocks.items():
                stack.enter_context(patch.object(fetch_13f, key, value))
            stack.enter_context(patch.object(fetch_13f.time, "sleep"))
            result = fetch_13f.main()
            return result, path.read_text(), original

    def test_partial_failure_preserves_snapshot(self):
        for failure in ("network", "missing_filing", "missing_xml", "empty"):
            with self.subTest(failure=failure):
                result, contents, original = self.run_sync(["ok", failure])
                self.assertEqual(result, 1)
                self.assertEqual(contents, original)

    def test_total_failure_preserves_snapshot(self):
        result, contents, original = self.run_sync(["network", "network"])
        self.assertEqual(result, 1)
        self.assertEqual(contents, original)

    def test_archived_failure_does_not_block_active(self):
        import json
        result, contents, original = self.run_sync(["ok", "network"], archived=True)
        self.assertEqual(result, 0)
        self.assertEqual(json.loads(contents)["investors"]["b"], {"old": True})
        self.assertEqual(json.loads(contents)["investors"]["a"]["verificationStatus"], "xml_parsed")

    def test_success_publishes(self):
        result, contents, original = self.run_sync(["ok", "ok"])
        self.assertEqual(result, 0)
        self.assertNotEqual(contents, original)


class InvestorNewsTests(unittest.TestCase):
    def test_burry_query_and_news_priority(self):
        import fetch_signals as f
        from urllib.parse import parse_qs, urlsplit
        q = parse_qs(urlsplit(f.investor_news_url({"id":"scion","name":"Scion"})).query)["q"][0]
        self.assertIn('"Michael Burry"', q)
        self.assertIn("when:7d", q)
        self.assertGreater(f.news_priority({"headline":"Burry buys Broadcom","source":"CNBC"}), f.news_priority({"headline":"Burry discusses markets","source":"Other"}))

    def test_news_dedup_and_filing_separation(self):
        import fetch_signals as f
        a = {"id":"a","investorId":"scion","headline":"Burry buys Broadcom - CNBC","source":"CNBC","tier":"News","dateISO":"2026-12-24","url":"https://example.com/a"}
        b = dict(a,id="b",headline="Burry buys Broadcom - Other",source="Other",url="https://example.com/b")
        rows = f.merge_signals([], [b,a])
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]["source"],"CNBC")
        self.assertEqual(rows[0]["category"],"media")
        self.assertEqual(rows[0]["deltaWeight"],0)

    def test_investor_and_entertainment_separate_caps(self):
        import fetch_signals as f
        rows = [{"id":str(i),"investorId":"investor"+str(i),"headline":"Investment "+str(i),"tier":"News","dateISO":"2026-12-24"} for i in range(70)]
        rows += [{"id":"america_first"+str(i),"investorId":"america_first","headline":"Market "+str(i),"tier":"News","dateISO":"2026-12-24"} for i in range(10)]
        result = f.merge_signals([],rows)
        self.assertEqual(sum(x["investorId"]=="america_first" for x in result),5)
        self.assertEqual(sum(x["investorId"]!="america_first" for x in result),70)


class TranslationReliabilityTests(unittest.TestCase):
    def test_rate_limit_retry_and_cache(self):
        import fetch_signals as f
        from unittest.mock import patch, Mock
        translator = Mock()
        translator.translate.side_effect = [Exception("429 Too Many Requests"), "브로드컴 매수"]
        with patch.multiple(f, GoogleTranslator=Mock(return_value=translator), _TRANSLATOR_INSTANCE=None, _TRANSLATION_BLOCKED=False, _TRANSLATION_ATTEMPTS=0, _TRANSLATION_CACHE={}), patch.object(f.time,"sleep") as sleep:
            self.assertEqual(f.translate_to_ko("Buys Broadcom"), "브로드컴 매수")
            self.assertEqual(f.translate_to_ko("Buys Broadcom"), "브로드컴 매수")
            self.assertEqual(translator.translate.call_count,2)
            self.assertEqual(sleep.call_args_list[1].args[0],30)

    def test_persistent_rate_limit_stops_requests(self):
        import fetch_signals as f
        from unittest.mock import patch, Mock
        translator = Mock()
        translator.translate.side_effect = Exception("Too Many Requests")
        with patch.multiple(f, GoogleTranslator=Mock(return_value=translator), _TRANSLATOR_INSTANCE=None, _TRANSLATION_BLOCKED=False, _TRANSLATION_ATTEMPTS=0, _TRANSLATION_CACHE={}), patch.object(f.time,"sleep"):
            self.assertIsNone(f.translate_to_ko("First"))
            self.assertIsNone(f.translate_to_ko("Second"))
            self.assertEqual(translator.translate.call_count,3)


class NewsEventTests(unittest.TestCase):
    def test_similar_titles_and_distinct_trades(self):
        import fetch_signals as f
        a = {"investorId":"scion","headline":"Michael Burry buys Broadcom shares as Nvidia dominance fades - Reuters","source":"Reuters","dateISO":"2026-12-24"}
        b = dict(a,headline="Michael Burry bought Broadcom shares as Nvidia dominance fades - Other",source="Other")
        self.assertEqual(f.deduplicate_news([b,a]),[a])
        self.assertFalse(f.same_news_event(a,dict(b,headline="Michael Burry sells Broadcom shares as Nvidia dominance fades - Other")))
        self.assertFalse(f.same_news_event(a,dict(b,headline="Michael Burry buys UK housebuilder shares - Other")))
        self.assertFalse(f.same_news_event(a,dict(b,dateISO="2026-12-01")))


class NewsAttributionTests(unittest.TestCase):
    def test_wrong_investor_removed_from_cached_news(self):
        import fetch_signals as f
        a = dict(id="a", investorId="tigerglobal", headline="Billionaire Chase Coleman Bought 602,700 Shares - Reuters", source="Reuters", tier="News", dateISO="2026-12-24")
        b = dict(a, id="b", investorId="baupost")
        c = dict(a, id="c", investorId="baupost", headline="Baupost Group buys shares - Reuters")
        d = dict(a, id="d", investorId="scion", headline="Burry buys Broadcom - Reuters")
        self.assertEqual({x["id"] for x in f.merge_signals([b], [a,c,d])}, {"a","c","d"})

    def test_filter_before_quota(self):
        import fetch_signals as f
        from unittest.mock import patch
        import datetime as dt
        ent = next(x for x in f.load_superinvestors() if x["id"] == "baupost")
        with patch.object(f, "_fetch_media_rss_news", return_value=[
            {"headline":"Chase Coleman buys shares"},
            {"headline":"Seth Klarman buys shares"},
            {"headline":"Baupost Group buys shares"},
        ]):
            self.assertEqual(len(f.fetch_investor_news(ent, dt.date.today(), "test")), 2)


class GeminiTranslationTests(unittest.TestCase):
    def test_upgrade_and_cache(self):
        import fetch_signals as f
        import io, json
        from unittest.mock import patch
        rows = [{"tier":"News","headline":"Burry buys Broadcom","title_ko":"기존 번역"}]
        response = {"candidates":[{"content":{"parts":[{"text":json.dumps(["버리, 브로드컴 매수"])}]}}]}
        with patch.dict(f.os.environ, {"GEMINI_API_KEY":"test","GEMINI_MODEL":"gemini-3.5-flash-lite"}), patch("urllib.request.urlopen", return_value=io.BytesIO(json.dumps(response).encode())) as call:
            self.assertEqual(f.enrich_gemini_headlines(rows),1)
            self.assertEqual(rows[0]["title_ko"],"버리, 브로드컴 매수")
            self.assertEqual(f.enrich_gemini_headlines(rows),0)
            self.assertEqual(call.call_count,1)

    def test_failure_preserves_translation(self):
        import fetch_signals as f
        from unittest.mock import patch
        rows = [{"tier":"News","headline":"Burry buys Broadcom","title_ko":"기존 번역"}]
        with patch.dict(f.os.environ, {"GEMINI_API_KEY":"test"}), patch("urllib.request.urlopen", side_effect=OSError("offline")):
            self.assertEqual(f.enrich_gemini_headlines(rows),0)
        self.assertEqual(rows[0]["title_ko"],"기존 번역")

class ThemeTests(unittest.TestCase):
    def test_theme_sources_and_fallback(self):
        import fetch_media as m, fetch_signals as f
        self.assertEqual(set(m.THEMES), f.MEDIA_ENTITY_IDS)
        samples = {
            'america_first':'Trump tariffs hit Ford and General Motors - Reuters',
            'kr_retail':'서학개미 순매수 엔비디아·속슬 - 경제신문'
        }
        for key,title in samples.items():
            items=[{'title':title}, {'title':title}, {'title':'Apple earnings - Other'}]
            entry=m.build_theme(key,items,None,'2026-12-25')
            self.assertEqual(entry['articleCount'],1)
            self.assertEqual(entry['mentionCount'],2)
            self.assertEqual(sum(h['weight'] for h in entry['holdings']),100)
            retained=m.build_theme(key,[],entry,'2026-12-26')
            self.assertTrue(retained['preservedPrevious'])
            self.assertEqual(retained['asOfDate'],'2026-12-25')
        self.assertEqual({h['ticker'] for h in entry['holdings']},{'NVDA','SOXL'})
        self.assertFalse(m.matches_theme('kr_retail','서학개미 환율 걱정'))

    def test_broadcast_selection(self):
        import fetch_media as m
        self.assertFalse(m.matches_theme('america_first','Tariffs on cars'))
        self.assertFalse(m.matches_theme('wall_street_tv','Tesla shares - CNBC'))
        self.assertTrue(m.matches_theme('wall_street_tv','Jim Cramer on Mad Money'))
        row=m.build_theme('wall_street_tv',[{'title':'Jim Cramer on Tesla and Nvidia - Mad Money'}],None,'')
        self.assertEqual({h['ticker'] for h in row['holdings']},{'AAPL','AXP','KO','GOOGL','BAC'})
        self.assertEqual(row['asOfDate'],'2026-12-02')

class BroadcastTests(unittest.TestCase):
    def test_rolling(self):
        import fetch_media as m
        xml = '<rss><channel><title>Mad Money w/ Jim Cramer</title>'
        for day, title in [('24 Dec','Paychex Nvidia NVDA'),('24 Dec','Paychex Nvidia NVDA'),
                           ('20 Dec','Nvidia Cisco Tesla Amazon'),('24 Nov','Apple Microsoft')]:
            xml += f'<item><title>{title}</title><pubDate>{day} 2026 21:00:00 +0000</pubDate></item>'
        r=m.mad_money(xml+'</channel></rss>',m.dt.date(2026,12,25))
        self.assertEqual(r['articleCount'],2)
        self.assertEqual(r['holdings'][0],dict(ticker='NVDA',mentions=2,weight=20))
        self.assertEqual(r['holdings'][1]['ticker'],'PAYX')
        self.assertEqual(len(r['holdings']),5)

    def test_preserve(self):
        import fetch_media as m
        from unittest.mock import patch
        old=dict(basis='mad-money-rss',holdings=[dict(ticker='NVDA')],asOfDate='2026-12-18')
        with patch.object(m.urllib.request,'urlopen',side_effect=TimeoutError()):
            self.assertEqual(m.refresh_mad_money(old,m.dt.date(2026,12,25)),dict(old,preservedPrevious=True))
        for xml in ['<rss/>','<rss><channel><title>Mad Money w/ Jim Cramer</title></channel></rss>']:
            with self.assertRaises(ValueError):
                m.mad_money(xml,m.dt.date(2026,12,25))


class RetailEnglishTests(unittest.TestCase):
    def test_retail_translation_and_cache(self):
        import fetch_signals as f
        from unittest.mock import Mock, patch
        model = Mock(return_value="Korean investors bought GMNUM1 in shares")
        row = dict(investorId="kr_retail", headline="서학개미 3천억원 순매수 - 연합뉴스", source="연합뉴스")
        original = row.copy()
        rows = [row, dict(row, investorId="berkshire"), dict(row, title_en="Reviewed title")]
        with patch.dict(sys.modules, {"argostranslate": types.SimpleNamespace(translate=types.SimpleNamespace(translate=model))}), patch.dict(f.os.environ, GURUMAP_LOCAL_TRANSLATION="1"):
            self.assertEqual(f.enrich_retail_english(rows), 1)
            self.assertEqual(f.enrich_retail_english(rows), 0)
        self.assertEqual(model.call_count, 1)
        self.assertEqual(model.call_args.args[1:], ("ko", "en"))
        self.assertNotIn("연합뉴스", model.call_args.args[0])
        self.assertEqual(row["title_en"], "Korean investors bought KRW 300,000,000,000 in shares")
        self.assertEqual(row["headline"], original["headline"])
        self.assertNotIn("title_en", rows[1])
        self.assertEqual(rows[2]["title_en"], "Reviewed title")

    def test_failure_and_changed_numbers_are_retried(self):
        import fetch_signals as f
        from unittest.mock import Mock, patch
        model = Mock(side_effect=[OSError("offline"), "Sales rose 100 times", "매수 GMNUM1", "Purchases rose GMNUM1-fold"])
        row = dict(entity_id="kr_retail", headline="순매수 16배", title_ko="순매수 16배")
        with patch.dict(sys.modules, {"argostranslate": types.SimpleNamespace(translate=types.SimpleNamespace(translate=model))}), patch.dict(f.os.environ, GURUMAP_LOCAL_TRANSLATION="1"):
            for _ in range(3):
                self.assertEqual(f.enrich_retail_english([row]), 0)
                self.assertNotIn("title_en", row)
                self.assertEqual(row["title_ko"], "순매수 16배")
            self.assertEqual(f.enrich_retail_english([row]), 1)
            self.assertEqual(row["title_en"], "Purchases rose 16-fold")
