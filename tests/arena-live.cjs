const assert = require('node:assert/strict');
const {terms, symbols, marketDate, validateFeed, start, standings, queueSwap} = require('../arena/live-game.js');

const closes = overrides => Object.assign(Object.fromEntries(symbols.map(symbol => [symbol, 100])), overrides);
const rows = [
  {date:'2026-12-24', closes:closes()},
  {date:'2026-12-28', closes:closes()},
  {date:'2026-12-29', closes:closes({NVDA:130, MSFT:80})},
  {date:'2026-12-30', closes:closes({NVDA:150, MSFT:100})},
  {date:'2026-12-31', closes:closes({NVDA:50, MSFT:110})},
  {date:'2027-01-04', closes:closes({MSFT:120})}
];
const feed = (sessions = rows) => validateFeed({source:'Finazon', sessions});
const entered = new Date('2026-12-26T02:00:00Z');
assert.equal(marketDate(entered), '2026-12-25');
assert.equal(marketDate(new Date('2026-06-02T03:59:00Z')), '2026-06-01');
const names = ['NVDA', 'TSLA', 'SOXL'];
assert.deepEqual(terms, {two:2, three:3, week:5, month:21});
for (const [term, duration] of Object.entries(terms)) {
  const match = start(names, term, feed(rows.slice(0, 1)), entered);
  assert.equal(match.eligible, '2026-12-26');
  assert.equal(standings(match, feed(rows.slice(0, 1))).pendingEntry, true);
  assert.equal(standings(match, feed(rows.slice(0, 2))).days, 0);
  const manyDays = Array.from({length:30}, (_, i) => ({
    date:new Date(Date.UTC(2027, 0, i+5)).toISOString().slice(0,10), closes:closes()
  }));
  const result = standings(match, feed([...rows, ...manyDays]));
  assert.equal(result.entry, '2026-12-28');
  assert.equal(result.days, duration);
  assert.equal(result.final, true);
  assert.equal(result.asOf, [...rows, ...manyDays][duration + 1].date);
}
const match = start(names, 'week', feed(rows.slice(0, 1)), entered);
const queued = queueSwap(match, feed(rows.slice(0, 3)), 'NVDA', 'MSFT', new Date('2026-12-29T15:00:00Z'));
assert.equal(queued.swaps[0].eligible, '2026-12-30');
assert.throws(() => queueSwap(queued, feed(rows.slice(0, 3)), 'NVDA', 'AAPL'));
assert.throws(() => queueSwap(match, feed(rows.slice(0, 3)), 'NVDA', 'TSLA'));
assert.equal(standings(queued, feed(rows.slice(0, 3))).pendingSwap.buy, 'MSFT');
const before = standings(match, feed(rows.slice(0, 4)));
const after = standings(queued, feed(rows.slice(0, 4)));
assert.ok(Math.abs(before.me - after.me) < 0.0001);
assert.deepEqual(after.team, ['MSFT','TSLA','SOXL']);
assert.ok(Math.abs(standings(queued, feed()).me - (60000 + 200000/3)) < 0.0001);
assert.equal(standings(queued, feed()).them, 100000);
assert.throws(() => validateFeed({source:'Finazon', sessions:[{date:'2026-12-29', closes:{NVDA:100}}]}));
assert.throws(() => feed([rows[1], rows[0]]));
assert.throws(() => start(['AAPL','AAPL','VOO'], 'week', feed(), entered));
console.log('Arena live settlement tests passed');
