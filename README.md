# UploadBench — PC 0.8 / Android 0.6 — local-first creator workstation

Windows desktop first, Android mobile second. No UploadBench-operated backend, paid API calls, subscription, ads, credential collection or companion computer. These are developer test builds, not approved store releases.

## Start here
1. Windows: use Accounts → Sign in with the platform. UploadBench exchanges authorization codes automatically; never copy social access tokens or enter your normal social password in UploadBench. The app registration setup is required for certain providers. Android 0.6 still uses the previous credential workflow. The account identity is verified before it is saved. Tokens or app passwords may need renewal or revocation at the issuing platform.
2. Create a project, choose media, enter a shared caption and optional hashtag list, customize platform captions and select destinations.
3. Review compatible connected accounts and their visibility. Public posts require an explicit selection. Submit the batch once; media goes from your device to each official platform endpoint. Platforms process assets independently, so one batch is not an atomic transaction.
4. Review the per-platform receipt, draft or uncertain result. An accepted API response is not always proof of completion or visibility. Check the actual account before resetting an uncertain delivery to avoid duplicates. Use the assisted composer for remaining destinations.

## Windows direct test routes
| Destination | Direct support | Account requirements / limitations |
| --- | --- | --- |
| YouTube | One local video | OAuth Desktop app client JSON; private by default; explicit audience declaration of not made for kids. Unverified Google projects may be restricted to private video. |
| Bluesky | Text and up to four JPEG/PNG images | Browser OAuth (public localhost development client); recognized Bluesky-hosted did:plc accounts only. Images under 1 MB; metadata removed. Video assisted. |
| Mastodon | Text, images, one MP4 | Official OAuth on mastodon.social; private/unlisted/public; upload limit 40 MB each. |
| Facebook | Page text, one local JPEG/PNG, local video Reel | Facebook Login for Business; select authorized Page; public or platform draft; personal profiles unsupported. |
| Instagram | Local video Reel; one photo from an existing HTTPS image URL | Professional account and Facebook Login for Business authorization; no local photo via this route; public posting only. |
| Threads | Text; one image/video using an existing HTTPS media URL | Browser OAuth with a registered local HTTPS callback; no local media upload via this route; public posting only. |
| LinkedIn | Member text, one local JPEG/PNG or MP4 | OpenID/profile/w_member_social; native PKCE approval or owner-only app configuration; public; media upload and processing must be authorized. |
| Pinterest | Local photo or local video with a JPEG/PNG cover | Browser OAuth with registered local callback; select owned board; production access may require Standard approval. |
| X | Assisted composer only | No free official publish API is implemented. No automation of logged-in pages. |

## Windows 0.8 browser authorization setup (no token copying)

PC 0.8 is a **private developer test build**, not an approved multi-user consumer integration. The tokens are exchanged by UploadBench after browser consent, kept locally in Windows Credential Manager, and never entered by the user. Developer registration does not create an UploadBench backend. Confidential-client app secrets are entered locally **only by the developer who owns the registration** for private tests; do not distribute them or use this owner-test flow for third-party users. The app cannot grant itself platform permissions.

- **Mastodon:** Settings not required; click Sign in and approve through mastodon.social. Dynamic local application registration.
- **Bluesky:** Enter your public handle only. AT Protocol localhost public development client, PKCE, PAR and DPoP; official hosted did:plc accounts only. Production distribution needs published client metadata and tested provider support.
- **Google/YouTube:** Create a Google Cloud project, enable YouTube Data API v3, set up OAuth consent (test users), create Desktop app client. Download and import its JSON in Accounts → Developer setup; the app stores this configuration locally. Click Sign in with YouTube. Test with private videos first; unverified projects may be restricted to private uploads. No API key required for the OAuth path.
- **Facebook + Instagram:** Create an eligible Meta developer app with Facebook Login for Business, publishing permissions and a user-access-token configuration ID. Add the intended tester, assign Page content tasks, link an Instagram professional account. Register `http://localhost:8765/callback` if accepted in the developer test configuration. Enter the registered app ID, developer-owned app secret and configuration ID. Consent once and choose the Page and professional profile; permissions are verified. If the dashboard does not permit the local callback, this route cannot be used until Meta provides an approved alternative.
- **Threads:** Separate Threads app ID/secret; request threads_basic and threads_content_publish; configure a test role. Official Meta sample's localhost limitation requires a locally mapped hostname (the app uses uploadbench.local → 127.0.0.1), trusted local HTTPS certificate/key and registered callback `https://uploadbench.local:8766/callback`. The app never edits hosts files or certificate trust. Local certificate setup requires owner action. No backend is deployed.
- **LinkedIn:** App with Sign In with LinkedIn using OpenID Connect and Share on LinkedIn. Native PKCE uses a random loopback port and needs LinkedIn enablement. For your own private developer test only, a standard OAuth application with registered `http://localhost:8768/callback` and local app secret is an alternative if the developer console accepts it. No app secret in native mode. Reconnect when necessary. Programmatic refresh is used only if the owner-test app actually returns a refresh token.
- **Pinterest:** Developer app with required access tier; register `http://localhost:8767/callback`. Provide own app ID and secret privately in the setup screen. Sign in, choose an eligible owned board. Continuous refresh where supported. Trial/Standard access limits still apply.

Use Accounts → Connect next account to proceed individually, or Connect Facebook Page + Instagram together. Each identity is verified before saving, with no access-token copying. A connected identity does not prove that publishing is authorized or that a social media post was delivered. Existing token-based records can be reconnected through the new browser flow. Disconnect removes the local account authorization; revoke in the platform settings separately. No production OAuth app credentials are bundled.

## Live account test plan (must be carried out by account owner)
Use Accounts → Prepare a live test draft and select only your designated test account(s). Never place private information in test posts. Test no-media text (Bluesky, Mastodon, Facebook, LinkedIn, Threads), then one JPEG/PNG for compatible platforms including Pinterest on a selected secret board when available, then a 9:16 MP4 for YouTube (private), Instagram (public only; designated test account), Facebook (draft), Mastodon and LinkedIn when compatible. Pinterest video needs cover; Threads media/Instagram photo tests require existing public HTTPS media. Do not choose public destinations unless their designated test account was verified. Preserve each real API receipt and verify visibility on the destination. A successful mocked test or packaged build is not a live-account publication.

## Analytics
Windows can refresh authorized YouTube video statistics and public Bluesky/mastodon.social engagement snapshots. Other official analytics dashboards and manual CSV reporting remain available, with unsupported metrics left blank. Analytics are not a claim of network-wide live coverage. Public measurements may lag.

## Builds and verification
Windows: Python 3.12/Tkinter; install `desktop/requirements.txt` then run `python desktop/UploadBench.py`. CI runs unit tests, public API connectivity checks, desktop GUI and packaged EXE smoke checks. Android uses SDK 36, Gradle 8.11.1 and AGP 8.10.1; CI compiles, lints and verifies debug signature. Neither automated fixture tests nor a successful build certify live account publishing. Verify your own authorized test accounts from the installed application with known test content; use private/draft/secret mode where allowed and explicitly opt in to any public test. Do not share account tokens or secrets in issue trackers or chats.

Windows executable is unsigned and may show a reputation warning. Android APK uses a debug signature, which may not match previous CI installations; back up your local project data before uninstalling an older version. No live account write occurs in automated tests. 

## Android direct test routes
The mobile version implements the same eight official destination families on-device, with developer access tokens for YouTube, Mastodon and the five additional providers; Bluesky uses a revocable app password and refresh session. Android does not yet implement Google/Mastodon consumer OAuth or token refresh for developer-issued tokens. Account data is encrypted with an Android Keystore AES-GCM key; backup is disabled. Uploads use the selected content URI and known file length and stream media rather than copying all video bytes into memory. Android YouTube validates one MP4/MOV up to 4 GB; Bluesky can resize supported images; the other routes have similar conservative size/content limits to PC. Keep the app open during a batch. Closing it can interrupt HTTP requests; verify uncertain results in the official destination before retrying.
