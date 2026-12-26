'use strict';
const arena = typeof module === 'undefined' ? ArenaLive : require('./live-game.js');
function parseDuel(hash) {
  const query = new URLSearchParams(hash.slice(1));
  const team = key => {
    const names = (query.get(key) || '').split(',');
    if (names.length !== 3 || new Set(names).size !== 3 || names.some(s => !arena.symbols.includes(s))) throw Error('team');
    return names;
  };
  const id = query.get('v1');
  const term = query.get('term');
  if (!/^[a-f0-9]{24}$/.test(id || '') || !Object.hasOwn(arena.terms,term)) throw Error('link');
  return {id,term,host:team('host'),guest:query.has('guest') ? team('guest') : null};
}
function duelScore(picks, bars, day) {
  const ratio = picks.reduce((sum,s) => sum + bars[day].closes[s]/bars[0].closes[s],0)/picks.length;
  return Math.round(10000 * (ratio - 1));
}
if (typeof module !== 'undefined') module.exports = {parseDuel,duelScore};
else {
  const el = id => document.getElementById(id);
  const bars = testSessions();
  const key = 'gurumap_duels_preview_v1';
  let ko = !navigator.language.startsWith('en');
  const t = (a,b) => ko ? a : b;
  let game, invalid, picks, term, day, recorded;
  let records = [];
  function loadRecords() {
    try {
      const saved = JSON.parse(localStorage.getItem(key));
      records = Array.isArray(saved) ? saved : [];
    } catch { records = []; }
  }
  function persist() {
    try { localStorage.setItem(key,JSON.stringify(records)); }
    catch { el('message').textContent = t('기기 저장 실패','Device storage unavailable'); }
  }
  function openLink() {
    recorded = false;
    invalid = false;
    game = null;
    picks = [];
    day = 0;
    if (location.hash) {
      try { game = parseDuel(location.hash); }
      catch { invalid = true; }
    }
    term = game?.term || 'week';
    el('link').hidden = true;
    el('message').textContent = '';
    draw();
  }
  function percent(bp) { return (bp/100).toFixed(2)+'%'; }
  function verdict(a,b) {
    return a === b ? t('무승부','Draw') : a > b ? t('초대자 승리','Host wins') : t('참가자 승리','Guest wins');
  }
  function draw() {
    document.documentElement.lang = t('ko','en');
    el('lang').textContent = t('EN','KO');
    el('title').textContent = t('친구와 1:1 대결','Challenge a friend');
    el('warning').textContent = t('테스트용 가상 종가 · 동일 비중','Simulated closes · Equal weights');
    el('guide').textContent = invalid ? t('초대 링크를 확인해 주세요.','Check your invitation link.')
      : game?.guest ? t('양쪽에서 같은 가상 거래일을 재생해요.','Replay the same simulated sessions on either device.')
      : game ? game.host.join(' · ')+t(' 팀의 초대입니다. 세 종목을 고르고 답장 링크를 보내세요.',' invited you. Pick three tickers and send back the match link.')
      : t('세 종목을 고르고 친구에게 초대 링크를 보내세요. 링크에 선택한 티커가 포함돼요.','Pick three tickers and send the invite. The link includes your picks.');
    el('setup').hidden = !!game?.guest || invalid;
    el('board').hidden = !game?.guest;
    el('period').textContent = t('대결 기간','Duration');
    el('term').replaceChildren(...Object.entries(arena.terms).map(([key,n]) => new Option(n+t('거래일',' sessions'),key)));
    el('term').disabled = !!game;
    el('term').value = term;
    el('picks').replaceChildren(...arena.symbols.map(symbol => {
      const btn = document.createElement('button');
      btn.textContent = symbol;
      const selected = picks.includes(symbol);
      btn.disabled = !selected && picks.length === 3;
      btn.setAttribute('aria-pressed',String(selected));
      btn.onclick = () => {
        picks = selected ? picks.filter(s=>s!==symbol) : [...picks,symbol];
        el('link').hidden = true;
        el('message').textContent = '';
        draw();
      };
      return btn;
    }));
    el('create').disabled = picks.length !== 3;
    el('create').textContent = game ? t('대결 시작 및 답장 링크 복사','Start and copy reply link') : t('초대 링크 복사','Copy invitation');
    el('reset').textContent = t('새 대결','New match');
    el('clear').textContent = t('전적 지우기','Clear record');
    el('record').textContent = t('이 기기의 대결 기록','Matches on this device');
    if (game?.guest) {
      const total = arena.terms[game.term];
      const host = duelScore(game.host,bars,day);
      const guest = duelScore(game.guest,bars,day);
      const done = day === total;
      el('winner').textContent = done ? verdict(host,guest) : t('대결 진행 중','In progress');
      el('dates').textContent = bars[day].date+' · '+day+' / '+total;
      el('host').textContent = t('초대자 ','Host ')+game.host.join(' · ')+'　'+percent(host);
      el('guest').textContent = t('참가자 ','Guest ')+game.guest.join(' · ')+'　'+percent(guest);
      el('advance').hidden = done;
      el('advance').textContent = t('다음 거래일','Next session');
      el('share').textContent = done ? t('결과 공유','Share result') : t('대결 링크 복사','Copy match link');
      if (done && !recorded) {
        recorded = true;
        loadRecords();
        const id = [game.id,term,...game.host,...game.guest].join('/');
        if (!records.some(r=>r.id===id)) {
          records = [{id,host,guest,term,teams:game.host.join('/')+' vs '+game.guest.join('/')},...records].slice(0,50);
          persist();
        }
      }
    }
    el('log').replaceChildren(...records.map(r=>{
      const li = document.createElement('li');
      li.textContent = verdict(r.host,r.guest)+' · '+arena.terms[r.term]+t('거래일 ',' sessions ')+r.teams+' · '+percent(r.host)+' / '+percent(r.guest);
      return li;
    }));
    el('clear').hidden = !records.length;
  }
  async function copy(text) {
    el('link').value = text;
    el('link').hidden = false;
    try {
      await navigator.clipboard.writeText(text);
      el('message').textContent = t('복사했어요.','Copied.');
    } catch {
      el('message').textContent = t('위 내용을 복사하세요.','Copy the text above.');
      el('link').select();
    }
  }
  el('create').onclick = () => {
    const id = game?.id || Array.from(crypto.getRandomValues(new Uint8Array(12)),v=>v.toString(16).padStart(2,'0')).join('');
    const query = new URLSearchParams({v1:id,term,host:(game?.host||picks).join(',')});
    if (game) {
      query.set('guest',picks.join(','));
      history.replaceState(null,'','#'+query);
      openLink();
    }
    copy(location.href.split('#')[0]+'#'+query);
  };
  el('advance').onclick = () => {
    if (day < arena.terms[term]) day++;
    el('link').hidden = true;
    el('message').textContent = '';
    draw();
  };
  el('share').onclick = () => {
    const summary = ['GuruMap Arena · '+el('warning').textContent,el('winner').textContent,el('dates').textContent,el('host').textContent,el('guest').textContent].join('\n');
    copy(day === arena.terms[term] ? summary+'\n'+location.href : location.href);
  };
  el('term').onchange = () => { term = el('term').value; el('link').hidden = true; el('message').textContent = ''; };
  el('lang').onclick = () => {ko=!ko;draw();};
  el('reset').onclick = () => {history.replaceState(null,'',location.pathname);openLink();};
  el('clear').onclick = () => {
    if (!confirm(t('전적을 지울까요?','Clear history?'))) return;
    records = [];
    persist();
    el('log').replaceChildren();
    el('clear').hidden = true;
  };
  window.addEventListener('hashchange',openLink);
  loadRecords();
  openLink();
}
