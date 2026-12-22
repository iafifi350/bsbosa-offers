# bsbosa offers

Collects discounted home appliances from B.TECH, Raneen and El Araby every 6 hours and saves them in `offers.json`.
The bsbosa app reads that file to show offers and send notifications.

Run by hand: Actions → offers → Run workflow.

## App updates
`app/bsbosa.apk` is the latest app and `app/version.json` says its version.
The app checks `version.json` and offers a one-tap update when `code` is higher than the installed one.
To release: replace the APK (signed with the same key), raise `code` and `name`, push.
