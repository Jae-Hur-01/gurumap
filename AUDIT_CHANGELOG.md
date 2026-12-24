# GuruMap Financial-Data Accuracy & Logic Audit

## Fixed Now
1. **Filing classification separation (`scripts/fetch_signals.py`, `data/signals.json`, `index.html`)**
   - Separated `13F-HR`, `Schedule 13D`, `Schedule 13G`, `Form 4`, `Congressional PTR`, and `Media News` badges.
   - Re-tagged all 10 legacy `13F-HR` items previously misclassified as `13D/13G` and all 2 Congressional PTR items previously misclassified as `Form 4`.
   - Added runtime `inferSignalTier()` safeguard in `index.html` so older cached feeds still render accurate badges.
2. **Congressional PTR separation (`index.html`)**
   - Labeled Congress entities as `PTR Transaction Ranges · Not Exact Holdings` (`PTR 거래 범위 공시 · 실보유 비중 아님`).
3. **Returns Leaderboard accuracy (`index.html`)**
   - Defaulted Returns Leaderboard scope to `Superinvestors` (actual 13F filers) while keeping `Congress` and `Media & Fun` fully accessible and explicitly labeled `Hypothetical Basket`.
   - Updated `#returns-source-badge` to display `Mixed / Estimated` whenever `isEstimate !== false` or any displayed entity has `<99.5%` priced coverage.
4. **Berkshire Hathaway Institutional 13F labeling (`index.html`)**
   - Updated label to `Berkshire Hathaway · Institutional 13F` with factual note: Greg Abel CEO since Jan 2026, Howard Buffett Chairman since Sep 2026, Warren Buffett passed away Dec 1, 2026 (separate from personal estates).
5. **13F Value & Top Holdings wording (`index.html`)**
   - Replaced bare `AUM` sort label with `13F Reported Value` / `13F 공시 평가액순`.
   - Labeled 13F detail headers as `13F Value (Top Holdings)` and showed reporting period/filing date when present.
   - Changed header badge from `Q3 2026 · Live` to `Q3 2026 · 13F` so quarterly filings are not implied to be real-time.
6. **Missing QoQ change handling (`index.html`)**
   - Fixed `loadLiveHoldings()` overwriting `qChange` with `change: 0`.
   - Displayed `N/A` when `qChange` is `null`/`undefined` instead of coercing missing data to `0%` / `Hold`.
7. **Match Formula Transparency (`index.html`)**
   - Added a concise heuristic formula disclosure note inside the Match tab.
8. **Automated Validation (`scripts/validate_data.py`)**
   - Pure Python stdlib script validating schema, ISO dates, duplicate tickers, weight sums, filing tier accuracy, and missing live prices.

## Already Accurate
- `scripts/fetch_returns.py` uses `auto_adjust=False` (`Close` -> `price`, `Adj Close` -> total return %), and auto-unions `data/media_holdings.json` tickers.
- `scripts/fetch_media.py` clearly tags media baskets as non-13F entertainment/commentary feeds.
- `scripts/fetch_signals.py` includes `import re`, Korean Hangul preservation, and caps media items inside `MAX_SIGNALS = 40`.
- `index.html` CSV importer handles same-day `BUY`-before-`SELL` and `DUST_EPS = 0.001`.
- Match dual-donut legend disables click-to-hide (`onClick: () => {}`), and News tab defaults to `SEC Filings`.

## Remaining Manual / EDGAR Verification Limitations
- Full offline verification of every holding row against live SEC EDGAR 13F-HR XML/PDF filings and House/Senate PTR PDFs was not possible inside this sandbox.
- Starter snapshot `data/returns.json` contains estimated returns (`isEstimate: true`) and lacks `price` keys until GitHub Actions runs **Update Returns** live.
- Historical returns are current-holdings backtests (inherent look-ahead bias vs. historical trade timing), disclosed explicitly in the UI.
- `makeHoldings()` normalizes displayed top-holdings rows to sum to 100% for chart rendering; full SEC 13F position lists beyond the displayed top rows should still be consulted via the linked EDGAR filing.
