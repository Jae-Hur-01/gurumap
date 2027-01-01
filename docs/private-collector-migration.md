# Private collector migration

Move collection and translation implementation to `Jae-Hur-01/gurumap-data` (proposed private repository). Keep the app, public schemas, published JSON, standalone validator and GitHub Pages in `Jae-Hur-01/gurumap`.

## Stage the private checkout

Run `python scripts/stage_private_collectors.py /path/to/gurumap-data` from the public checkout once the private checkout is available. The allowlist copies 12 collector and test files. Review the changes before committing. Keep Git credentials, workflow secrets, data snapshots and the public repository's history out of the staged copy.

## Keep the existing schedules

Use a GitHub App installation token scoped to **Contents read** on the private repository. Configure it through the workflow's secret store. Keep the existing public repository write credentials for committing generated data. Do not reuse the latter for private checkout access. Choose a reviewed immutable revision for the first rollout.

Update the SEC 13F, live signals, media and translation test workflows to load the private collectors into the runner's public working tree. The current scripts resolve config and data relative to their location, so piping a script directly from the private checkout would read the wrong directory. Use a temporary private checkout, copy only the approved collector paths into the public working tree, and stage only the intended generated JSON. Verify that retries on moving branches still have the pinned collector revision and reload current public configuration and data. Keep `scripts/validate_data.py` public for Pages and schema validation.

The output paths remain `data/holdings.json`, `data/signals.json` and `data/media_holdings.json`. The existing schedules, publication checks and data-write concurrency group should be preserved. Update translation workflow path filters when private changes can no longer trigger them via public paths.

## Cutover checks

1. Run collector tests in the private checkout. Run each collector against a temporary copy of current public config and data, then validate its output.
2. Run the public workflows using the private collector revision. Verify SEC audit and validation, generated-data commits and Pages builds. Check the three deployed JSON paths and the app in both languages.
3. Retire the public collector copies only after all three jobs successfully publish from the private checkout. Verify the next scheduled runs. Keep the prior working workflow revision available for rollback.

Moving files will leave old public commits accessible. Do not rewrite the public repository's history as part of the cutover.

## License and source records

No software license was identified at the public repository root. The owner should confirm the public app license and the distribution terms for the private collector code before adding license text. Record SEC EDGAR, original news sources and external reference-data mirrors separately from app and collector licensing. Preserve attribution and source URLs on generated records. Review the ticker mirror, third-party packages, fonts and graphical assets individually before applying any repository-wide license.

## Checks completed before cutover

- Staged the 12 allowlisted files in a separate directory and ran 21 Python tests.
- Validated the actual public Pages JSON with zero errors and warnings.
- Ran public card and matching tests against a fresh source snapshot.
- Confirmed successful recent 13F and live signal runs and successful Pages deployment. Private workflows have yet to run.
