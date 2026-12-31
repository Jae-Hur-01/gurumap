# Maintenance review

## Publication reliability

Update Live Signals now fetches the target branch before publishing. If upstream advanced, the disposable runner checkout is reset to that revision and collection, SEC recovery and validation are repeated. A rejected push retries this sequence, up to three attempts. The SEC findings file is regenerated as well.

Verified with a temporary bare Git remote and two working copies. An upstream change to both code and data invalidated stale generated data. Regeneration saw the new code and published regenerated data. A second run with no changes exited successfully. This simulation substitutes external collection commands, so it does not validate SEC availability or translation services.

## Code organization observations

The frontend combines portfolio calculations, news parsing, state and rendering in index.html, currently over 9,000 lines. fetch_signals.py combines SEC ingestion, translation, news filtering and publication data preparation in over 1,000 lines. This increases the scope of regression testing for small edits.

Recommended incremental changes

- Extract news parsing and event selection into a pure module with fixture tests.
- Extract Korean name and amount normalization into one shared translation stage.
- Pass explicit view options into portfolio estimation instead of reading global UI state.
- Add browser coverage for investor news, both languages and small screens. Existing card/model tests do not exercise every new DOM rendering path.
- Keep workflow publication tests separate from external SEC integration checks.

These are maintenance observations from the update workflow and news/frontend paths. This review is not an exhaustive audit of every repository file. No large code reorganization was performed in this change.
