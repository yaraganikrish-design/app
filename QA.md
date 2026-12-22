# UploadBench release gates
No commercial release until real-device checks pass. Every failed case should state the device, app version, file type, result and screenshots without private account data.

## Device test matrix
For each of 9 platforms (YouTube, Instagram, Facebook, X, LinkedIn, Bluesky, Mastodon, Threads, Pinterest), independently verify Android and iOS with:
- Current official app installed and authenticated by the user.
- Text only, single photo, multiple photos, video, mixed content as appropriate (not all platforms accept all formats).
- System share sheet shows actual target when compatible; app selection, caption handling and user-visible upload. If absent or incompatible, document fallback, not a verified integration.
- Verify actual resulting post in correct account; cancel/fail and confirm user never sees false success.
- Check two accounts where applicable; share sheet does not enforce selected account, so creator reviews identity.
- Test thumbnail file types and performance, 2 GB file where supported, URI revoked, file removed, no network, interrupted upload and user cancellation.
- Test projects: create, edit, duplicate media, delete one reference, reopen another, storage restart, rotation; never delete original content.
- Verify confirmed labels remain manual, explicit reset for re-sharing, reset confirmation status if replacing media, publication plans remain local.
- Analytics: empty, null values, quoted CSV fields, commas, CRLF, invalid header, negative values, duplicate IDs, blank fields, large inputs; no invented metrics, CSV export/import round-trip, remove/delete.
- Settings: no network permission in Android manifest, no accessibility access, no account credentials, no paid paywall, no background upload, clear local records without deleting original media or social posts.
- UI: accessible labels, keyboard and screen readers, 360x800 Android and 390x844 iPhone, larger font, light/dark iOS and dark Android, no clipped navigation or heading.
- Store: signed builds, app icons, screenshots from actual running device, truthful privacy disclosure, support page, optional tipping policy configured only if desired, reviewer instructions.

## Release policy
Zero operator backend, no required payment, no paid platform APIs. Do not claim universal automatic publishing or live unified analytics if implementation remains native user-assisted sharing and manual reported metrics. User-assisted sharing is not an API approval bypass. If a receiving platform does not allow a format or workflow, expose the limitation clearly. No scraping, hidden browser scripting, private API calls, credential extraction or anti-bot bypass.
