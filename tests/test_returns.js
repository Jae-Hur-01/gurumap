const fs=require('fs'), assert=require('assert'), vm=require('vm');
const html=fs.readFileSync(require('path').join(__dirname,'../index.html'),'utf8');
const code=html.slice(html.indexOf('    function getSpyReturnForPeriod'),html.indexOf('    function renderRankingsTab'));
const ctx={state:{returnsData:{isEstimate:false,tickers:{AAPL:{'1Y':10},SPY:{'1Y':5}}}}};
vm.createContext(ctx);vm.runInContext(code,ctx);
const inv={category:'superinvestor',verificationStatus:'xml_parsed',holdings:[{ticker:'AAPL',weight:60},{ticker:'OTHER',weight:40}]};
assert.equal(ctx.computeEntityPeriodReturn(inv,{},'1Y').coveragePct,60);
assert.equal(ctx.computeEntityPeriodReturn(inv,{},'1Y').ret,10);
assert.equal(ctx.computeEntityPeriodReturn(inv,{},'3M').ret,null);
inv.holdings=[{ticker:'AAPL',weight:100}];assert.equal(ctx.computeEntityPeriodReturn(inv,{},'1Y').coveragePct,100);
inv.verificationStatus='unverified';assert.equal(ctx.computeEntityPeriodReturn(inv,{},'1Y').ret,null);
assert.equal(ctx.getSpyReturnForPeriod('3M'),null);
ctx.state.returnsData.isEstimate=true;assert.equal(ctx.getSpyReturnForPeriod('1Y'),null);
// Exercise the exact predicates used by the leaderboard.
for (const [coveragePct, eligible, caution] of [
  [0,false,false],[79.9,false,false],[79.999,false,false],
  [80,true,true],[80.1,true,true],[89.9,true,true],
  [89.999,true,true],[90,true,false],[90.1,true,false],[100,true,false]
]) {
  const e={ret:10,coveragePct};
  assert.strictEqual(ctx.isReturnRankEligible(e),eligible, 'eligibility at '+coveragePct);
  assert.strictEqual(ctx.isReturnCoverageCaution(e),caution, 'caution at '+coveragePct);
}
for (const ret of [null,undefined,NaN,Infinity,-Infinity,'10']) {
  assert.strictEqual(ctx.isReturnRankEligible({ret,coveragePct:100}),false);
}
for (const coveragePct of [null,undefined,NaN,Infinity,'90']) {
  assert.strictEqual(ctx.isReturnRankEligible({ret:10,coveragePct}),false);
}
for (const ret of [0,-10,10]) {
  assert.strictEqual(ctx.isReturnRankEligible({ret,coveragePct:80}),true);
}
ctx.state.returnsData.isEstimate=false;
inv.verificationStatus='xml_parsed';
for (const coveragePct of [79.9,80,89.9,90,100]) {
  inv.holdings=[{ticker:'AAPL',weight:coveragePct},{ticker:'OTHER',weight:100-coveragePct}];
  const calc=ctx.computeEntityPeriodReturn(inv,{},'1Y');
  assert.strictEqual(calc.coveragePct,coveragePct);
  assert.strictEqual(ctx.isReturnRankEligible(calc),coveragePct>=80);
  assert.strictEqual(ctx.isReturnCoverageCaution(calc),coveragePct>=80 && coveragePct<90);
  assert.strictEqual(ctx.isReturnRankEligible(ctx.computeEntityPeriodReturn(inv,{},'3M')),false);
  const mine=ctx.computePortfolioPeriodReturn({totalValue:100,items:[{ticker:'AAPL',value:coveragePct},{ticker:'UNKNOWN',value:100-coveragePct}]},{},'1Y');
  assert.strictEqual(mine.coveragePct,coveragePct);
  assert.strictEqual(ctx.isReturnRankEligible(mine),coveragePct>=80);
}
console.log('Return logic and coverage boundary tests passed');

// Exercise the exact geometry predicate used by the investor donut.
vm.runInContext(html.slice(html.indexOf('    function donutLabelFits('),html.indexOf('    function drawInvestorDonut(')),ctx);
const arc={x:0,y:0,innerRadius:50,outerRadius:100,startAngle:-Math.PI/4,endAngle:Math.PI/4};
assert.strictEqual(ctx.donutLabelFits(arc,75,0,20,12),true);
assert.strictEqual(ctx.donutLabelFits(arc,75,0,60,12),false);
assert.strictEqual(ctx.donutLabelFits(arc,55,0,20,12),false);
assert.strictEqual(ctx.donutLabelFits(arc,95,0,20,12),false);
assert.strictEqual(ctx.donutLabelFits({...arc,startAngle:-0.16,endAngle:0.16},75,0,20,20),false);
assert.strictEqual(ctx.donutLabelFits({...arc,startAngle:2*Math.PI-0.5,endAngle:2*Math.PI+0.5},75,0,20,12),true);
assert.strictEqual(ctx.donutLabelFits({...arc,startAngle:0,endAngle:2*Math.PI},75,0,20,12),true);
assert.strictEqual(ctx.donutLabelFits({...arc,endAngle:arc.startAngle},75,0,20,12),false);
assert.strictEqual(ctx.donutLabelFits(arc,NaN,0,20,12),false);
console.log('Donut label geometry tests passed');

// Translation dictionaries must remain in parity, and counts must follow the arrays.
const loc={state:{lang:'en'},SUPERINVESTORS:[1,2],MEGAFUNDS:[3],CONGRESS:[4],MEDIA_FUN:[5],ALL_ENTITIES:[1,2,3,4,5]};
vm.createContext(loc);
vm.runInContext(html.slice(html.indexOf('const I18N ='),html.indexOf('const STYLE_KO'))+html.slice(html.indexOf('    function entityCountVars('),html.indexOf('    function tStyle(')),loc);
assert.strictEqual(vm.runInContext('JSON.stringify(Object.keys(I18N.en).sort()) === JSON.stringify(Object.keys(I18N.ko).sort())',loc),true);
assert.strictEqual(loc.t('welcome.ctaExplore'),'View Top Investors’ Portfolios');
loc.state.lang='ko';
assert.strictEqual(loc.t('welcome.ctaExplore'),'주식 거장 포트폴리오 보기');
assert.strictEqual(loc.t('match.managerOnly'),'비교 대상만 보유');
loc.ALL_ENTITIES.push(6);loc.SUPERINVESTORS.push(6);
assert.strictEqual(loc.t('match.scopeAll'),'전체 (6)');
assert.ok(loc.t('header.subtitle').includes('슈퍼투자자 3'));
// A category move changes two tab counts but leaves the total unchanged.
for (const lang of ['en','ko']) {
  loc.state.lang = lang;
  const pools = {super: loc.SUPERINVESTORS, mega: loc.MEGAFUNDS, congress: loc.CONGRESS, media: loc.MEDIA_FUN};
  const checkTabs = () => {
    for (const [key, rows] of Object.entries(pools)) {
      const label = loc.t('cat.' + key);
      assert.ok(label.endsWith('(' + rows.length + ')'), lang + ' ' + label);
      assert.ok(html.includes('data-i18n="cat.' + key + '"'));
    }
  };
  checkTabs();
  pools.mega.push(pools.super.pop());
  checkTabs();
  pools.super.push(pools.mega.pop());
}
console.log('Localization parity and dynamic count tests passed');

const fresh = {};
vm.createContext(fresh);
vm.runInContext(html.slice(html.indexOf('    function freshnessStatus('),html.indexOf('    function renderFeedFreshness(')),fresh);
const now = Date.parse('2026-12-28T12:00:00Z');
assert.strictEqual(fresh.freshnessStatus('2026-12-24',5,now),'ok');
assert.strictEqual(fresh.freshnessStatus('2026-12-22',5,now),'old');
assert.strictEqual(fresh.freshnessStatus('2026-12-21T12:00:00Z',9,now),'ok');
assert.strictEqual(fresh.freshnessStatus('2026-12-18T12:00:00Z',9,now),'old');
assert.strictEqual(fresh.freshnessStatus('2026-12-25T12:00:00Z',3,now),'ok');
assert.strictEqual(fresh.freshnessStatus('2026-12-25T11:59:59Z',3,now),'old');
for (const invalid of [null,'','invalid','2027-01-01']) assert.strictEqual(fresh.freshnessStatus(invalid,5,now),'unknown');
console.log('Feed freshness tests passed');

const security = {URL};
vm.createContext(security);
vm.runInContext(html.slice(html.indexOf('    function safeHttpsUrl('),html.indexOf('    // ==================== I18N')) + html.slice(html.indexOf('    function escapeHtml('),html.indexOf('    function getSectorColor(')),security);
assert.strictEqual(security.safeHttpsUrl('https://www.sec.gov/Archives/test.htm'),'https://www.sec.gov/Archives/test.htm');
for (const url of ['javascript:alert(1)','data:text/html,test','http://example.com','//example.com','https://user:pass@example.com','https://example.com\n/test','https://','https://example.com/a b',null]) assert.strictEqual(security.safeHttpsUrl(url),null);
assert.strictEqual(security.escapeHtml('<img src=x onerror="alert(1)">'), '&lt;img src=x onerror=&quot;alert(1)&quot;&gt;');
assert.strictEqual(security.escapeHtml("'&"), '&#39;&amp;');
assert.ok(security.getSignalExternalLink({url:'javascript:alert(1)',ticker:'AAPL'},{}).url.startsWith('https://www.sec.gov/'));
assert.ok(!html.includes('href="${ext.url}"'));
assert.ok(!html.includes('>${inv.aum}</span>'));
console.log('External link and HTML escaping tests passed');

const csv = {TICKER_META:{},state:{returnsData:{isEstimate:false,tickers:{AAPL:{price:999}}}}};
vm.createContext(csv);
vm.runInContext(html.slice(html.indexOf('      function detectDelimiter('),html.indexOf('      function previewCsvDetection(')),csv);
let parsed = csv.parseSmartPortfolioCSV('Symbol,Quantity,Average Cost,Last Price\nAAPL,2.123456,100.1234,200.5678');
assert.strictEqual(parsed.mode,'positions');
assert.strictEqual(parsed.rows[0].shares,2.123456);
assert.strictEqual(parsed.rows[0].currentPrice,200.5678);
assert.strictEqual(parsed.rows[0].priceSource,'csv_snapshot');
parsed = csv.parseSmartPortfolioCSV('Symbol,Quantity,Cost Basis,Market Value\nAAPL,4,400,800');
assert.strictEqual(parsed.rows[0].currentPrice,200);
assert.strictEqual(parsed.rows[0].avgCost,100);
parsed = csv.parseSmartPortfolioCSV('Symbol,Quantity,Average Cost\nAAPL,4,100');
assert.strictEqual(parsed.rows.length,0);
assert.strictEqual(parsed.meta.incomplete[0],'AAPL');
parsed = csv.parseSmartPortfolioCSV('Symbol,Quantity,Last Price\nAAPL,4,200');
assert.strictEqual(parsed.rows.length,0);
assert.strictEqual(parsed.meta.incomplete[0],'AAPL');
parsed = csv.parseSmartPortfolioCSV('ticker,shares,avgCost,currentPrice\nAAPL,4,100,200');
assert.strictEqual(parsed.rows[0].currentPrice,200);
assert.strictEqual(parsed.rows[0].avgCost,100);
console.log('Brokerage CSV snapshot tests passed');

assert.ok(!html.includes("fetch('./data/returns.json'"));
assert.ok(!html.includes('data-tab="rankings"'));
assert.ok(!html.includes('id="btn-sync-prices"'));
assert.ok(!require('fs').existsSync(require('path').join(__dirname,'../data/returns.json')));
assert.ok(!require('fs').existsSync(require('path').join(__dirname,'../.github/workflows/update_returns.yml')));
console.log('Paused market feed checks passed');

const statsContext = {state:{portfolio:csv.parseSmartPortfolioCSV('ticker,shares,avgCost,currentPrice\nAAPL,20,150,250\nINTC,100,30,45\nNVDA,50,120,180'.replace(/\\\n/g,'\n')).rows}};
vm.createContext(statsContext);
vm.runInContext(html.slice(html.indexOf('    function getPortfolioStats('),html.indexOf('    function getInvestorSectorWeights(')),statsContext);
const snapshotStats = statsContext.getPortfolioStats();
assert.strictEqual(snapshotStats.totalValue,18500);
assert.strictEqual(snapshotStats.totalCost,12000);
assert.strictEqual(snapshotStats.totalGainDollar,6500);
assert.ok(Math.abs(snapshotStats.items.reduce((sum,x)=>sum+x.weight,0)-100)<1e-9);
console.log('CSV-only portfolio valuation passed');

// Exercise the pagination boundary after filtering and the two distinct Brookfield filings.
const polish = {};
vm.createContext(polish);
vm.runInContext(html.slice(html.indexOf('    function visibleSignals('),html.indexOf('    function signalImpact(')) +
  html.slice(html.indexOf('    function holdingsBasis('),html.indexOf('    function renderExplorerTable(')),polish);
for (const [total,limit,shown] of [[0,20,0],[25,20,25],[26,20,20],[81,80,81],[85,80,85],[86,80,80]]) {
  assert.strictEqual(polish.visibleSignals(Array(total),limit).length,shown);
}
for (const id of ['000095014226003149','000119312526473371']) {
  const url = 'https://www.sec.gov/Archives/edgar/data/1001085/' + id + '/ownership.xml';
  assert.strictEqual(polish.form4Reference({tier:'Form 4',url}).replace(/-/g,''),id);
  assert.strictEqual(polish.form4Reference({tier:'News',url}),'');
}
assert.strictEqual(polish.koreanNewsTitle({title_ko:'버크셔 하서웨이의 지분'}),'버크셔 해서웨이의 지분');
const combined = {category:'megafund',verificationStatus:'xml_parsed'};
assert.ok(polish.holdingsBasis(combined,true).includes('비중'));
assert.ok(polish.holdingsBasis(combined,false).includes('SEC XML parsed'));
assert.strictEqual(polish.holdingsBasis({category:'megafund'},false),'Illustrative basket');
console.log('News pagination, filing distinction and localized holdings labels passed');

// Use the real catalog and scoring functions. Quick picks must never enter the saved portfolio.
const quickContext = vm.createContext({assert, window:{addEventListener(){}}, navigator:{language:'en'}});
const appScript = html.split('<script>').pop().split('</script>')[0];
vm.runInContext(appScript + `
{
  const catalog = quickCatalog();
  const tickers = ['NVDA','TSLA','AAPL','AMD','VOO'];
  assert.equal(quickRows(tickers.slice(0,2),catalog),null);
  assert.equal(quickRows([...tickers,'MSFT','INTC','KO'],catalog),null);
  assert.equal(quickRows([...tickers.slice(1),'AMD'],catalog),null);
  assert.equal(quickRows([...tickers.slice(1),'CUSIP:123'],catalog),null);
  state.portfolio = [{ticker:'KO',shares:2,currentPrice:55,avgCost:50,sector:'Consumer Staples'}];
  const saved = JSON.stringify(state.portfolio);
  state.activeTab = 'matcher';
  for(const n of [3,4,5,6,7]) {
    state.matchPreview=quickRows([...tickers,'MSFT','INTC'].slice(0,n),catalog);
    for(const lang of ['en','ko']) {
      state.lang=lang;
      const results=computeSimilarityScores(), card=roastModel(results);
      const weights=Object.values(results.effective.tickerWeights);
      assert.equal(weights.length,n);
      assert(weights.every(w=>Math.abs(w-100/n)<1e-8));
      assert(card.mode.includes(n+(lang==='ko'?'개':'')+' × '+Number((100/n).toFixed(1))+'%'));
      assert(card.prompt.includes(String(n)));
      assert(buildPersonaSummaryText().includes(card.mode));
      assert(card.meters.every(([,v])=>Number.isFinite(v)&&v>=1&&v<=99));
      assert.equal(JSON.stringify(state.portfolio),saved);
    }
  }
  state.matchPreview = quickRows(tickers,catalog);
  for (const lang of ['en','ko']) {
    state.lang = lang;
    for (const unwrap of [false,true]) {
      state.unwrapETFs = unwrap;
      const {effective,superResults,megaResults} = computeSimilarityScores();
      assert.equal(Object.keys(effective.tickerWeights).length,5);
      for(const symbol of tickers) assert.strictEqual(effective.tickerWeights[symbol],20);
      assert.equal(effective.unwrappedEtfs.length,0);
      assert(superResults.length && megaResults.length);
      assert(superResults.every(r=>Number.isFinite(r.overall)));
      assert(buildPersonaSummaryText().includes(quickLabel()));
      assert.equal(getPortfolioStats().totalValue,110);
    }
  }
  state.matchPreview = null;
  assert.equal(computeSimilarityScores().effective.tickerWeights.KO,100);
  assert.equal(JSON.stringify(state.portfolio),saved);
}
`,quickContext);
console.log('Quick Match selection, weights, sharing and saved portfolio tests passed');

vm.runInContext(`
{
  const saved = JSON.stringify(state.portfolio);
  state.activeTab = 'matcher';
  state.matchPreview = quickRows(['NVDA','AMD','INTC','AAPL','TSLA'],quickCatalog());
  for (const lang of ['ko','en']) {
    state.lang = lang;
    const scores = computeSimilarityScores();
    const card = roastModel(scores);
    assert.equal(card.best.overall,scores.superResults[0].overall);
    assert.equal(card.mode,quickLabel());
    assert(roastModel(scores,0).joke.join(' ').includes(lang==='ko'?'반도체':'chips'));
    assert(card.meters.every(([,n])=>n>=0 && n<=100));
    assert(roastText(card).endsWith('https://jae-hur-01.github.io/gurumap/#quick-match'));
    assert(!roastText(card).includes('NVDA'));
  }
  state.matchPreview = null;
  assert.equal(JSON.stringify(state.portfolio),saved);
  state.portfolio = [];
  assert.equal(roastModel(computeSimilarityScores()),null);
}
`,quickContext);
console.log('Bilingual roast card tests passed');

vm.runInContext(`
{
  const lines = [...Object.values(roastLines).flat(),...Object.values(roastProfiles).flatMap(p=>p.lines)];
  assert.equal(lines.length,132);
  for (const lang of ['ko','en']) {
    state.lang=lang;
    const i=lang==='ko'?0:1;
    assert.equal(new Set(lines.map(pair=>pair[i].join(' '))).size,132);
    assert(lines.every(pair=>pair[i].length===2 && pair[i].every(line=>line.trim())));
    for (const [ticker,key] of Object.entries({SOXL:'soxl',TSLA:'tesla',NVDA:'nvda',AAPL:'apple',SCHD:'income'})) {
      state.portfolio=[{ticker,shares:1,currentPrice:10,avgCost:10,sector:'Technology'}];
      const scores=computeSimilarityScores();
      const first=roastModel(scores);
      assert.equal(first.joke,roastLines[key][0][i]);
      const next=roastModel(scores,1);
      assert.notEqual(first.joke,next.joke);
      assert.deepEqual(first.meters,next.meters);
      assert.equal(first.match,next.match);
      assert(roastText(next).includes(next.joke.join('\\n')));
    }
  }
}
`,quickContext);
console.log('132 roast pairs, ticker selection and stable scores passed');

vm.runInContext(`
{
  const catalog = quickCatalog();
  for (const id of 'SOXL SNDK WDC STX MU TQQQ SQQQ SOXS UPRO SPXL SPXS NVDL TSLL QLD SCHD VYM HDV SPYD JEPI JEPQ DVY NVDA AMD AVGO INTC TSM ASML QCOM SMH SOXX ARM MRVL AMAT LRCX KLAC'.split(' ')) {
    assert.equal(quickSearch(catalog,id.toLowerCase())[0]?.ticker,id);
  }
  for (const q of ['샌디스크','SanDisk',' sndk ']) assert.equal(quickSearch(catalog,q)[0].ticker,'SNDK');
  assert.equal(quickSearch(catalog,'속슬')[0].ticker,'SOXL');
  state.activeTab='matcher';
  state.lang='en';
  state.matchPreview=quickRows(['SOXL','SNDK','WDC','MU','STX'],catalog);
  assert(state.matchPreview.every(h=>h.weight===20));
  assert.equal(roastModel(computeSimilarityScores(),0).joke,roastLines.soxl[0][1]);
}
`,quickContext);
console.log('Quick Match extended catalog and SOXL card passed');

quickContext.directory = require('../data/us-tickers.json');
vm.runInContext(`
{
  const stocks=quickCatalog();
  const original=stocks.get('AAPL');
  extendQuickCatalog(stocks,directory.rows);
  assert.equal(stocks.get('AAPL'),original);
  assert.equal(quickSymbol(' brk-b '),'BRK.B');
  for (const input of ['USD','OTHER','<img>','CASH','A B','../','A..B']) assert.equal(quickSymbol(input),'');
  assert(directory.rows.length>7000);
  assert(directory.rows.every(([ticker])=>stocks.has(quickSymbol(ticker,true))));
  const extra=[...stocks.values()].filter(h=>h.unknownSector);
  assert(extra.length>5000);
  assert.equal(quickSearch(stocks,extra.at(-1).ticker)[0].ticker,extra.at(-1).ticker);
  const id=quickSymbol(' zztest99 ');
  stocks.set(id,{ticker:id,company:id,manual:true,unknownSector:true,sector:'Other'});
  state.activeTab='matcher';
  state.matchPreview=quickRows([id,...extra.slice(0,4).map(h=>h.ticker)],stocks);
  assert(state.matchPreview[0].manual);
  assert(computeSimilarityScores().superResults.every(r=>Number.isFinite(r.overall)&&r.sectorCosinePct===0));
  console.log('SEC snapshot and custom entries passed',stocks.size-1);
}
`,quickContext);

const salp = require('../data/holdings.json').investors.situational;
assert.equal(require('../config/entities.json').superinvestors.find(x=>x.id==='situational').cik,'0002045724');
assert.equal(salp.cik,'0002045724');
if (salp.accessionNumber==='0000935836-26-000610') {
  assert.equal(salp.optionsExcluded,18);
  assert.equal(salp.holdings.length,5);
  assert.equal(salp.holdings.reduce((n,h)=>n+h.valueUSD,0),532680878);
  assert(Math.abs(salp.holdings.reduce((n,h)=>n+h.weight,0)-100)<0.00001);
  assert(!salp.holdings.some(h=>['BE','NBIS','SNDK'].includes(h.ticker)));
}
vm.runInContext(`
{
  const inv=SUPERINVESTORS.find(x=>x.id==='situational');
  assert(FILING_ENTITIES.includes(inv));
  assert.equal(inv.style,'Tech');
  state.activeTab='matcher';
  state.matchPreview=quickRows(['SHAZ','CLSK','IREN','BTDR','FRMI'],quickCatalog());
  for (const lang of ['en','ko']) {
    state.lang=lang;
    const card=roastModel(computeSimilarityScores());
    assert.equal(card.best.investor.id,inv.id);
    assert.equal(card.best.sharedTickers.length,5);
    assert.equal(card.title,lang==='ko'?'특이점 선발대':'The Singularity Scout');
    assert.equal(roastModel(computeSimilarityScores(),1).joke,roastProfiles.situational.lines[0][lang==='ko'?0:1]);
  }
}
`,quickContext);
console.log('Situational Awareness filing, Quick Match and bilingual cards passed');

vm.runInContext(`
{
  assert.equal(Object.keys(roastProfiles).length,22);
  assert.equal(new Set(Object.values(investorArt)).size,24);
  assert.deepEqual([0,9.9,10,29.9,30,49.9,50,69.9,70,100].map(x=>roastTier(x,true)),
    ['사실상 남남','사실상 남남','같은 주식시장에 살고 있음','같은 주식시장에 살고 있음','어딘가 닮은 구석이 있음','어딘가 닮은 구석이 있음','투자 취향이 꽤 비슷해요','투자 취향이 꽤 비슷해요','잃어버린 쌍둥이','잃어버린 쌍둥이']);
  for (const investor of SUPERINVESTORS) {
    const profile=roastProfiles[investor.id];
    assert(investorArt[investor.id].startsWith('data:image/webp;base64,'));
    assert.equal(profile.lines.length,5);
    const cards=[];
    for (const lang of ['ko','en']) {
      state.lang=lang;
      const scores={...computeSimilarityScores(),superResults:[{investor,overall:38.2,sectorCosinePct:94.1}]};
      const m=roastModel(scores);
      assert.equal(roastModel(scores,1).joke,profile.lines[0][lang==='ko'?0:1]);
      assert(roastText(m).includes(m.caption));
      assert.equal(m.chemistry,lang==='ko'?'투자 궁합 94.1%':'Investment Chemistry 94.1%');
      assert(!roastText(m).includes('38.2%'));
      assert.deepEqual(m.meters,roastModel(scores,4).meters);
      assert(m.meters.every(([,value])=>Number.isInteger(value)&&value>=1&&value<=99));
      cards.push(m.meters.map(([,value])=>value));
    }
    assert.deepEqual(cards[0],cards[1]);
  }
}
`,quickContext);
console.log('24 illustrations, persona jokes, deterministic scores and tier boundaries passed');

for (const lang of ['en','ko']) {
  loc.state.lang=lang;
  assert.strictEqual(loc.t('match.scopeAll'),lang==='ko'?'전체 (6)':'All (6)');
  assert(!/[<>]/.test(loc.t('media.bannerTitle')+loc.t('media.banner')));
  assert(!loc.t('share.next').includes('↻'));
}
assert.match(html,/<strong data-i18n="media.bannerTitle">/);
assert.match(html,/id="share-next"[^>]*>\s*<svg[^>]*aria-hidden="true"/);
vm.runInContext(`
{
  for(const lang of ['en','ko']){
    state.lang=lang;
    assert(t('match.scopeAll').includes('('+ALL_ENTITIES.length+')'));
    for(const inv of MEDIA_FUN){
      const badge=getEntityStatusBadgeHtml(inv,true);
      assert(badge.includes('whitespace-normal') && !badge.includes('whitespace-nowrap'));
      assert(badge.includes(escapeHtml(lang==='ko'?inv.badgeKo:inv.badgeEn)));
    }
  }
}
`,quickContext);
console.log('Media banner, wrapping badges, match count and refresh icon passed');

const guideMarkup=html.slice(html.indexOf('id="welcome-modal"'),html.indexOf('id="share-card-modal"'));
const guideKeys=[...guideMarkup.matchAll(/data-i18n="((?:guide|faq|next)\.[^"]+)"/g)].map(m=>m[1]);
assert.equal((guideMarkup.match(/<details /g)||[]).length,7);
assert.equal(guideKeys.filter(k=>k.startsWith('faq.')).length,14);
assert.equal(guideKeys.filter(k=>k.endsWith('.title')).length,4);
for (const lang of ['ko','en']) {
  loc.state.lang=lang;
  for(const key of guideKeys){
    assert(loc.t(key).trim() && loc.t(key)!==key,key);
  }
  assert.equal(loc.t('next.arena.title'),'GuruMap Arena');
  assert.match(loc.t('next.status'),/검토 중|Under consideration/);
}
const controls=[...guideMarkup.matchAll(/data-guide="(\w+)" aria-controls="([^"]+)"/g)];
assert.deepEqual(controls.map(m=>m[1]),['intro','faq','next']);
const pages={};
const buttons=controls.map(([,guide,id])=>{
  assert(guideMarkup.includes('id="'+id+'"'));
  pages[id]={};
  return {dataset:{guide},getAttribute:()=>id,setAttribute(key,val){this[key]=val;}};
});
const dialog={querySelectorAll:()=>buttons,firstElementChild:{scrollTop:300}};
const guideCtx={document:{getElementById:id=>pages[id]}};
vm.runInNewContext(html.slice(html.indexOf('    function showGuide('),html.indexOf('    function openWelcomeModal(')),guideCtx);
for(const page of ['faq','next','intro']){
  guideCtx.showGuide(dialog,page);
  assert.equal(dialog.firstElementChild.scrollTop,0);
  for(const btn of buttons){
    const active=btn.dataset.guide===page;
    assert.equal(btn['aria-pressed'],String(active));
    assert.equal(pages[btn.getAttribute()].hidden,!active);
  }
}
console.log('Guide sections, seven bilingual FAQs and four roadmap ideas passed');

quickContext.themeFeed=require('../data/media_holdings.json').entities;
vm.runInContext(`
{
  assert.deepEqual(MEDIA_FUN.map(x=>x.id).sort(),['america_first','kr_retail','wall_street_tv']);
  for(const theme of MEDIA_FUN){
    assert(themeFeed[theme.id].holdings.length>=2);
    assert.equal(getSignalMediaEntity({investorId:theme.id},theme),theme.id);
    assert.equal(theme.nameKo,I18N.ko['theme.'+theme.id]);
    assert.equal(theme.nameEn,I18N.en['theme.'+theme.id]);
    assert(getEditorialPortraitSVG(theme).includes('data:image/webp;base64,'));
  }
  assert.equal(getSignalMediaEntity({headline:'Trump tariffs'},SUPERINVESTORS[0]),'');
}
`,quickContext);
console.log('Theme names, illustrations, feeds and news filters passed');

vm.runInContext(`
{
  for(const lang of ['en','ko']){
    state.lang=lang;
    const cards=SUPERINVESTORS.map(investor=>derivePersonaArchetype({items:[{}]}, {Financials:100},{investor,overall:38.2,sectorCosinePct:94.1}));
    assert.equal(new Set(cards.map(c=>c.title)).size,13);
    assert(cards.every(c=>c.tagline.includes('38.2%')));
    assert(cards[SUPERINVESTORS.findIndex(x=>x.id==='situational')].title.includes('AI'));
    assert(!derivePersonaArchetype({items:[{}]}, {}, {overall:0}).title.includes('AI'));
  }
}
`,quickContext);

vm.runInContext(`
{
  for(const [ticker,expected] of Object.entries({CNTY:'Consumer Discretionary',UAN:'Materials',BTDR:'Digital Infrastructure',CLSK:'Digital Infrastructure',IREN:'Digital Infrastructure'}))
    assert.equal(resolveFilingHolding({ticker,sector:'Industrials'}).sector,expected);
  for (const [cusip, ticker] of Object.entries({'78462F103':'SPY','464287200':'IVV','78463V107':'GLD'})) {
    const h=resolveFilingHolding({ticker:'CUSIP:'+cusip,cusip,sector:'Other',weight:11.2});
    assert.equal(h.ticker,ticker);
    assert.equal(h.weight,11.2);
    assert.notEqual(h.sector,'Other');
  }
  assert.equal(resolveFilingHolding({ticker:'TTWO',company:'TAKE-TWO INTERACTIVE SOFTWAR'}).company,'Take-Two Interactive');
  const holdings=makeHoldings([['GOOG',30],['GOOGL',70]]);
  assert.equal(companyPositions(holdings)[0].weight,100);
  assert.equal(holdings.length,2);
  const saved=SUPERINVESTORS[0].holdings;
  SUPERINVESTORS[0].holdings=holdings;
  state.matchPreview=quickRows(['GOOG','GOOGL','MSFT','KO','AAPL'],quickCatalog());
  const r=computeSimilarityScores().superResults.find(r=>r.investor===SUPERINVESTORS[0]);
  assert.equal(r.sharedTickers.length,1);
  assert.equal(r.myTickerMap['GOOG/GOOGL'],40);
  assert.equal(r.invTickerMap['GOOG/GOOGL'],100);
  SUPERINVESTORS[0].holdings=[{ticker:'NVDA',weight:99.991},{ticker:'KO',weight:0.007},{ticker:'SPOT',weight:0.002}];
  const tiny=computeSimilarityScores().superResults.find(r=>r.investor===SUPERINVESTORS[0]);
  assert(tiny.sharedTickers.includes('KO') && !tiny.mineOnly.includes('KO'));
  assert.equal(tiny.investorOnly.length+tiny.sharedTickers.length,3);
  assert.equal(tiny.tickerOverlapPct,0);
  assert.equal(comparisonWeight(tiny.invTickerMap.SPOT),'<0.1%');
  assert(explainMatch(tiny,0.5,true).summary.includes(dnaLabel(tiny)));
  const oldLang=state.lang;
  const oldThemes=new Map(themesByTicker);
  themesByTicker.clear();
  for(const symbol of ['MSFT','KO','AAPL']) themesByTicker.set(symbol,['test']);
  for(const coverage of [49.9,50]) {
    SUPERINVESTORS[0].holdings=makeHoldings([['MSFT',coverage],['SPOT',100-coverage]]);
    const score=computeSimilarityScores(false).superResults.find(r=>r.investor===SUPERINVESTORS[0]);
    assert.equal(score.themePct==null,coverage<50);
    for(const lang of ['ko','en']) {
      state.lang=lang;
      assert(chemistryLabel(score).startsWith(lang==='ko'?'투자 궁합':'Investment Chemistry'));
      if(coverage<50) assert.equal(dnaLabel(score),chemistryLabel(score));
      else assert(dnaLabel(score).startsWith(lang==='ko'?'스타일 DNA':'Style DNA'));
      assert(!formatMatchShared(score).includes('%'));
    }
  }
  state.lang=oldLang;
  themesByTicker.clear();
  oldThemes.forEach((tags,key)=>themesByTicker.set(key,tags));
  SUPERINVESTORS[0].holdings=saved;
}
`,quickContext);

assert.match(html,/class="share-formats [^"]+">\s*<button id="share-classic"/);
assert.match(html,/class="share-actions [^"]+">\s*<button id="btn-copy-persona-text"/);
assert(html.includes(".share-formats:has(#share-next:not([hidden]))"));
assert(!html.includes('Retry / 다시 시도'));
assert(!html.includes('Loading data… /'));
assert(!html.includes('Just explore '));

vm.runInContext(`
{
  const rows=['000095014226003149','000119312526473371'].map(id=>({investorId:'oaktree',tier:'Form 4',dateISO:'2026-11-24',headline:'Brookfield Form 4',ticker:'FORM4',url:'https://www.sec.gov/Archives/edgar/data/1001085/'+id+'/ownership.xml'}));
  const result=groupDuplicateNews([...rows,{...rows[1],dateISO:'2026-12-01'}]);
  assert.equal(result.length,2);
  assert.equal(result[0].relatedArticles[0].url,rows[1].url);
  assert(I18N.ko['congress.notice'].includes('예시'));
}
`,quickContext);

const themeButtons=Array.from(html.matchAll(/data-sig-media-ent="([^"]+)" data-i18n="(theme\.[^"]+)"/g),([,id,key])=>({id,getAttribute:()=>key}));
assert.equal(themeButtons.length,3);
quickContext.document={documentElement:{},getElementById:()=>null,querySelectorAll:sel=>sel==='[data-i18n]'?themeButtons:[]};
quickContext.themeButtons=themeButtons;
vm.runInContext(`
{
  for(const lang of ['ko','en','ko']){
    state.lang=lang;
    applyStaticI18n();
    const names=lang==='ko'?['🇺🇸 트럼프 정책 관련주','📺 짐 크레이머 언급주','🇰🇷 서학개미 인기주']:['🇺🇸 Trump Policy Watch','📺 Jim Cramer Watch','🇰🇷 Korean Retail Picks'];
    MEDIA_FUN.forEach((theme,i)=>{
      assert.equal(theme.name,names[i]);
      assert.equal(themeButtons.find(b=>b.id===theme.id).textContent,names[i]);
      for(const compact of [true,false])assert(getEntityStatusBadgeHtml(theme,compact).includes(lang==='ko'?'재미용 · 공시 아님 · 실제 보유/추천 아님':'For fun · Not a filing, actual holdings or recommendations'));
      assert.equal(getEntityById(theme.id).name,names[i]);
      assert(getEditorialPortraitSVG(theme).includes('theme-art'));
    });
  }
}
`,quickContext);
console.log('Bilingual theme switch, notices, art and filters passed');

vm.runInContext(`
{
  assert.equal(filingPeriodText('Q3 2026','ko'),'최신 13F 기준일 2026-09-30 · 공시 마감 2026-11-16');
  assert.equal(filingPeriodText(null,'en'),'13F date unavailable');
  assert.equal(filingPeriodText('Q1 2030','en'),'Latest 13F period end 2030-03-31');
  for(const lang of ['ko','en']){
    state.lang=lang;
    assert(getEntityStatusBadgeHtml(CONGRESS[0]).includes(lang==='ko'?'샘플':'Sample'));
  }
}
`,quickContext);
assert(!/verification pending/i.test(html));

const officialSources = [
  'https://www.sec.gov/edgar/search/',
  'https://disclosures-clerk.house.gov/FinancialDisclosure',
  'https://efdsearch.senate.gov/search/home/'
];
for (const section of [html.slice(0, html.indexOf('id="congress-stock-act-banner"')),guideMarkup]) {
  assert(section.includes('data-i18n="gov.notice"'));
  for (const url of officialSources) assert(section.includes('href="'+url+'"'));
}
for (const lang of ['ko','en']) {
  loc.state.lang=lang;
  for (const key of ['gov.notice','gov.heading','gov.sec','gov.house','gov.senate','gov.about']) {
    assert(loc.t(key).trim() && loc.t(key)!==key);
  }
  assert(loc.t('explore.congressTitle').includes(lang==='ko'?'샘플':'Sample'));
}
console.log('Government sources and bilingual sample disclosures passed');

vm.runInContext(`
{
  for (const inv of ALL_ENTITIES) {
    assert(investorAliases[inv.id]?.some(name => /[가-힣]/.test(name)), inv.id);
  }
  for (const [query, id] of Object.entries({
    '워런버핏':'berkshire', 'Warren  BUFFETT':'berkshire', '드러켄 밀러':'duquesne',
    '드루켄밀러':'duquesne', '애크만':'pershing', 'BillAckman':'pershing',
    '돈나무':'ark', '캐시 우드':'ark', '블랙락':'blackrock', '블랙록':'blackrock',
    '아셴브레너':'situational', '펠로시':'pelosi', '서학 개미':'kr_retail'
  })) {
    assert.deepEqual(ALL_ENTITIES.filter(inv => investorNameMatches(inv, query)).map(inv => inv.id), [id], query);
  }
  assert(!ALL_ENTITIES.some(inv => investorNameMatches(inv, 'CTRI')));
}
`, quickContext);

vm.runInContext(`
{
  const items = [
    'Michael Burry Just Bought Broadcom Stock and Got Out of Nvidia',
    'Michael Burry buys Broadcom',
    'Michael Burry Bets Big on Broadcom Stock After Rival Exit',
    'Michael Burry Ditched His Nvidia Calls and Bought Broadcom',
    'Burry bets against Broadcom',
    'Burry sells AVGO',
    'Burry takes stake in Barratt',
    'Burry Bets Big on AVGO after earnings'
  ].map((headline, i) => ({headline, investorId:'scion', tier:'News', url:'https://example.org/'+i,
    dateISO:i===7?'2026-12-12':i===0?'2026-12-25':'2026-12-24'}));
  const groups = groupDuplicateNews(items);
  assert.equal(groups.length,5);
  assert.deepEqual(groups[0].relatedArticles.map(row=>row.url),items.slice(1,4).map(row=>row.url));
  assert.equal(groups[4].url, items[7].url);
  assert.equal(groupDuplicateNews(items.slice(0,4).reverse()).length,1);
}
`,quickContext);

vm.runInContext(`
{
  let saved = null;
  const storage = {getItem:()=>saved, setItem:(_,value)=>{ saved=value; }};
  const a={id:'first'}, b={id:'new'}, c={id:'third'};
  assert.equal(visitSignals([a],storage).size,0);
  assert.equal(visitSignals([{...a,title_en:'New translation'}],storage).size,0);
  newSignalIds=visitSignals([a,b,b],storage);
  assert.deepEqual([...newSignalIds],['new']);
  assert(!isNewStory(a));
  assert(isNewStory({...a,relatedArticles:[b]}));
  assert.equal(visitSignals([],storage).size,0);
  assert.equal(visitSignals([b,a],storage).size,0);
  assert.equal(visitSignals([c],{getItem:()=>saved,setItem:()=>{throw Error('quota')}}).size,0);
  saved='invalid';
  assert.equal(visitSignals([c],storage).size,0);
  visitSignals(Array.from({length:600},(_,i)=>({id:String(i)})),storage);
  assert.equal(JSON.parse(saved).length,500);
}
`,quickContext);

vm.runInContext(`
{
  const exposure = themeExposure({NVDA:60, MSFT:30, UNKNOWN:10});
  assert.equal(exposure.covered,90);
  assert.equal(exposure.vector.ai,40);
  assert.equal(Object.values(exposure.vector).reduce((sum,w)=>sum+w,0),90);
  assert.equal(themeExposure(companyWeights({GOOG:40,GOOGL:60})).covered,100);
}
`,quickContext);
quickContext.registry = require('../config/entities.json').superinvestors;
vm.runInContext(`
{
  const added = registry.filter(e=>e.nameKo);
  assert.equal(added.length,9);
  const fixture = Object.fromEntries(added.map(({id,cik})=>[id,{cik,verificationStatus:'xml_parsed',
    informationTableUrl:'https://www.sec.gov/Archives/edgar/data/'+Number(cik)+'/table.xml',holdings:[{ticker:'NVDA',weight:100}]}]));
  registerExpansion(registry,{});
  assert.equal(ALL_ENTITIES.length,32);
  registerExpansion(registry,fixture);
  registerExpansion(registry,fixture);
  assert.equal(new Set(ALL_ENTITIES.map(e=>e.id)).size,39);
  assert.equal(entityCountVars().entityCount,39);
  assert(!ALL_ENTITIES.some(e=>['lynch','fisher'].includes(e.id)));
  state.matchPreview=quickRows(['NVDA','MSFT','AMD'],quickCatalog());
  for(const item of added) {
    const inv=FILING_ENTITIES.find(e=>e.id===item.id);
    assert(inv && investorArt[inv.id] && classicProfiles[inv.id]);
    inv.holdings=fixture[inv.id].holdings.map(h=>({...h,sector:'Technology'}));
    for(const lang of ['ko','en']) {
      state.lang=lang;
      const scores=computeSimilarityScores();
      const best=scores.allResults.find(r=>r.investor===inv);
      assert(best.styleDNA>0 && best.styleDNA<=100 && best.themePct>0);
      const card=roastModel({...scores,superResults:[best]});
      assert(card.meters.every(([,v])=>Number.isFinite(v)));
      assert(roastText(card).includes(chemistryLabel(best)));
    }
  }
}
`,quickContext);

// A filing may describe real trades without proving any portfolio weight.
{
  const manager={id:'test',verificationStatus:'xml_parsed',filedDate:'2026-11-01',holdings:[
    {ticker:'ABC',weight:40,sector:'Tech'},{ticker:'XYZ',weight:60,sector:'Other'}]};
  const input={investorId:'test',tier:'Form 4',ticker:'ABC',dateISO:'2026-11-03',
    url:'https://www.sec.gov/Archives/edgar/data/1/000000000000000001/a.xml',
    baselineFiledDate:manager.filedDate,verificationStatus:'verified_post_baseline_delta',deltaWeight:2};
  const scope={URL,companyWeights:x=>x,getSignalsForInvestor:()=>[input],state:{lang:'en'},escapeHtml:String};
  vm.createContext(scope);
  vm.runInContext(html.slice(html.indexOf('    function inferSignalTier'),html.indexOf('    function getTierBadgeHTML'))+
    html.slice(html.indexOf('    function validActivityDate'),html.indexOf('    function getPortfolioStats(')),scope);
  const score=()=>scope.buildAdjustedHoldingsMap(manager,true);
  assert.equal(score().appliedCount,1);
  assert.equal(scope.buildAdjustedHoldingsMap(manager,false).appliedCount,0);
  for (const patch of [{verificationStatus:undefined},{tier:'News'},{deltaWeight:'2'},{deltaWeight:NaN},
    {baselineFiledDate:'2026-08-01'},{dateISO:'2026-11-01'},{ticker:'FORM4'},{deltaWeight:-45}]) {
    scope.getSignalsForInvestor=()=>[{...input,...patch}];
    assert.equal(score().appliedCount,0);
    assert.equal(score().invTickerMap.ABC,40);
  }
  const trade={kind:'buy',issuer:'Demo',shares:'15',date:'2026-11-02'};
  assert(scope.activityHTML(manager,[{...input,activity:[trade]}]).includes('15 shares'));
  assert.equal(scope.activityHTML(manager,[{...input,activity:[{...trade,date:manager.filedDate}]}]),'');
  assert.equal(scope.activityHTML(manager,[{...input,tier:'News',activity:[trade]}]),'');
}

// Optional scenarios are computed on copies and never count the same stock twice.
{
  const scope={URL,matchFilings:[],state:{lang:'en'},companyWeights:x=>x,filingMatch:()=>true};
  vm.createContext(scope);
  vm.runInContext(html.slice(html.indexOf('    function inferSignalTier'),html.indexOf('    function getTierBadgeHTML'))+
    html.slice(html.indexOf('    function validActivityDate'),html.indexOf('    function getPortfolioStats(')),scope);
  const fund={id:'fund',name:'Example Fund',reportDate:'2026-09-30',filedDate:'2026-11-01',
    holdings:[{ticker:'ABC',weight:50,shares13F:100,cusip:'123456789'},{ticker:'DEF',weight:50}]};
  const before=JSON.stringify(fund);
  const filing=(date,tier,e)=>({investorId:'fund',dateISO:date,tier,category:'filing',
    url:'https://www.sec.gov/Archives/edgar/data/1/000000000000000001/'+date+'.xml',activity:[{date,...e}]});
  const stake=(date,owned)=>filing(date,'Schedule 13G',{kind:'stake',owned,cusip:'123456789',reporter:'Example Fund',security:'Common'});
  const first=stake('2026-10-31','100'),next=stake('2026-12-01','110');
  const trade=filing('2026-11-20','Form 4',{kind:'sell',shares:'20',symbol:'ABC'});
  const news={investorId:'fund',dateISO:'2026-12-01',tier:'News',category:'media',url:'https://example.org/1',headline:'Example Fund buys ABC'};
  const rows=[trade,trade,first,next,news,{...news,url:'https://example.org/2'}];
  const all={news:true,form4:true,schedule:true};
  const changes=(opts,list=rows)=>scope.estimateChanges(fund,list,opts);
  assert.equal(changes({}).length,0);
  assert.equal(changes(all).length,1);
  assert.equal(changes(all)[0].ratio,-0.2);
  assert.equal(changes({schedule:true})[0].ratio,0.1);
  assert.equal(changes({schedule:true},[next]).length,0);
  assert.equal(changes({news:true})[0].ratio,0.05);
  assert.equal(changes({news:true},[{...news,headline:'Should Example Fund buy ABC?'}]).length,0);
  scope.getSignalsForInvestor=()=>rows;
  assert.equal(scope.buildAdjustedHoldingsMap(fund,false).invTickerMap.ABC,50);
  assert(Math.abs(scope.buildAdjustedHoldingsMap(fund,false,all).invTickerMap.ABC-4000/90)<1e-8);
  assert.equal(JSON.stringify(fund),before);

  const filings = require('../config/match_filings.json');
  function netShares(id, ticker, cusip, shares13F, filedDate, options=all) {
    const investor = {id, filedDate, reportDate:'2026-09-30', holdings:[{ticker,cusip,weight:25,shares13F}]};
    const result = scope.estimateChanges(investor, filings, options);
    return result.length ? Math.round(result[0].ratio*shares13F) : 0;
  }
  assert.equal(netShares('ark','PSNL','71535D106',7119390,'2026-11-13'), -7118779);
  // Snapshot is Sep 30. Include the three November buys (1,164,926) before filing.
  assert.equal(netShares('soros','EVGO','30052F100',5518564,'2026-11-13'), 1595934 + 1164926);
  assert.equal(netShares('soros','EVGO','30052F100',5518564,'2026-12-22'), 2760860);
  assert.equal(netShares('icahn','MNRO','610236101',5078573,'2026-11-13'), -5078573);
  assert.equal(netShares('icahn','CTRI','155923105',14336044,'2026-11-13'), -8099432);
  assert.equal(netShares('icahn','CTRI','155923105',14336044,'2026-11-13',{form4:true}), -2922525);
  assert.equal(netShares('icahn','CTRI','155923105',14336044,'2026-11-13',{schedule:true}), -8099432);
}
