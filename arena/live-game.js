'use strict';

const ArenaLive = (() => {
  const terms = Object.freeze({two: 2, three: 3, week: 5, month: 21});
  const benchmark = Object.freeze(['AAPL', 'AXP', 'KO', 'GOOGL', 'BAC']);
  const symbols = Object.freeze(['NVDA', 'TSLA', 'SOXL', 'AAPL', 'MSFT', 'AMZN', 'GOOGL', 'KO', 'BAC', 'AXP', 'AMD', 'VOO']);
  const datePattern = /^20\d\d-\d\d-\d\d$/;
  const marketClock = new Intl.DateTimeFormat('en-CA', {
    timeZone: 'America/New_York', year: 'numeric', month: '2-digit', day: '2-digit'
  });

  function marketDate(now = new Date()) {
    const parts = Object.fromEntries(marketClock.formatToParts(now).map(({type, value}) => [type, value]));
    return parts.year + '-' + parts.month + '-' + parts.day;
  }

  function eligibleDate(feed, now) {
    const today = marketDate(now);
    const published = feed.sessions.at(-1).date;
    const day = new Date((today > published ? today : published) + 'T00:00:00Z');
    day.setUTCDate(day.getUTCDate() + 1);
    return day.toISOString().slice(0, 10);
  }

  function validateFeed(feed) {
    if (feed?.source !== 'Finazon' || !Array.isArray(feed.sessions) || !feed.sessions.length) throw Error('feed');
    let previous = '';
    for (const {date, closes} of feed.sessions) {
      if (!datePattern.test(date) || date <= previous ||
          !symbols.every(symbol => Number.isFinite(closes?.[symbol]) && closes[symbol] > 0)) throw Error('feed');
      previous = date;
    }
    return feed;
  }

  function start(team, term, feed, now) {
    if (!Object.hasOwn(terms, term) || team.length !== 3 || new Set(team).size !== 3 ||
        !team.every(symbol => symbols.includes(symbol))) throw Error('picks');
    return {team: [...team], term, eligible: eligibleDate(feed, now), swaps: []};
  }

  function equalWeight(team, prices) {
    return team.map(symbol => ({symbol, shares: 100000 / team.length / prices[symbol]}));
  }

  function value(positions, prices) {
    return positions.reduce((sum, {symbol, shares}) => sum + prices[symbol] * shares, 0);
  }

  function standings(match, feed) {
    const duration = terms[match.term];
    const sessions = feed.sessions.filter(session => session.date >= match.eligible).slice(0, duration + 1);
    if (!sessions.length) return {duration, days: 0, pendingEntry: true};
    const [entry, ...valuations] = sessions;
    const positions = equalWeight(match.team, entry.closes);
    const opponent = equalWeight(benchmark, entry.closes);
    const completed = [];
    let next = 0;
    for (const [index, {date, closes}] of valuations.entries()) {
      const swap = match.swaps[next];
      if (swap && swap.eligible <= date && index + 1 < duration) {
        const position = positions.find(p => p.symbol === swap.sell);
        position.shares *= closes[swap.sell] / closes[swap.buy];
        position.symbol = swap.buy;
        completed.push({date, sell: swap.sell, buy: swap.buy});
        next++;
      }
    }
    const last = sessions.at(-1);
    return {
      duration, days: valuations.length, entry: entry.date, asOf: last.date,
      team: positions.map(p => p.symbol), completed, pendingSwap: match.swaps[next],
      me: value(positions, last.closes), them: value(opponent, last.closes),
      final: valuations.length === duration
    };
  }

  function queueSwap(match, feed, sell, buy, now) {
    const status = standings(match, feed);
    if (!status.team || status.days >= status.duration - 1 || status.pendingSwap ||
        !status.team.includes(sell) || status.team.includes(buy) || !symbols.includes(buy)) throw Error('swap');
    return {...match, swaps: [...match.swaps, {sell, buy, eligible: eligibleDate(feed, now)}]};
  }

  return {terms, benchmark, symbols, marketDate, validateFeed, start, standings, queueSwap};
})();
if (typeof module !== 'undefined') module.exports = ArenaLive;
