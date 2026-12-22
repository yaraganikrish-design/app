# Android 0.3.0 — test APK build and install

**This ZIP contains source and a build workflow, not an APK.** The development environment used to make this revision had Java but did not have Android SDK, Android emulator, Gradle or a physical device. External SDK downloads timed out. No live social account uploads or visual/device QA have been completed. Do not submit this source as a verified working store release.

## Option A — private GitHub repository, build from a phone
1. Use a private GitHub repository in your own account. Upload the extracted contents of this ZIP to the repository root, including the hidden `.github/workflows/android-apk.yml`. Use an available Git client or a computer to upload if your browser does not support folder upload. Do not upload your personal media, social credentials, or signing secrets.
2. Ensure Actions is enabled and the repository has free included Actions quota remaining. Set spending limits so you cannot be charged for additional use. A manually triggered standard-runner job is provided, with a 20 minute timeout and five-day artifact retention. It has not been executed here. No app runtime service is required.
3. Open the repository's Actions tab → Build UploadBench Android test APK → Run workflow. Wait for the actual build and lint to pass. If it fails, keep the log for diagnosis; do not bypass errors.
4. Download the artifact, extract the APK and verify the build checksum if possible. Install the APK on your own Android phone. Android may request permission to install from the browser/file manager. Only install your own trusted build, then turn that permission off again.
5. The debug APK is for testing only. CI's temporary debug key may differ between builds; installing a new debug APK may require uninstalling the previous one (deleting its local drafts). Use a stable securely stored release signing key for actual distribution. Do not commit a release key.

## Option B — Android Studio
Open this project, install SDK 36 and JDK 17, sync Gradle 8.11.1 / Android Gradle Plugin 8.10.1, build a debug APK and install using Android Studio or file transfer. Run `gradle :app:assembleDebug :app:lintDebug`. The APK should be at `app/build/outputs/apk/debug/app-debug.apk` after a successful build.

## Nine destination device test
Use a non-sensitive test image and video you own. Sign in yourself using the official social apps. Create a project, select destinations, review captions and press each destination's action. Observe the actual selected app, media preview, caption transfer (or copy manually if ignored), choose the intended account, and cancel or post only when you explicitly want to publish. Verify in the official app before recording manual confirmation. Record receiving app version, device model, file, result, and whether the post was visible. A package lookup or share launch alone is not a real publication test.

| Destination | Candidate package | Local rules tested | Live handoff / publish |
|---|---|---|---|
| YouTube | com.google.android.youtube | single video, rejects empty/other/mixed | Pending |
| Instagram | com.instagram.android | requires media; no mixed photo/video | Pending |
| Facebook | com.facebook.katana | text, photo or video | Pending |
| X | com.twitter.android | text, photo or video | Pending |
| LinkedIn | com.linkedin.android | text, photo or video | Pending |
| Bluesky | xyz.blueskyweb.app | text, photo or video | Pending |
| Mastodon | org.joinmastodon.android | text, photo or video | Pending |
| Threads | com.instagram.barcelona | text, photo or video | Pending |
| Pinterest | com.pinterest | requires media; no mixed photo/video | Pending |

Rules are conservative local preflight checks, not verified platform capabilities. UploadBench dynamically checks whether the installed official app advertises the matching intent. If not, the app offers explicit manual alternatives; fallback to system share menu is not platform-specific proof. Some platforms may ignore metadata, reject formats, require user interaction or not expose compatible targets. Actual automated posting and live metrics remain unsupported. Do not confirm publication before checking it. No account credentials or mandatory payment.

UI QA: check composer, destination rows, nav, queue progress, dialogs, file picker thumbnails, different fonts/scale and rotation, keyboard covering fields, Android system bars, button taps, storage after reopening, missing installed target/cancellation, manual confirmation, CSV import/export. Run on your actual Android phone before declaring premium UI complete. iOS folder is the earlier 0.2 source, not redesigned or compiled in this Android pass.
