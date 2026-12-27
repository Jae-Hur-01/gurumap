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
