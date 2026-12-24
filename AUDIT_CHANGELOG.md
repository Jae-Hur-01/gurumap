# GuruMap correctness audit — replacement package

## Changes
- `index.html`: preserved the uploaded Best Match fix; removed synthetic benchmark and intermediate return curves. Replaced the curve with a trailing-period endpoint bar comparison. Recompute returns from currently displayed holdings and ticker returns rather than stale precomputed entity aggregates. Coverage includes OTHER and unmapped positions; no estimated starter returns. SPY is a pinned reference, not a ranked manager. Personal returns use actual held tickers, not illustrative ETF look-through. Archived/unverified superinvestors are excluded from return ranking. Removed unverified Scion holdings, handled empty explorer, labeled fallback snapshots, removed misleading verified-link claims, and removed $1 CDIV fallback.
- `data/holdings.json`, `config/entities.json`: mark all 13 supplied manager snapshots unverified pending actual EDGAR fetch; preserve claimed dates as claimed metadata, not confirmed filing dates. Scion has no holdings until historical filing is fetched. Berkshire label and UBER sector corrected. Unknown QoQ changes are null.
- `data/returns.json`: preserve supplied ticker snapshot (not independently verified); clear obsolete precomputed entity returns. Refresh with Actions.
- `data/signals.json`: label source-linked signals as not independently verified.
- `scripts/fetch_13f.py`: store accession, report and filing dates, filer name, CIK, information-table URL and parsing status. Unknown CUSIPs remain unmapped rather than invented ticker symbols. Non-option denominator explicitly labeled. Unknown QoQ changes remain null. A run with no parsed filings fails rather than claiming success.
- `scripts/fetch_returns.py`: per-period coverage, exclude unverified/archived manager data, use common SPY end date, fail if benchmark data missing.
- `scripts/validate_data.py`: provenance checks and explicit unverified warnings.
- `.github/workflows/*.yml`: serialize data-writing jobs and validate before publication; new validation workflow runs offline tests. `sw.js`: cache version bump and scoped cleanup.

## Tests performed locally
- Python XML fixture: option exclusion, actual weights and remainder, unmapped CUSIP, missing QoQ.
- Python coverage fixture: 100%, partial, zero, zero return.
- Node tests against actual HTML return functions: full/partial/zero coverage, unverified data exclusion, missing benchmark, estimated feed rejection.
- JS syntax, Python compilation, YAML parsing and JSON validator: pass. Validator intentionally reports 13 unverified snapshots.

## Deployment
1. Back up current repository; overlay files from replacement ZIP at repository root (including hidden `.github` and `tests`).
2. Set repository Actions secret `SEC_USER_AGENT` to an application name and real contact email, per SEC fair-access guidance.
3. Run **Sync 13F Holdings XML**. Inspect logs for each filer and check actual SEC filing identity/CIK. A successful XML parse is not independent verification of ticker mapping or filer identity.
4. After that workflow completes, run **Update Returns**. Check date and coverage, then run **Validate GuruMap** if not automatically triggered.
5. Reload Pages, test all tabs, including Scion and missing-data scenarios. Existing browser caches may need a hard refresh.

## Remaining limitations
- This environment cannot resolve SEC hosts or install yfinance; no live EDGAR or price refresh was performed. The uploaded ticker snapshot is retained, not independently validated. All supplied manager holdings are marked unverified until successful fetch; default superinvestor leaderboard may show N/A until then.
- Existing CIK registry and CUSIP mappings are not independently verified. SEC amendments, notices, historical filing pagination, and exact reporting-entity mapping need further work; current fetch selects latest original 13F-HR only. Top 15 plus OTHER, not full holdings list. Options excluded; value is non-option reported value, not total AUM. No actual QoQ comparison yet.
- Mega fund, Congress and media baskets remain illustrative. Signals and seed narratives are not independently verified. Match remains heuristic, including optional signal adjustment and ETF look-through. Embedded fallback remains separate and unverified; not automatically synchronized. CSV symbol validation is still syntactic, not exchange-verified; user-entered and demo prices may be stale.
- Current-basket trailing returns have look-ahead bias; not historical manager performance. Partial coverage is conditional on priced weight, not a full portfolio return. No real intermediate historical curve supplied.
- Full browser interaction and external CDN loading were not tested. No repository changes or Actions runs performed by this package.
