'use strict';
const $=id=>document.getElementById(id);
const key='gurumap_arena_preview_1';
const today=()=>new Date(Date.now()-new Date().getTimezoneOffset()*60000).toISOString().slice(0,10);
let saved={},ko=navigator.language.startsWith('ko'),challenge=null,invalid=false;
try{saved=JSON.parse(localStorage.getItem(key))||{};ko=saved.ko??ko}catch{}
let active=saved.active,log=saved.log||[];
const t=(a,b)=>ko?a:b;
const say=s=>$('msg').textContent=s;
function save(){
  try{localStorage.setItem(key,JSON.stringify({active,log,ko}))}
  catch{say(t('기기에 저장하지 못했어요.','Device storage unavailable.'))}
}
$('start').value=today();
$('start').max=today();
if(location.hash){
  try{challenge=invite(location.hash);if(challenge.start>today())throw Error()}
  catch{invalid=true;challenge=null}
}
const opponents=new Map();
function options(){
  const old=$('rival').value;
  $('rival').replaceChildren(...Array.from(opponents,([id,v])=>new Option(v.name,id)),new Option(t('친구','Friend'),'friend'));
  if(old)$('rival').value=old;
  $('friendbox').hidden=$('rival').value!=='friend';
  const r=opponents.get($('rival').value);
  $('lineup').textContent=r?r.date+' · '+r.team.join(' / '):'';
}
function setup(){
  $('setup').hidden=!!active;
  $('board').hidden=$('reset').hidden=!active;
  $('card').hidden=true;
  if(challenge&&!active){
    $('start').value=challenge.start;
    $('term').value=challenge.term;
    $('rival').value='friend';
    $('theirs').value=challenge.team.join(', ');
  }
  for(const id of ['start','term','rival','theirs'])$(id).disabled=!!challenge;
  options();
  if(active)board();
  if(invalid)say(t('초대 링크를 확인해주세요.','Invalid invite.'));
  else if(challenge)say(active?t('기존 대결을 끝낸 후 초대를 열 수 있어요.','End the current game to use this invite.'):t('친구의 초대 · 종목과 기간을 확인하세요.','Friend invite · Check the dates and picks.'));
}
function render(){
  document.documentElement.lang=ko?'ko':'en';
  const copy={
    performance:['Pro 수익률 비교 · 테스트','Pro performance · Test'],
    duel:['친구와 1:1 대결 · 테스트','Friend duel · Test'],
    live:['실제 종가 대결 · 2거래일~1개월','Market-close challenge · 2 trading days to 1 month'],
    practice:['⚡ 가격 입력 없이 7라운드 연습하기','⚡ Play 7 practice rounds · No prices needed'],
    lang:['EN','KO'],hero:['투자 대가를 이길 수 있을까?','Can you beat the gurus?'],
    intro:['3~7개 종목으로 친구나 대가의 상위 5종목과 대결하세요.','Pick 3–7 tickers and challenge a friend or a manager’s top five.'],
    choose:['대결 설정','Set up a match'],duration:['기간','Duration'],from:['시작일','Start date'],
    mylabel:['내 티커 · 쉼표로 구분','My tickers · comma separated'],vs:['상대','Opponent'],theirlabel:['친구의 티커','Friend’s tickers'],
    play:['대결 시작','Start match'],invite:['내 종목으로 친구 초대 링크 복사','Copy invite with my picks'],
    calculate:['결과 계산','Calculate result'],reset:['대결 종료 및 새 게임','End match and reset'],history:['이 기기의 전적','Local record'],
    share:['결과 복사','Copy result'],
    explain:['같은 기준의 시작가와 비교일 가격을 USD로 입력하세요. 휴장일은 직전 거래일 종가를 사용하세요. 입력값은 이 기기에 저장돼요.','Enter comparable USD prices on each date. Use the prior close on market holidays or weekends. Inputs stay on this device.'],
    note:['모의 대결 · 양쪽 모두 동일 비중입니다. 대가 팀은 선택한 공시 상위 5개를 재구성하며 실제 펀드 성과와 다릅니다. 가격과 티커는 미검증이며 배당·비용·세금은 제외합니다. 과거 대결에는 사후 정보가 포함될 수 있습니다.','Simulation · Both teams are equally weighted. Top-five filing baskets do not track actual fund performance. Unverified tickers and prices. Excludes dividends, fees and taxes. Historical matches may use hindsight.']
  };
  for(const [id,pair] of Object.entries(copy))$(id).textContent=t(...pair);
  $('term').options[0].text=t('1주','1 week');
  $('term').options[1].text=t('1개월','1 month');
  say('');setup();historyList();
}
function historyList(){
  const wins=log.filter(x=>x.diff>0).length,losses=log.filter(x=>x.diff<0).length;
  $('log').replaceChildren();
  $('history').textContent=t('이 기기의 전적','Local record')+' · '+wins+t('승 ','W ')+losses+t('패 ','L ')+(log.length-wins-losses)+t('무','D');
  for(const entry of log){
    const li=document.createElement('li');
    li.textContent=entry.end+' · '+(entry.name||t('친구','Friend'))+' · '+label(entry.diff);
    $('log').append(li);
  }
}
const label=d=>d===0?t('무승부','Draw'):d>0?t('🏆 승리','🏆 Victory'):t('아쉬운 패배','Defeat');
function board(){
  const a=active;
  $('dates').textContent=a.start+' → '+a.end;
  $('match').textContent=t('나','Me')+'  vs  '+(a.name||t('친구','Friend'));
  $('teams').textContent=a.mine.join(' · ')+'  /  '+a.other.join(' · ')+(a.date?' ('+a.date+')':'');
  const rates=$('rates');
  rates.replaceChildren();
  function row(...cells){
    const div=document.createElement('div');div.append(...cells);rates.append(div);
  }
  const asOf=today()<a.end?today():a.end;
  row('USD',a.start,asOf);
  for(const symbol of new Set([...a.mine,...a.other])){
    const cells=[0,1].map(i=>{
      const field=document.createElement('input');
      field.type='number';field.step='any';field.min='0';field.inputMode='decimal';
      field.setAttribute('aria-label',symbol+' '+(i?t('비교가','end'):t('시작가','start')));
      field.value=a.prices[symbol]?.[i]??'';
      field.oninput=()=>{
        (a.prices[symbol]??=['',''])[i]=field.value;
        delete a.result; if(i)a.priceDates[symbol]=asOf;
        $('card').hidden=true;say('');save();
      };
      if(i&&a.priceDates[symbol]!==asOf)field.value='';
      return field;
    });
    row(symbol,...cells);
  }
  if(a.result?.asOf===asOf)showResult(a.result);
}
function showResult(r){
  $('card').hidden=false;
  $('winner').textContent=r.final?label(r.me-r.them):t('진행 중','In progress');
  const amount=n=>n.toLocaleString('en-US',{style:'currency',currency:'USD'})+' ('+((n-100000)/1000).toFixed(2)+'%)';
  $('result').textContent=[active.start+' → '+r.asOf,t('나','Me')+'  '+amount(r.me),(active.name||t('친구','Friend'))+'  '+amount(r.them),t('모의 대결 · 직접 입력 가격 · 동일 비중','Simulation · Manual prices · Equal weight')].join('\n');
}
$('play').onclick=()=>{
  try{
    const mine=picks($('mine').value),r=opponents.get($('rival').value),other=r?.team||picks($('theirs').value);
    const start=$('start').value,term=$('term').value,end=finish(start,term);
    if(start>today()||start<'2000-01-01'||(r&&r.filed>start))return say(t('공시일 이후부터 오늘까지 선택하세요.','Choose a date from filing day through today.'));
    active={id:Date.now(),mine,other,name:r?.name,date:r?.date,start,term,end,prices:{},priceDates:{}};
    challenge=null;invalid=false;history.replaceState(null,'',location.pathname);say('');save();setup();
  }catch{say(t('팀마다 중복 없이 티커 3~7개와 날짜를 입력하세요.','Enter a date and 3–7 unique tickers per team.'))}
};
$('calculate').onclick=()=>{
  const a=active,final=today()>=a.end,asOf=final?a.end:today();
  try{
    const prices={};
    for(const s of [...a.mine,...a.other]){
      if(a.priceDates[s]!==asOf||!a.prices[s].every(Boolean))throw Error();
      prices[s]=a.prices[s].map(Number);
    }
    const me=score(a.mine,prices),them=score(a.other,prices);
    a.result={me,them,asOf,final};
    if(final)log=[{id:a.id,end:a.end,name:a.name,diff:me-them},...log.filter(x=>x.id!==a.id)].slice(0,100);
    say('');save();showResult(a.result);historyList();
  }catch{say(t('모든 가격을 확인하세요. 시작가는 0보다 커야 해요.','Check all prices. Starting prices must be positive.'))}
};
async function copy(s){
  try{await navigator.clipboard.writeText(s);say(t('복사했어요!','Copied!'))}
  catch{say(s)}
}
$('invite').onclick=()=>copy(location.origin+location.pathname+'#'+new URLSearchParams({team:active.mine.join(','),start:active.start,term:active.term}));
$('share').onclick=()=>copy('GuruMap Arena · '+$('winner').textContent+'\n'+$('result').textContent);
$('reset').onclick=()=>{
  if(!confirm(t('진행 중인 대결과 입력 가격을 지울까요? 전적은 유지돼요.','Clear this match and its prices? Completed records stay.')))return;
  active=null;say('');save();setup();
};
$('lang').onclick=()=>{ko=!ko;render();save()};
$('rival').onchange=options;
async function init(){
  try{
    const data=await (await fetch('../data/holdings.json')).json();
    for(const [id,v] of Object.entries(data.investors)){
      if(v.stale||v.status==='archived'||!['xml_parsed','sec_table'].includes(v.verificationStatus))continue;
      const team=v.holdings.slice().sort((a,b)=>b.weight-a.weight).slice(0,5).map(h=>h.ticker);
      try{if(team.length===5&&picks(team.join(',')).length===5)opponents.set(id,{team,name:v.name,date:v.reportDate,filed:v.filedDate})}catch{}
    }
  }catch{}
  render();
}
init();
$('png').onclick=()=>{
  const canvas=document.createElement('canvas');
  canvas.width=1080;canvas.height=1080;
  const ctx=canvas.getContext('2d');
  const bg=ctx.createLinearGradient(0,0,1080,1080);
  bg.addColorStop(0,'#111e40');bg.addColorStop(1,'#342961');
  ctx.fillStyle=bg;ctx.fillRect(0,0,1080,1080);
  function line(text,y,size,color='#f4f7ff'){
    ctx.font='bold '+size+'px system-ui,sans-serif';ctx.fillStyle=color;
    ctx.fillText(text,74,y,932);
  }
  const r=active.result;
  if(!r)return;
  const mint='#8df8cd';
  line('GuruMap   /   ARENA',110,46,mint);
  line($('winner').textContent,260,94);
  const lines=$('result').textContent.split('\n');
  line(lines[0],346,40,'#c1cdea');
  [r.me,r.them].forEach((value,i)=>{
    line(lines[i+1],496+i*176,50);
    ctx.fillStyle='#141b37';ctx.fillRect(74,534+i*176,932,24);
    ctx.fillStyle=i?'#b9adff':mint;
    ctx.fillRect(74,534+i*176,932*value/Math.max(1,r.me,r.them),24);
  });
  line(lines[3],894,36,mint);
  line(t('실제 투자 성과가 아닙니다','Simulated performance only'),964,32,'#c1cdea');
  const link=document.createElement('a');
  link.download='GuruMap-Arena-'+r.asOf+'.png';link.href=canvas.toDataURL();link.click();
};
