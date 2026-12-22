# Platform integration feasibility (2026-12-22)

| Platform | Direct publishing candidate | Live analytics route | Current zero-backend fallback |
|---|---|---|---|
| YouTube | Official OAuth Data API; default quota and project review requirements; video upload | Authorized Analytics API; reports can lag | Native share / Studio, reported counts |
| Instagram | Professional account, approved Meta permissions; public media URL usually needed; resumable video upload available with appropriate Facebook Login for Business flow | Professional account insights with required permissions | Native share / Instagram, reported counts |
| Facebook | Page publishing through Meta app permissions; not personal profile automation | Page insights, appropriate roles and permission | Native share / Business Suite, reported counts |
| X | Official API charges per request / credits | Paid API and applicable account permissions | Native share / X, reported counts |
| LinkedIn | Official approved publishing scopes; personal and organization access differ | r_member_postAnalytics Community Management product access | Native share / site, reported counts |
| Bluesky | Authenticated AT Protocol user session, OAuth/PDS and applicable media rules | Public AppView engagement counts, cached; private views unavailable | Native share / site and public metric refresh |
| Mastodon | Instance OAuth, media endpoint, authorized status create; instance-specific limits | Public status counts: favourites, replies, boosts; no private impressions | Native share / site and mastodon.social public metric refresh |
| Threads | Requires approved publishing permission for ordinary users; media fetched from publicly reachable hosting | threads_manage_insights with authorization | Native share / site, reported counts |
| Pinterest | Authorized create Pin, suitable account/board and approved access | Pin analytics OAuth, owned Pins | Native share / site, reported counts |

The user requires no paid APIs and no developer backend. A single click can create a local queue and share/prepare content, not silently operate third-party UI or verify publication. Do not scrape logged-in pages, collect platform passwords, simulate touch/keyboard actions in apps, embed API secrets, or invent live metrics. Direct OAuth APIs can be explored when the appropriate permissions, consent, and platform constraints are established. Public metrics are opt-in, not private creator insights and not guaranteed truly real time.

Primary sources:
- Android share: https://developer.android.com/training/sharing/send
- YouTube quota: https://developers.google.com/youtube/data/guides/quota_and_compliance_audits
- YouTube Analytics authorization: https://developers.google.com/youtube/reporting/guides/authorization
- Instagram publishing: https://developers.facebook.com/documentation/instagram-platform/content-publishing
- Meta insights: https://developers.facebook.com/docs/insights/overview
- Threads posting: https://developers.facebook.com/documentation/threads/posts
- Threads insights: https://developers.facebook.com/documentation/threads/insights
- X pricing: https://docs.x.com/x-api/getting-started/pricing
- LinkedIn member statistics: https://learn.microsoft.com/en-us/linkedin/marketing/community-management/members/post-statistics
- Bluesky public API: https://bsky.network/docs/api-directory/
- Mastodon public data: https://docs.joinmastodon.org/client/public/
- Pinterest insights: https://developers.pinterest.com/docs/api/v5/pins-analytics/
