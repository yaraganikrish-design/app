# UploadBench — PC 0.7 / Android 0.6 — local-first creator workstation

Windows desktop first, Android mobile second. No UploadBench-operated backend, paid API calls, subscription, ads, credential collection or companion computer. These are developer test builds, not approved store releases.

## Start here
1. Connect an eligible account using its official developer authorization (never enter your normal social account password). The account identity is verified before it is saved. Tokens or app passwords may need renewal or revocation at the issuing platform.
2. Create a project, choose media, enter a shared caption and optional hashtag list, customize platform captions and select destinations.
3. Review compatible connected accounts and their visibility. Public posts require an explicit selection. Submit the batch once; media goes from your device to each official platform endpoint. Platforms process assets independently, so one batch is not an atomic transaction.
4. Review the per-platform receipt, draft or uncertain result. An accepted API response is not always proof of completion or visibility. Check the actual account before resetting an uncertain delivery to avoid duplicates. Use the assisted composer for remaining destinations.

## Windows direct test routes
| Destination | Direct support | Account requirements / limitations |
| --- | --- | --- |
| YouTube | One local video | OAuth Desktop app client JSON; private by default; explicit audience declaration of not made for kids. Unverified Google projects may be restricted to private video. |
| Bluesky | Text and up to four JPEG/PNG images | Revocable app password; recognized Bluesky-hosted PDS only. Images under 1 MB; metadata removed. Video assisted. |
| Mastodon | Text, images, one MP4 | Official OAuth on mastodon.social; private/unlisted/public; upload limit 40 MB each. |
| Facebook | Page text, one local JPEG/PNG, local video Reel | Scoped Facebook Page token; public or platform draft; personal profiles unsupported. |
| Instagram | Local video Reel; one photo from an existing HTTPS image URL | Professional account and Facebook Login for Business authorization; no local photo via this route; public posting only. |
| Threads | Text; one image/video using an existing HTTPS media URL | Scoped token; no local media upload via this route; public posting only. |
| LinkedIn | Member text, one local JPEG/PNG or MP4 | OpenID/profile/w_member_social; public; media upload and processing must be authorized by LinkedIn. |
| Pinterest | Local photo or local video with a JPEG/PNG cover | Official token and owned board; secret or public board; production access may require Standard approval. |
| X | Assisted composer only | No free official publish API is implemented. No automation of logged-in pages. |

Meta, LinkedIn and Pinterest developer access may be restricted to test accounts or require review. No distributed OAuth client secrets are embedded; for the additional five providers, scoped test tokens must be issued by the official developer portal and entered into the local app. This is not yet universal consumer one-time login. All account credentials are held in the OS credential vault, not workspace JSON. Disconnect removes the local copy, not the platform authorization; revoke separately in the official account controls.

## Analytics
Windows can refresh authorized YouTube video statistics and public Bluesky/mastodon.social engagement snapshots. Other official analytics dashboards and manual CSV reporting remain available, with unsupported metrics left blank. Analytics are not a claim of network-wide live coverage. Public measurements may lag.

## Builds and verification
Windows: Python 3.12/Tkinter; install `desktop/requirements.txt` then run `python desktop/UploadBench.py`. CI runs unit tests, public API connectivity checks, desktop GUI and packaged EXE smoke checks. Android uses SDK 36, Gradle 8.11.1 and AGP 8.10.1; CI compiles, lints and verifies debug signature. Neither automated fixture tests nor a successful build certify live account publishing. Verify your own authorized test accounts from the installed application with known test content; use private/draft/secret mode where allowed and explicitly opt in to any public test. Do not share account tokens or secrets in issue trackers or chats.

Windows executable is unsigned and may show a reputation warning. Android APK uses a debug signature, which may not match previous CI installations; back up your local project data before uninstalling an older version. No live account write occurs in automated tests. 

## Android direct test routes
The mobile version implements the same eight official destination families on-device, with developer access tokens for YouTube, Mastodon and the five additional providers; Bluesky uses a revocable app password and refresh session. Android does not yet implement Google/Mastodon consumer OAuth or token refresh for developer-issued tokens. Account data is encrypted with an Android Keystore AES-GCM key; backup is disabled. Uploads use the selected content URI and known file length and stream media rather than copying all video bytes into memory. Android YouTube validates one MP4/MOV up to 4 GB; Bluesky can resize supported images; the other routes have similar conservative size/content limits to PC. Keep the app open during a batch. Closing it can interrupt HTTP requests; verify uncertain results in the official destination before retrying.
