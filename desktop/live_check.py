"""Read-only connectivity smoke check, never publishes or prints post text."""
from core import get_json,refresh_public
import urllib.parse
checks=[]
try:
    p=get_json('https://public.api.bsky.app/xrpc/app.bsky.feed.getAuthorFeed?actor=bsky.app&limit=5')['feed'][0]['post'];uri=p['uri'].split('/');m=refresh_public('https://bsky.app/profile/'+uri[2]+'/post/'+uri[-1]);checks.append(('Bluesky',m['likes'] is not None))
except Exception as e: print('Bluesky live public check unavailable:',type(e).__name__);checks.append(('Bluesky',False))
try:
    a=get_json('https://mastodon.social/api/v1/accounts/lookup?acct=Mastodon');posts=get_json('https://mastodon.social/api/v1/accounts/'+a['id']+'/statuses?limit=5&exclude_reblogs=true');p=next(x for x in posts if x['visibility']=='public');m=refresh_public(p['url']);checks.append(('Mastodon',m['likes'] is not None))
except Exception as e: print('Mastodon live public check unavailable:',type(e).__name__);checks.append(('Mastodon',False))
for p,ok in checks:print(p+(': LIVE PUBLIC READ PASSED' if ok else ': LIVE PUBLIC READ NOT VERIFIED'))
