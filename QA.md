# UploadBench 0.4 verification gates
- PC Windows test build: local Python unit checks; real-window smoke across Compose, Queue, Analytics, Settings and projects; compiled executable smoke; public API read-only connectivity checks.
- Android test build: local Java tests for nine package routes, queue, CSV, hashtags and public metric URLs; compile, lint, signature, checksum and emulator navigation smoke if KVM is available.
- Verify receiving apps on your own phone: select real image and video, direct app handoff/fallback, caption text, manual publication confirmation and link. Test each of the nine independently. Do not use personal account passwords in tests or create test posts without explicit consent.
- PC browser handoff requires manually attaching files and finishing publication. Neither a successful handoff nor emulator navigation verifies a published post.
- Public metric test supports bsky.app and mastodon.social; counts may lag, and views are blank. Other seven platforms require separate approved/authorized routes or manual entries/CSV.
- Before production distribution, verify multiple devices, high font scale, accessibility, all nine receiving-app versions, media errors and account selection, backup/export, privacy and store review.
