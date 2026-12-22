"""Local-first creator workflow. No application backend or paid API."""
import json, re, time, urllib.parse, urllib.request, unicodedata
from pathlib import Path

PLATFORMS = {
    'YouTube':('https://studio.youtube.com/', 'https://studio.youtube.com/'),
    'Instagram':('https://www.instagram.com/', 'https://www.instagram.com/'),
    'Facebook':('https://www.facebook.com/', 'https://business.facebook.com/'),
    'X':('https://x.com/compose/post','https://x.com/'),
    'LinkedIn':('https://www.linkedin.com/feed/', 'https://www.linkedin.com/feed/'),
    'Bluesky':('https://bsky.app/','https://bsky.app/'),
    'Mastodon':('https://mastodon.social/','https://mastodon.social/'),
    'Threads':('https://www.threads.com/','https://www.threads.com/'),
    'Pinterest':('https://www.pinterest.com/','https://analytics.pinterest.com/'),
}

def tags(raw):
    values=[]; seen=set()
    for t in re.split(r'[\s,]+',raw):
        t=t.lstrip('#')
        if not t or len(t)>40 or not any(ch.isalnum() for ch in t) or not all(ch=="_" or unicodedata.category(ch)[0] in "LMN" for ch in t): continue
        key=t.casefold()
        if key not in seen: seen.add(key); values.append('#'+t)
        if len(values)==20: break
    return values

def caption(base, raw):
    existing={t.casefold() for t in tags(" ".join(re.findall(r"#[^\s#]+",base)))}
    extra=[t for t in tags(raw) if t.casefold() not in existing]
    return base.strip()+('\n\n' if base.strip() and extra else '')+' '.join(extra)

def next_destination(project):
    return next((p for p in PLATFORMS if p in project['destinations'] and project['status'].get(p,'draft')=='draft'),None)

def pending_destination(project):
    return next((p for p in PLATFORMS if p in project['destinations'] and project['status'].get(p)=='handoff'),None)

def destination_url(name, text):
    """Explicit review link; never submits a post. Text sent only when user opens the destination."""
    routes={'X':'https://twitter.com/intent/tweet','Bluesky':'https://bsky.app/intent/compose','Threads':'https://www.threads.com/intent/post'}
    url=routes.get(name)
    if url and text:
        query=urllib.parse.urlencode({'text':text},quote_via=urllib.parse.quote)
        if len(query)<=1800:return url+'?'+query
    return PLATFORMS[name][0]

def can_group_meta(project):
    return all(n in project['destinations'] and project['status'].get(n,'draft')=='draft' for n in ('Instagram','Facebook')) and caption(project['overrides'].get('Instagram',project['caption']),project['tags'])==caption(project['overrides'].get('Facebook',project['caption']),project['tags'])

def media_path_text(files):
    return ' '.join('"'+str(Path(f).resolve())+'"' for f in files if Path(f).is_file())

def new_project():
    import uuid
    return {'id':str(uuid.uuid4()),'title':'','caption':'','tags':'','files':[],'destinations':list(PLATFORMS),'status':{},'links':{},'overrides':{}}

def validate_link(value):
    """HTTPS post reference. Only designated public API hosts can be fetched."""
    p=urllib.parse.urlsplit(value.strip())
    if p.scheme!='https' or not p.hostname or p.username or p.password: raise ValueError('Enter a valid HTTPS post link.')
    return value.strip()

def parse_public_link(value):
    v=validate_link(value);p=urllib.parse.urlsplit(v)
    if p.port not in (None,443): raise ValueError('Only standard HTTPS public links are supported.')
    if p.hostname=='bsky.app':
        m=re.fullmatch(r'/profile/([A-Za-z0-9.:%_-]+)/post/([A-Za-z0-9._~-]+)/?',p.path)
        if m and re.fullmatch(r'[A-Za-z0-9.:-]+',urllib.parse.unquote(m[1])):
            return 'Bluesky',urllib.parse.unquote(m[1]),m[2]
    if p.hostname=='mastodon.social':
        m=re.fullmatch(r'/@[^/]+/([0-9]+)/?',p.path)
        if m:return 'Mastodon',m[1],None
    raise ValueError('Paste a public bsky.app post or mastodon.social status link. Other instances are not enabled in this build.')

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def get_json(url):
    # All callers use fixed, allowlisted HTTPS API endpoints; no arbitrary URL fetching.
    p=urllib.parse.urlsplit(url)
    if p.scheme!='https' or p.hostname not in ('public.api.bsky.app','mastodon.social') or p.username or p.password or p.port not in (None,443):raise ValueError('Unsupported API host')
    req=urllib.request.Request(url,headers={'Accept':'application/json','User-Agent':'UploadBench/0.4 public-metrics'})
    with urllib.request.build_opener(NoRedirect()).open(req,timeout=12) as res:
        raw=res.read(1024*1024+1)
    if len(raw)>1024*1024:raise ValueError('Response too large')
    return json.loads(raw)

def counter(obj,key):
    n=obj.get(key)
    return n if type(n) is int and 0<=n<=2**63-1 else None

def refresh_public(link, fetch=get_json):
    name,actor,key=parse_public_link(link)
    if name=='Bluesky':
        if actor.startswith('did:'):did=actor
        else:did=fetch('https://public.api.bsky.app/xrpc/app.bsky.actor.getProfile?'+urllib.parse.urlencode({'actor':actor})).get('did','')
        if not re.fullmatch(r'did:[a-z]+:[A-Za-z0-9.:%_-]+',did):raise ValueError('Unable to resolve Bluesky profile')
        uri=f'at://{did}/app.bsky.feed.post/{key}'
        posts=fetch('https://public.api.bsky.app/xrpc/app.bsky.feed.getPosts?'+urllib.parse.urlencode({'uris':uri})).get('posts',[])
        item=next((p for p in posts if p.get('uri')==uri),None)
        if not item:raise ValueError('Post is unavailable or not public')
        vals=[counter(item,k) for k in ('likeCount','replyCount','repostCount')];canonical=f'https://bsky.app/profile/{did}/post/{key}'
    else:
        item=fetch('https://mastodon.social/api/v1/statuses/'+actor)
        if item.get('id')!=actor or item.get('visibility') not in ('public','unlisted'):raise ValueError('Status is not a matching public post')
        vals=[counter(item,k) for k in ('favourites_count','replies_count','reblogs_count')];canonical=f'https://mastodon.social/api/v1/statuses/{actor}'
    if all(n is None for n in vals):raise ValueError('No public counts were returned')
    return {'platform':name,'post_id':canonical,'link':link,'source':'Public API snapshot','time':int(time.time()),'views':None,'likes':vals[0],'comments':vals[1],'shares':vals[2]}

def save_workspace(path, data):
    path.parent.mkdir(parents=True,exist_ok=True);tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(data,ensure_ascii=False),encoding='utf8');tmp.replace(path)

def load_workspace(path):
    if not path.exists():return {'projects':[new_project()],'metrics':[]}
    data=json.loads(path.read_text(encoding='utf8'))
    if not isinstance(data.get('projects'),list) or not isinstance(data.get('metrics'),list):raise ValueError('Invalid local workspace')
    if not data['projects']:data['projects'].append(new_project())
    return data
