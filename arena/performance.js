'use strict';
const market = typeof module === 'undefined' ? ArenaLive : require('./live-game.js');
const sampleTeam = ['NVDA','TSLA','MSFT'].map(ticker => ({ticker,shares:10,avgCost:100}));

function testSessions() {
  const sessions = [];
  for (let d = new Date('2026-11-17T00:00Z'); sessions.length < 26; d.setUTCDate(d.getUTCDate()+1)) {
    const date = d.toISOString().slice(0,10);
    if ([0,6].includes(d.getUTCDay()) || date === '2026-11-26') continue;
    const closes = {};
    for (const [index,symbol] of market.symbols.entries()) {
      closes[symbol] = 100 + sessions.length * (index % 5 - 1) + (sessions.length % 3);
    }
    sessions.push({date,closes});
  }
  return sessions;
}

function performanceReport(sessions, rows, days, managers) {
  if (!Object.values(market.terms).includes(days) || sessions.length <= days) throw Error('history');
  const entry = sessions.at(-1-days), end = sessions.at(-1);
  const available = ticker => entry.closes[ticker] > 0 && end.closes[ticker] > 0;
  const basket = symbols => symbols.reduce((sum,s) => sum + end.closes[s]/entry.closes[s],0)/symbols.length - 1;
  const covered = rows.filter(p => available(p.ticker) && Number.isFinite(+p.shares) && +p.shares > 0);
  const value = prices => covered.reduce((sum,p) => sum + p.shares * prices[p.ticker],0);
  const paid = covered.reduce((sum,p) => sum + p.shares * p.avgCost,0);
  const scores = managers.filter(m => m.filed && m.filed < entry.date && m.team.length === 5 && m.team.every(available))
    .map(m => ({...m,rate:basket(m.team)}));
  return {entry,end,covered,scores,voo:basket(['VOO']),
    mine:covered.length ? value(end.closes)/value(entry.closes)-1 : null,
    gain:covered.length && covered.every(p => Number.isFinite(+p.avgCost) && +p.avgCost > 0) ? value(end.closes)/paid-1 : null};
}

if (typeof module !== 'undefined') module.exports = {testSessions,performanceReport};
else {
  const el = id => document.getElementById(id);
  let ko = !navigator.language.startsWith('en'), request = 0;
  const t = (a,b) => ko ? a : b;
  const percent = value => value.toLocaleString('en-US',{style:'percent',signDisplay:'exceptZero',minimumFractionDigits:2});
  async function get(path) {
    const response = await fetch(path,{cache:'no-store'});
    if (!response.ok) throw Error('feed');
    return response.json();
  }
  async function draw() {
    const seq = ++request;
    const demo = el('source').value === 'test';
    const period = el('period').value || 'week';
    document.documentElement.lang = t('ko','en');
    el('lang').textContent = t('EN','KO');
    el('title').textContent = t('포트폴리오 수익률 비교','Compare portfolio returns');
    el('sourceLabel').textContent = t('가격과 보유 종목','Prices and holdings');
    el('source').options[0].text = t('가상 종가 · 예시 포트폴리오','Simulated closes · Sample portfolio');
    el('source').options[1].text = t('Finazon 종가 · 내 포트폴리오','Finazon closes · My portfolio');
    el('periodLabel').textContent = t('비교 기간','Period');
    el('period').replaceChildren(...Object.entries(market.terms).map(([key,n]) => new Option(n+t('거래일',' sessions'),key)));
    el('period').value = period;
    el('reload').textContent = t('새로고침','Refresh');
    el('note').textContent = t('현재 보유 수량을 기간 내내 유지했다고 가정해요. 공시일 다음 거래일부터 비교 가능한 상위 5개 종목을 동일 비중으로 계산해요. VOO는 S&P 500 비교용 ETF입니다. 배당과 비용은 제외해요.','Assumes current quantities were held throughout. Filing baskets use equal weights for the top five after the filing date. VOO tracks the S&P 500. Excludes dividends and fees.');
    el('result').hidden = true;
    el('status').textContent = t('불러오는 중…','Loading…');
    try {
      let sessions, rows, managers;
      if (demo) {
        sessions = testSessions();
        rows = sampleTeam;
        managers = [{name:'Berkshire Hathaway',filed:'2026-11-16',team:market.benchmark}];
      } else {
        const [feed, filings] = await Promise.all([get('../data/arena-closes.json'),get('../data/holdings.json')]);
        sessions = market.validateFeed(feed).sessions;
        rows = (JSON.parse(localStorage.getItem('gurumap_portfolio_v2')) || []).filter(p => !p.isSample && p.priceSource !== 'sample');
        managers = Object.values(filings.investors).filter(m => !m.stale && m.status !== 'archived' && ['xml_parsed','sec_table'].includes(m.verificationStatus))
          .map(m => ({name:m.name,filed:m.filedDate,team:[...m.holdings].sort((a,b)=>b.weight-a.weight).slice(0,5).map(h=>h.ticker)}));
      }
      if (seq !== request) return;
      const r = performanceReport(sessions,rows,market.terms[period],managers);
      el('status').textContent = demo ? t('테스트용 가상 가격 · 예시 보유 종목','Test only · Simulated prices and holdings') : 'Finazon · '+r.end.date;
      el('range').textContent = r.entry.date+' → '+r.end.date;
      const scores = el('scores');
      scores.replaceChildren();
      function line(name,rate) {
        const row = document.createElement('div');
        row.className = 'row';
        const label = document.createElement('b'), result = document.createElement('strong');
        label.textContent = name;
        result.textContent = rate === null ? '—' : percent(rate);
        row.append(label,result);
        scores.append(row);
      }
      line(t('분석 가능 종목','Covered holdings')+' ('+r.covered.length+'/'+rows.length+')',r.mine);
      line('VOO · S&P 500',r.voo);
      for (const m of r.scores) line(m.name+' · '+m.filed,m.rate);
      el('basis').textContent = r.scores.length ? '' : t('해당 기간과 종가로 비교 가능한 공시가 없어요.','No eligible filing has complete prices for this period.');
      el('holdings').textContent = t('종목별 종가 · USD','Closing prices · USD');
      el('prices').replaceChildren(...rows.map(p => {
        const item = document.createElement('li');
        item.textContent = p.ticker+' · '+(r.covered.includes(p) ? r.entry.closes[p.ticker].toFixed(2)+' → '+r.end.closes[p.ticker].toFixed(2) : t('계산 제외','Excluded'));
        return item;
      }));
      el('cost').textContent = t('분석 종목 매입 원가 대비 ','Covered holdings vs cost ')+(r.gain===null?'—':percent(r.gain));
      el('result').hidden = false;
    } catch {
      if (seq === request) el('status').textContent = t('종가 또는 보유 내역을 확인할 수 없어요.','Closing prices or holdings unavailable.');
    }
  }
  el('lang').onclick = () => {ko = !ko; draw();};
  el('period').onchange = el('source').onchange = el('reload').onclick = draw;
  window.addEventListener('focus',draw);
  draw();
}
