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
