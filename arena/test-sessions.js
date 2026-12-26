'use strict';
function testSessions() {
  const market = typeof module === 'undefined' ? ArenaLive : require('./live-game.js');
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

if (typeof module !== 'undefined') module.exports = testSessions;
