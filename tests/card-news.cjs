const vm = require('node:vm');
const assert = require('node:assert/strict');
const html = require('node:fs').readFileSync('index.html','utf8');
const app = html.split('<script>').pop().split('</script>')[0];
vm.runInNewContext(app + `
{
  const investor={id:'situational',category:'superinvestor',name:'레오폴드 아셴브레너'};
  const result={investor,sectorCosinePct:93.8,overall:38.2};
  assert.equal(chemistryCaption(result,true),'혹시 레오폴드 아셴브레너 본인이세요?');
  assert.match(chemistryCaption(result,false),/is that you/);
  assert(!chemistryCaption({...result,sectorCosinePct:23},true).includes('본인'));
  assert(!chemistryCaption({...result,investor:{...investor,id:'berkshire'}},true).includes('본인'));
  assert.equal(state.includeSignalsInMatch,false);
  setEstimateOption(null,true);
  assert(!state.signalOptions.newsLoose);
  setEstimateOption('news',true);
  setEstimateOption('newsLoose',true);
  assert(!state.signalOptions.news);
  const inv={id:'ark',filedDate:'2026-11-10',holdings:[
    {ticker:'SHOP',company:'Shopify Inc',weight:20,valueUSD:500000000,shares13F:100}]};
  function calc(...titles) {
    return estimateChanges(inv,titles.map((headline,i)=>typeof headline==='string' ?
      {headline,investorId:'ark',category:'media',url:'https://example.org/'+i,dateISO:'2026-12-01'}:headline),state.signalOptions);
  }
  const sale='Cathie Wood Sells $10 Million of Shopify Stock';
  const buy='ARK Invest buys SHOP';
  assert.equal(calc(sale,sale)[0].ratio,-0.02);
  assert.equal(calc(buy)[0].ratio,0.05);
  assert.equal(calc('ARK Invest buys $1 billion of Shopify')[0].ratio,0.25);
  assert.equal(calc(buy,sale,buy).length,0);
  for(const title of [sale+'?', 'Someone buys SHOP','ARK Invest may buy SHOP','ARK Invest buys SHOP and TSLA','ARK Invest buys SHOP last quarter'])
    assert.equal(calc(title).length,0);
  assert.equal(calc(sale,{investorId:'ark',tier:'Form 4',dateISO:'2026-12-02',
    url:'https://www.sec.gov/Archives/edgar/data/1/123456789012345678/doc.xml',
    activity:[{date:'2026-12-01',kind:'buy',symbol:'SHOP',shares:11}]})[0].ratio,0.11);
  assert.match(weightComparison({ticker:'GOOG',weight:2},{positionWeights:{GOOGL:4}}),/0.0%/);
  setEstimateOption('newsLoose',false);
  assert.equal(calc(sale).length,0);
}
`,{assert,URL,window:{addEventListener(){}},navigator:{language:'en'}});
console.log('Card captions and expanded news estimates passed');
