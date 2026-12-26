const assert = require('node:assert/strict');
const {testSessions,performanceReport} = require('../arena/performance.js');
const sessions = testSessions();
const rows = [{ticker:'NVDA',shares:5,avgCost:50},{ticker:'OTHER',shares:1}];
const manager = {team:['AAPL','AXP','KO','GOOGL','BAC'],filed:sessions[4].date};
for (const days of [2,3,5,21]) {
  const report = performanceReport(sessions,rows,days,[manager]);
  assert.equal(report.entry.date,sessions.at(-1-days).date);
  assert.equal(report.covered.length,1);
  assert.equal(report.scores.length,days===21?0:1);
  assert.equal(report.gain,report.end.closes.NVDA/50-1);
  assert.equal(report.mine,report.end.closes.NVDA/report.entry.closes.NVDA-1);
}
assert.equal(performanceReport(sessions,[],5,[]).mine,null);
assert.throws(()=>performanceReport(sessions.slice(0,5),rows,5,[]));
console.log('Performance passed');
