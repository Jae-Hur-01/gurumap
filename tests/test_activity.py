import unittest
from scripts.fetch_signals import parse_activity, merge_signals, TARGET_FORMS


class ActivityTests(unittest.TestCase):
    def test_transactions(self):
        tx = """<nonDerivativeTransaction><transactionCoding><transactionCode>P</transactionCode></transactionCoding>
        <transactionAmounts><transactionShares><value>12</value></transactionShares>
        <transactionAcquiredDisposedCode><value>A</value></transactionAcquiredDisposedCode></transactionAmounts>
        <transactionDate><value>2026-11-20</value></transactionDate></nonDerivativeTransaction>"""
        xml = ('<ownershipDocument><issuer><issuerName>Example</issuerName></issuer><rptOwnerCik>001</rptOwnerCik>'
               + tx + tx.replace('>P<','>S<').replace('>A<','>D<') + tx.replace('>P<','>G<') + '</ownershipDocument>')
        self.assertEqual([e['kind'] for e in parse_activity(xml, '1', 'Form 4', '')], ['buy', 'sell'])
        self.assertFalse(parse_activity(xml, '2', 'Form 4', ''))

    def test_schedules(self):
        for letter, tag in [('D','percentOfClass'), ('G','classPercent')]:
            form = 'SCHEDULE 13' + letter + '/A'
            tier = TARGET_FORMS[form][0]
            identity = '<reportingPersonCIK>01</reportingPersonCIK>' if letter == 'D' else ''
            xml = f"""<edgarSubmission xmlns="urn:test"><headerData><submissionType>{form}</submissionType>
            <filerInfo><filer><filerCredentials><cik>1</cik></filerCredentials></filer></filerInfo></headerData>
            <issuerName>Example</issuerName><issuerCusipNumber>123456789</issuerCusipNumber><dateOfEvent>11/20/2026</dateOfEvent>
            <person>{identity}<aggregateAmountOwned>123</aggregateAmountOwned><reportingPersonName>Fund Inc.</reportingPersonName><{tag}>6.5</{tag}></person></edgarSubmission>"""
            result = parse_activity(xml, '1', tier, 'Fund')[0]
            self.assertEqual(result['percent'], '6.5')
            self.assertEqual((result['cusip'], result['owned']), ('123456789', '123'))
            self.assertFalse(parse_activity(xml, '2', tier, 'Fund'))

    def test_backfill_never_changes_weights(self):
        row = dict(id='edgar-a', investorId='berkshire', ticker='FORM4', tier='Form 4',
                   url='https://www.sec.gov/Archives/edgar/data/1/000000000000000001/a.xml',
                   dateISO='2026-11-20', deltaWeight=5)
        item = merge_signals([row], [dict(row, activity=[{'kind':'buy'}])])[0]
        self.assertTrue(item['activity'])
        self.assertEqual(item['deltaWeight'], 0)
        self.assertNotEqual(item['verificationStatus'], 'verified_post_baseline_delta')


class ScheduleATests(unittest.TestCase):
    def test_signed_sales_and_repeated_fills(self):
        from scripts.fetch_signals import parse_schedule_a
        raw = b"""<table><tr><td>Trade Date</td><td>Shares Purchased (Sold)</td>
        <td>Price Per Share ($)</td><td>Price Range ($)</td></tr>
        <tr><td>12/04/2026</td><td>(7,021)*</td><td>1.57</td><td>1.55 - 1.61</td></tr>
        <tr><td>12/09/2026 101,871 1.3357</td></tr>
        <tr><td>12/09/2026 101,871 1.3357</td></tr></table>"""
        rows = parse_schedule_a(raw, '30052F100', '2026-12-22')
        self.assertEqual([(r['kind'], r['shares']) for r in rows],
                         [('sell', '7021'), ('buy', '101871'), ('buy', '101871')])
        with self.assertRaises(ValueError):
            parse_schedule_a(raw.replace(b'101,871', b'-3'), '30052F100', '2026-12-22')

    def test_labeled_trade_and_index(self):
        from scripts.fetch_signals import parse_schedule_a, schedule_a_url
        raw = b"""<tr><td>Reporting Person Date Nature Shares of Common Stock Price</td></tr>
        <tr><td>Example LP 12/8/2026 Sale of Common Stock in the Open Market 2,278,473 $6.00</td></tr>"""
        self.assertEqual(parse_schedule_a(raw, '610236101', '2026-12-17')[0]['shares'], '2278473')
        with self.assertRaises(ValueError):
            parse_schedule_a(raw, '610236101', '2026-12-07')
        acc = '000153949726003364'
        path = f'/Archives/edgar/data/876427/{acc}/exh1.htm'
        index = f'<tr><td>2</td><td>SCHEDULE A (TRANSACTIONS)</td><td><a href="{path}">exh1.htm</a></td></tr>'.encode()
        self.assertEqual(schedule_a_url(index, acc), 'https://www.sec.gov'+path)
        self.assertIsNone(schedule_a_url(index, '000000000000000000'))
        self.assertIsNone(schedule_a_url(index+index, acc))

    def test_trading_data_is_all_or_nothing(self):
        from scripts.fetch_signals import parse_schedule_a, schedule_a_url
        acc = '000089914026001108'
        path = f'/Archives/edgar/data/1040273/{acc}/ex99-3.htm'
        index = f'<tr><td>3 TRADING DATA <a href="{path}">ex99-3.htm</a></td></tr>'.encode()
        self.assertEqual(schedule_a_url(index, acc), 'https://www.sec.gov'+path)
        raw = b"""<tr><td>Entity Trade Date Buy/Sell No. of Shares / Quantity Unit Cost / Proceeds Security</td></tr>
        <tr><td>Fund LP 08/31/2026 Sell 8,300 $5.66 Common Stock</td></tr>
        <tr><td>Fund B LP 08/31/2026 Buy 8,300 $5.66 Common Stock</td></tr>"""
        trades = parse_schedule_a(raw,'092667104','2026-10-15')
        self.assertEqual([(r['kind'],r['shares']) for r in trades],[('sell','8300'),('buy','8300')])
        with self.assertRaises(ValueError):
            parse_schedule_a(raw.replace(b'5.66 Common Stock',b'5.66 Options',1),
                             '092667104','2026-10-15')

    def test_main_checks_all_active_managers_before_feed_limit(self):
        from scripts import fetch_signals as f
        from unittest.mock import patch, Mock
        from contextlib import redirect_stdout
        import io
        entities = [dict(id=k,name=k,firm=k,cik='0000000001',status=status)
                    for k,status in [('thirdpoint','active'),('future','active'),('scion','archived')]]
        def history(key,*args,full_history=False):
            self.assertTrue(full_history)
            return [dict(id=str(i),investorId=key,tier='Schedule 13D') for i in range(4)]
        collector = Mock()
        with patch.multiple(f,load_superinvestors=lambda:entities, load_existing=lambda:{},
                            fetch_edgar_submissions=lambda *args:{}, extract_recent_signals=history,
                            enrich_activity=lambda *args:None, collect_schedules=collector,
                            fetch_investor_news=lambda *args:[], THEMES={}, REQUEST_DELAY_SEC=0,
                            merge_signals=lambda *args:[], enrich_korean_translations=lambda *args:0,
                            enrich_retail_english=lambda *args:0, SIGNALS_PATH=Mock()), redirect_stdout(io.StringIO()):
            self.assertEqual(f.main(),0)
        self.assertEqual([(args[0][0]['investorId'],len(args[0])) for args,_ in collector.call_args_list],
                         [('thirdpoint',4),('future',4)])

    def test_past_60_days_keeps_distinct_block_trades(self):
        from scripts.fetch_signals import schedule_a_url, parse_schedule_a
        acc = '000091957426004796'
        path = f'/Archives/edgar/data/1839341/{acc}/p15041452ex99_2.htm'
        table = f'<tr><td>2 TRANSACTIONS IN THE PAST 60 DAYS <a href="{path}">ex99.htm</a></td></tr>'
        self.assertEqual(schedule_a_url(table.encode(), acc), 'https://www.sec.gov'+path)
        raw = b"""<tr><td>Trade Date Shares Purchased (Sold) Price Per Share ($)</td></tr>
        <tr><td>08/03/2026* (5,759,539) 19.6896</td></tr>
        <tr><td>08/03/2026* (5,759,539) 19.4807</td></tr>"""
        events = parse_schedule_a(raw, '21874A106', '2026-08-04')
        self.assertEqual([(e['kind'], e['date'], e['shares']) for e in events],
                         [('sell', '2026-08-03', '5759539')]*2)

    def test_paired_transfers_do_not_hide_open_market_sales(self):
        from scripts.fetch_signals import parse_schedule_a
        raw = b"""<tr><td>Reporting Person Date Nature Shares of Common Stock Price</td></tr>
        <tr><td>A LP 8/16/2026 Contribution of Shares of Common Stock by A LP to B LP (10,167,730) --</td></tr>
        <tr><td>B LP 8/16/2026 Receipt of Shares of Common Stock from A LP 10,167,730 --</td></tr>
        <tr><td>B LP 8/17/2026 Sale of Shares of Common Stock in the Open Market (1,014,130) $5.28</td></tr>"""
        events = parse_schedule_a(raw, '477143101', '2026-08-20')
        self.assertEqual([(r['kind'], r['shares']) for r in events], [('sell','1014130')])
        with self.assertRaisesRegex(ValueError, 'unpaired'):
            parse_schedule_a(raw.replace(b'from A LP', b'from C LP'), '477143101', '2026-08-20')


class NewsQualityTests(unittest.TestCase):
    def test_bridgewater_identity(self):
        from scripts.fetch_signals import investor_news_matches
        ent=dict(id='bridgewater',name='Ray Dalio',firm='Bridgewater Associates')
        for title in ['Bridgewater Legal Notices','Bridgewater basketball','Bridgewater local roads','Bridgewater Bancshares sells stock']:
            self.assertFalse(investor_news_matches(dict(headline=title),ent))
        self.assertTrue(investor_news_matches(dict(headline='Ray Dalio discusses markets'),ent))

    def test_korean_amounts(self):
        from scripts.fetch_signals import clean_korean_news
        self.assertEqual(clean_korean_news('$1.5 Billion'), '15억 달러')
        self.assertEqual(clean_korean_news('$954 Million'), '9억 5,400만 달러')
        self.assertEqual(clean_korean_news('브래德 버크셔 하바웨이 필립 라퐁'),
                         '브래드 버크셔 해서웨이 필립 라퐁')
