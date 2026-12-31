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
  for(const headline of ['ARK Invest buys Shopify shares - rumor','ARK Invest buys Shopify shares after selling Tesla'])
    assert.equal(parseLooseNewsSignal({headline},inv,inv.holdings),null);
  assert.equal(parseLooseNewsSignal({headline:'ARK Invest sells 1.2M shares of Shopify'},inv,
    [{ticker:'SHOP',company:'Shopify',shares13F:10000000}]).fraction,0.12);
  const sale='Cathie Wood Sells $10 Million of Shopify Stock';
  const buy='ARK Invest buys SHOP';
  assert.equal(calc(sale,sale)[0].ratio,-0.02);
  assert.equal(calc(buy)[0].ratio,0);
  assert.equal(calc('ARK Invest sells SHOP',sale)[0].ratio,calc(sale,'ARK Invest sells SHOP')[0].ratio);
  assert.equal(calc(buy)[0].direction,1);
  assert.equal(calc('ARK Invest buys $1 billion of Shopify')[0].ratio,0.25);
  assert.equal(calc(buy,sale,buy).length,0);
  for(const title of [sale+'?', 'Someone buys SHOP','ARK Invest may buy SHOP','ARK Invest buys SHOP and TSLA','ARK Invest buys SHOP last quarter'])
    assert.equal(calc(title).length,0);
  assert.equal(calc(sale,{investorId:'ark',tier:'Form 4',dateISO:'2026-12-02',
    url:'https://www.sec.gov/Archives/edgar/data/1/123456789012345678/doc.xml',
    activity:[{date:'2026-12-01',kind:'buy',symbol:'SHOP',shares:11}]})[0].ratio,0.11);
  const sold = {appliedReasons:[{ticker:'GOOG',ratio:-1}],positionWeights:{GOOGL:4}};
  const row = {ticker:'GOOG',weight:2};
  assert.match(weightComparison(row,sold),/0[.]0%/);
  assert.equal(displayWeight(row,sold),0);
  assert.equal(weightComparison({ticker:'GOOGL',weight:3.99},sold),'4.0%');
  for(const ticker of ['O','F','V','KO']){
    const positions=[{ticker,shares13F:1000000}];
    const hit=parseLooseNewsSignal({headline:'ARK Invest sells 100,000 shares of '+ticker},inv,positions);
    assert.equal(hit.fraction,0.1);
    assert.equal(hit.priced,true);
    assert.equal(hit.dir,-1);
    assert.equal(parseLooseNewsSignal({headline:'ARK Invest buys '+ticker.toLowerCase()},inv,positions),null);
  }
  const stake=(date,owned)=>({investorId:'ark',tier:'Schedule 13D',dateISO:date,
    url:'https://www.sec.gov/Archives/edgar/data/1/123456789012345678/'+date+'.xml',
    activity:[{date,kind:'stake',cusip:'123456789',reporter:'ARK',security:'Common',owned}]});
  inv.reportDate='2026-09-30';
  inv.holdings[0].cusip='123456789';
  const latest=stake('2026-11-30','100');
  assert.equal(calc(latest,sale)[0].isNews,true);
  assert.equal(calc(latest,stake('2026-10-01','100'),sale).length,0);
  assert.equal(calc(latest,stake('2026-10-01','90'),sale)[0].ratio,0.1);
  const sample = {...inv,category:'superinvestor',verificationStatus:'xml_parsed',
    holdings:[...inv.holdings,{ticker:'TXG',weight:80,shares13F:200}]};
  matchFilings = [{investorId:'ark',tier:'Form 4',dateISO:'2026-12-02',
    url:'https://www.sec.gov/Archives/edgar/data/1/123456789012345678/test.xml',
    activity:[{date:'2026-12-01',kind:'sell',symbol:'TXG',shares:100}]}];
  const panel={querySelector:()=>null};
  globalThis.document={getElementById:()=>panel};
  renderExplorer=()=>renderExplorerScenario(sample);
  assert.equal(state.exploreView,'base');
  assert.equal(explorerScenario(sample),null);
  for(const lang of ['ko','en']){
    state.lang=lang;
    const before=JSON.stringify(state.signalOptions);
    renderExplorer();
    for(const view of ['sec','news','base','sec']){
      panel.onclick({target:{closest:()=>({dataset:{view}})}});
      assert.equal((panel.innerHTML.match(/data-view=/g)||[]).length,3);
      assert(panel.innerHTML.includes('data-view="'+view+'" aria-pressed="true"'));
      assert(panel.innerHTML.includes(lang==='ko'?'뉴스 기반 추정':'News estimate'));
      assert(!/checkbox|sync/i.test(panel.innerHTML));
      assert.equal(JSON.stringify(state.signalOptions),before);
      assert(state.includeSignalsInMatch);
    }
  }
  setEstimateOption(null,false);
  assert.equal(state.exploreView,'sec');
  const rows=explorerChartHoldings(sample);
  assert(Math.abs(rows.find(h=>h.ticker==='TXG').weight-100*40/60)<1e-8);
  assert(Math.abs(rows.reduce((sum,h)=>sum+h.weight,0)-100)<1e-8);
  state.exploreView='base';
  assert.equal(explorerChartHoldings(sample)[1].weight,80);
  setEstimateOption('newsLoose',false);
  assert.equal(calc(sale).length,0);
  // Roast card separation: meters & default joke stay invariant across targets
  state.matchPreview = null;
  state.portfolio = [
    {ticker:'NVDA',company:'NVIDIA',shares:1,currentPrice:50,avgCost:50,weight:50,sector:'Technology'},
    {ticker:'AAPL',company:'Apple',shares:1,currentPrice:50,avgCost:50,weight:50,sector:'Technology'},
  ];
  const baseScores = computeSimilarityScores();
  const targets = [
    {investor:{id:'situational',category:'superinvestor',name:'Leopold'},overall:42,sectorCosinePct:96.4},
    {investor:{id:'berkshire',category:'superinvestor',name:'Buffett'},overall:18,sectorCosinePct:22.1},
    {investor:{id:'icahn',category:'superinvestor',name:'Icahn'},overall:9,sectorCosinePct:11.5},
  ];
  const cards = targets.map(sr => roastModel({...baseScores,superResults:[sr]},0));
  assert.deepEqual(cards[0].meters,cards[1].meters);
  assert.deepEqual(cards[0].meters,cards[2].meters);
  assert.equal(cards[0].joke,cards[1].joke);
  assert.equal(cards[0].joke,cards[2].joke);
  assert.notEqual(cards[0].title,cards[1].title);
  assert.notEqual(cards[0].caption,cards[1].caption);
  assert.notEqual(cards[0].chemistry,cards[1].chemistry);
  // Empty specific fallback leads with roastLines.general[0]
  state.portfolio = [
    {ticker:'JNJ',company:'Johnson & Johnson',shares:1,currentPrice:100,avgCost:100,weight:50,sector:'Healthcare'},
    {ticker:'PG',company:'Procter & Gamble',shares:1,currentPrice:100,avgCost:100,weight:50,sector:'Consumer Defensive'},
  ];
  const fallbackScores = computeSimilarityScores();
  const fbCard = roastModel({...fallbackScores,superResults:[targets[0]]},0);
  assert.equal(fbCard.joke,roastLines.general[0][state.lang==='ko'?0:1]);
  // drawRoast renders avatar even when sectorCosinePct === 0 and overall === 0
  let avatarDrawn = 0;
  const zeroModel = roastModel({...fallbackScores,superResults:[{investor:{id:'berkshire',category:'superinvestor',name:'Buffett',initials:'WB'},overall:0,sectorCosinePct:0}]},0);
  const noop = ()=>{};
  const mockCtx = {
    createLinearGradient:()=>({addColorStop:noop}),
    fillRect:noop, beginPath:noop, moveTo:noop, lineTo:noop, arcTo:noop, quadraticCurveTo:noop, arc:noop,
    closePath:noop, fill:noop, stroke:noop, save:noop, restore:noop, clip:noop,
    fillText:noop, drawImage:()=>{avatarDrawn++;},
    set fillStyle(v){}, set strokeStyle(v){}, set lineWidth(v){}, set font(v){}, set textAlign(v){},
  };
  drawChallengeQR = noop;
  drawRoast(mockCtx,zeroModel,{width:224,height:224});
  assert.equal(avatarDrawn,1);
}
`,{assert,URL,window:{addEventListener(){}},navigator:{language:'en'}});
console.log('Card captions and expanded news estimates passed');

