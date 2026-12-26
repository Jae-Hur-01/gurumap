# Arena market-close challenge

The live challenge is linked from Arena. Choose three tickers and 2, 3, 5, or 21 US trading sessions. Both baskets enter at the close of the first US trading session after the Eastern calendar date the match was opened. The entry session is day zero. Holds are automatic. One pending swap can execute at the first eligible close before the final session. A swap reinvests only the sold position's value. The match and its orders live in the browser. This mode compares the player against the Berkshire basket on that device and has no shared leaderboard.

## Enable price updates

1. Confirm that the Finazon US Equities Basic subscription selected for the app permits the intended territories, public price JSON, and the publication history in this repository. The product listing describes commercial display and redistribution. Finazon's general terms default to personal use unless applicable commercial permissions are selected.
2. Add the licensed account's API key as the repository Actions secret `FINAZON_API_KEY`.
3. Set the repository Actions secret `ARENA_PUBLISH_TOKEN` to a credential scoped to writing content to this repository's publication branch. The workflow pushes the JSON from the default branch. Use a credential whose push triggers the existing Pages publication workflow. The default Actions token does not trigger a branch-source Pages build.
4. Set the Actions repository variable `ARENA_PUBLISH_CLOSES` to `true`, then run **Update Arena Closes** after the workflow reaches the default branch. Confirm that the file exists at `data/arena-closes.json` in the deployed site and that the latest included date matches Finazon's published close.
5. Validate the first live pull against known closes and confirm the vendor's daily timestamp convention. Fixture tests exercise the documented daily bar fields and supported date encodings. A paid live pull is required to verify actual responses for all 12 symbols.

The workflow runs after midnight Eastern following each scheduled US weekday close. It uses the NYSE trading calendar, regular-session data, split adjustment, and no dividend adjustment. It keeps the existing feed if a required close is missing. The workflow spaces time-series calls to fit the publicly listed five requests per minute. No key is shipped to the browser.

Product and terms
- https://finazon.io/dataset/us_stocks_essential/config
- https://finazon.io/dataset/us_stocks_essential
- https://finazon.io/terms
