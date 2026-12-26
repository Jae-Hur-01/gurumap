'use strict';

const byId = id => document.getElementById(id);
const storageKey = 'gurumap_arena_live_v1';
let ko = !navigator.language.startsWith('en');
let match = null;
let feed = null;
let picks = [];
let term = 'two';
let loading = false;
let failed = false;
let storageFailed = false;
const t = (a, b) => ko ? a : b;

function loadMatch() {
  try { match = JSON.parse(localStorage.getItem(storageKey)); }
  catch { storageFailed = true; }
}

function save(next) {
  try {
    localStorage.setItem(storageKey, JSON.stringify(next));
    match = next;
    storageFailed = false;
  } catch { storageFailed = true; }
  render();
}

function render() {
  const copy = {
    title: ['실제 종가로 대결', 'Market-close challenge'],
    rules: [
      '종목 3개에 $100,000을 동일 비중으로 배분해 버크셔 비교 바스켓과 대결해요. 시작과 교체는 신청일 다음 미국 거래일 종가로 처리해요. 교체를 예약하지 않으면 그대로 보유해요.',
      'Split $100,000 equally across three tickers and take on the Berkshire basket. Entries and swaps use the close of the next US trading session after the request date. Hold by leaving your lineup alone.'
    ],
    duration: ['대결 기간', 'Challenge duration'],
    'pick-label': ['종목 3개 선택', 'Pick three tickers'],
    start: ['대결 시작', 'Start challenge'],
    refresh: ['종가 새로고침', 'Refresh closes'],
    'sell-label': ['팔 종목', 'Sell'],
    'buy-label': ['살 종목', 'Buy'],
    swap: ['한 종목 교체 예약', 'Schedule one swap'],
    reset: ['대결 종료', 'End challenge'],
    source: [
      'Finazon 미국 정규장 종가 · 미국 동부시간 기준 · 분할 조정, 배당·수수료 제외. 비교 바스켓은 버크셔 공시 기반 5종목 동일 비중입니다. 대결은 이 브라우저에 저장돼요.',
      'Finazon regular-session closes · US Eastern time · split-adjusted, excluding dividends and fees. The Berkshire comparison is an equal-weight five-stock filing basket. Your match is saved in this browser.'
    ]
  };
  for (const [id, pair] of Object.entries(copy)) byId(id).textContent = t(...pair);
  document.documentElement.lang = t('ko', 'en');
  byId('lang').textContent = t('EN', 'KO');
  const labels = {
    two: t('2거래일', '2 trading days'), three: t('3거래일', '3 trading days'),
    week: t('1주 · 5거래일', '1 week · 5 trading days'),
    month: t('1개월 · 21거래일', '1 month · 21 trading days')
  };
  byId('term').replaceChildren(...Object.entries(labels).map(([key, name]) => new Option(name, key)));
  byId('term').value = term;
  byId('refresh').disabled = loading;
  byId('notice').textContent = storageFailed ? t('기기에 대결을 저장하지 못했어요.', 'This browser could not save the match.')
    : loading ? t('종가를 확인하고 있어요.', 'Checking closing prices.')
    : failed ? t('최신 종가를 불러오지 못했어요. 잠시 후 다시 확인해 주세요.', 'Latest closes unavailable. Try refreshing later.')
    : feed ? t('공개된 최신 종가 ', 'Latest published close: ') + feed.sessions.at(-1).date
    : '';
  byId('setup').hidden = !!match;
  byId('start').disabled = !feed || failed || picks.length !== 3;
  byId('picks').replaceChildren(...ArenaLive.symbols.map(symbol => {
    const button = document.createElement('button');
    button.type = 'button';
    button.textContent = symbol;
    const selected = picks.includes(symbol);
    button.setAttribute('aria-pressed', String(selected));
    button.disabled = !selected && picks.length === 3;
    button.onclick = () => {
      picks = selected ? picks.filter(s => s !== symbol) : [...picks, symbol];
      render();
      Array.from(byId('picks').children).find(el => el.textContent === symbol)?.focus();
    };
    return button;
  }));
  byId('board').hidden = !match;
  if (!match) return;
  const status = feed ? ArenaLive.standings(match, feed) : null;
  byId('dates').textContent = labels[match.term] + ' · ' + (status?.entry
    ? status.entry + ' → ' + status.asOf + ' · ' + status.days + '/' + status.duration
    : t('첫 정산 가능일 ', 'First eligible date: ') + match.eligible);
  const diff = status?.final ? Math.round(status.me * 100) - Math.round(status.them * 100) : 0;
  byId('state').textContent = status?.final
    ? diff === 0 ? t('무승부', 'Draw') : diff > 0 ? t('🏆 승리', '🏆 Victory') : t('버크셔 팀 승리', 'Berkshire basket wins')
    : status?.entry ? t('대결 진행 중', 'Challenge in progress') : t('시작 종가 대기 중', 'Waiting for the entry close');
  const format = n => (n / 100000 - 1).toLocaleString(t('ko-KR', 'en-US'), {style:'percent', minimumFractionDigits:2, maximumFractionDigits:2});
  const scores = byId('scores');
  scores.replaceChildren();
  if (status?.entry) {
    for (const [name, amount] of [[t('내 수익률', 'Your return'), status.me], ['Berkshire', status.them]]) {
      const score = document.createElement('strong');
      score.textContent = name + ' ' + format(amount);
      scores.append(score);
    }
  }
  byId('lineup').textContent = (status?.team ?? match.team).join(' · ') + ' / Berkshire: ' + ArenaLive.benchmark.join(' · ');
  const pending = status?.pendingSwap;
  byId('pending').textContent = pending
    ? pending.sell + ' → ' + pending.buy + ' · ' + (status.final
      ? t('종료 전 체결 가능한 거래일 없음', 'No eligible session before the finish')
      : t('정산 대기 · 가능일 ', 'Pending · eligible from ') + pending.eligible)
    : '';
  byId('history').replaceChildren(...(status?.completed ?? []).map(({date, sell, buy}) => {
    const item = document.createElement('li');
    item.textContent = date + ' · ' + sell + ' → ' + buy;
    return item;
  }));
  byId('trade').hidden = !status?.entry || failed || !!pending || status.days >= status.duration - 1;
  if (!byId('trade').hidden) {
    for (const [id, symbols] of [['sell', status.team], ['buy', ArenaLive.symbols.filter(s => !status.team.includes(s))]]) {
      const select = byId(id);
      const previous = select.value;
      select.replaceChildren(new Option(t('선택하세요', 'Choose a ticker'), ''), ...symbols.map(s => new Option(s, s)));
      if (symbols.includes(previous)) select.value = previous;
    }
    updateSwap();
  }
}

function updateSwap() {
  byId('swap').disabled = !byId('sell').value || !byId('buy').value;
}

async function refresh() {
  if (loading) return;
  loading = true;
  render();
  try {
    const response = await fetch('../data/arena-closes.json', {cache: 'no-store'});
    if (!response.ok) throw Error('feed');
    feed = ArenaLive.validateFeed(await response.json());
    failed = false;
  } catch { failed = true; }
  finally { loading = false; render(); }
}

byId('lang').onclick = () => { ko = !ko; render(); };
byId('term').onchange = () => { term = byId('term').value; };
byId('refresh').onclick = refresh;
byId('sell').onchange = byId('buy').onchange = updateSwap;
byId('start').onclick = () => {
  if (feed && !failed && !match && picks.length === 3) save(ArenaLive.start(picks, term, feed));
};
byId('swap').onclick = () => {
  if (!match || !feed || failed || byId('trade').hidden) return;
  const next = ArenaLive.queueSwap(match, feed, byId('sell').value, byId('buy').value);
  byId('sell').value = byId('buy').value = '';
  save(next);
};
byId('reset').onclick = () => {
  if (confirm(t('현재 대결을 종료할까요?', 'End this challenge?'))) save(null);
};
window.addEventListener('storage', event => {
  if (event.key === storageKey) { loadMatch(); render(); }
});
window.addEventListener('focus', refresh);
loadMatch();
refresh();
