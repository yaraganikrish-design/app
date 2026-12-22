# Android 0.4 test build
Use GitHub Actions APK workflow or Android Studio with SDK 36, JDK 17, Gradle 8.11.1 and AGP 8.10.1. Debug APK is signed by temporary debug key; reinstalling a later build may require uninstalling the previous build (local drafts may be lost). Export metrics first; do not delete your app until you confirm. Verify signature and checksum.

Use Compose, add media and caption/hashtags, select destinations, use Queue copy-and-share-next, complete posting in the official receiving app and manually verify. Confirmed posts are never re-shared automatically. On Android, public metrics refresh directly for Bluesky and mastodon.social from user-entered public post links; others are manual/CSV or official platform page. No developer backend. See QA.md.
