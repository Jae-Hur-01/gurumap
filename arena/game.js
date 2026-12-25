// All prices come from the players. No broker or quote service.
function picks(text) {
  const a=text.trim().toUpperCase().split(/[\s,]+/);
  if(a.length<3||a.length>7||new Set(a).size!==a.length||
    a.some(t=>!/^([A-Z][A-Z0-9]{0,8})([.-][A-Z0-9]{1,3})?$/.test(t))) throw Error('picks');
  return a;
}
function finish(start,term){
  const d=new Date(start+'T00:00:00Z');
  if(d.toISOString().slice(0,10)!==start||!['week','month'].includes(term))throw Error('date');
  if(term==='week')d.setUTCDate(d.getUTCDate()+7);
  else {
    const day=d.getUTCDate();
    d.setUTCMonth(d.getUTCMonth()+2,0);
    d.setUTCDate(Math.min(day,d.getUTCDate()));
  }
  return d.toISOString().slice(0,10);
}
function score(team,prices){
  const total=team.reduce((sum,t)=>{
    const [a,b]=prices[t];
    if(!Number.isFinite(a)||a<=0||!Number.isFinite(b)||b<0)throw Error('price');
    return sum+b/a;
  },0);
  const cents=Math.round(10000000*total/team.length);
  if(!Number.isSafeInteger(cents))throw Error('price');
  return cents/100;
}
function invite(hash){
  const params=new URLSearchParams(hash.slice(1));
  const start=params.get('start'),term=params.get('term');
  if(!/^20\d\d-\d\d-\d\d$/.test(start))throw Error('date');
  finish(start,term);
  return {start,term,team:picks(params.get('team')||'')};
}
if(typeof module!=='undefined')module.exports={picks,finish,score,invite};
