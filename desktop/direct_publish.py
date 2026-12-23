"""PC-native official connectors. Credentials stay in OS keyring; no UploadBench server.
No write request is retried after an ambiguous outcome. Other destinations remain assisted.
"""
import json, re, time, pathlib, mimetypes, datetime, secrets, hashlib, base64, webbrowser
from urllib.parse import urlsplit, urlencode, parse_qs
from http.server import BaseHTTPRequestHandler, HTTPServer
from core import tags

EXTRA_NAMES=('Facebook','Instagram','Threads','LinkedIn','Pinterest')
NAMES=('YouTube','Bluesky','Mastodon')+EXTRA_NAMES
SERVICE='UploadBench-direct-v1'
class ConnectError(ValueError): pass
def _vault_backend():
    import keyring
    if not keyring.get_keyring().__class__.__module__.startswith('keyring.backends.Windows'):
        raise ConnectError('Windows Credential Manager is not available.')
    return keyring
def _manifest(raw):
    if not raw:return None
    try:d=json.loads(raw)
    except (ValueError,TypeError):return None
    if isinstance(d,dict) and set(d)=={'_vault_id','_vault_chunks'}:
        if isinstance(d['_vault_id'],str) and re.fullmatch(r'[0-9a-f]{32}',d['_vault_id']) and type(d['_vault_chunks']) is int and 1<=d['_vault_chunks']<=128:return d
        raise ConnectError('Saved credential metadata is invalid. Reconnect the account.')
    return None
def _part(name,m,i):return name+'--'+m['_vault_id']+'--'+str(i)
def _clean_chunks(keyring,name,m):
    if m:
        for i in range(m['_vault_chunks']):
            try:keyring.delete_password(SERVICE,_part(name,m,i))
            except Exception:pass
def vault_get(name):
    keyring=_vault_backend()
    raw=keyring.get_password(SERVICE,name)
    if not raw:return None
    try:
        m=_manifest(raw)
        if m:
            parts=[keyring.get_password(SERVICE,_part(name,m,i)) for i in range(m['_vault_chunks'])]
            if any(not isinstance(v,str) or not v for v in parts):raise ConnectError('Saved credential is incomplete. Reconnect the account.')
            raw=''.join(parts)
        d=json.loads(raw)
        if not isinstance(d,dict):raise ValueError()
        return d
    except (ValueError,TypeError) as exc:
        if isinstance(exc,ConnectError):raise
        raise ConnectError('Saved credential is invalid. Reconnect the account.') from None
def vault_put(name,value):
    keyring=_vault_backend()
    raw=json.dumps(value,ensure_ascii=True,separators=(',',':'))
    old=_manifest(keyring.get_password(SERVICE,name))
    # WinVault credential blobs are size-limited. Use a small, generation-bound
    # manifest; each chunk remains independently encrypted by the OS credential vault.
    if len(raw)<=900:
        keyring.set_password(SERVICE,name,raw)
        _clean_chunks(keyring,name,old);return
    parts=[raw[i:i+900] for i in range(0,len(raw),900)]
    if len(parts)>128:raise ConnectError('Authorization is too large for secure local storage.')
    m={'_vault_id':secrets.token_hex(16),'_vault_chunks':len(parts)}
    marker=json.dumps(m,separators=(',',':'))
    try:
        for i,part in enumerate(parts):keyring.set_password(SERVICE,_part(name,m,i),part)
        keyring.set_password(SERVICE,name,marker)
    except Exception:
        try:
            if keyring.get_password(SERVICE,name)!=marker:_clean_chunks(keyring,name,m)
        except Exception:pass
        raise ConnectError('Could not save authorization securely. Reconnect the account.') from None
    _clean_chunks(keyring,name,old)
def vault_remove(name):
    keyring=_vault_backend()
    raw=keyring.get_password(SERVICE,name)
    if raw:
        m=_manifest(raw)
        keyring.delete_password(SERVICE,name)
        _clean_chunks(keyring,name,m)
def _blue_host(host):
    return host=='bsky.social' or bool(re.fullmatch(r'[a-z0-9.-]+\.host\.bsky\.network',host or ''))
def _url_ok(url):
    p=urlsplit(url)
    return p.scheme=='https' and not p.username and not p.password and p.port in (None,443) and (p.hostname=='mastodon.social' or _blue_host(p.hostname))
def req(method,url,token=None,**kw):
    import requests
    if not _url_ok(url):raise ConnectError('Unexpected platform service address.')
    h=dict(kw.pop('headers',{}))
    if token:h['Authorization']='Bearer '+token
    try:
        r=requests.request(method,url,headers=h,timeout=(12,150),allow_redirects=False,**kw)
    except requests.RequestException:
        raise ConnectError('Platform request interrupted. Check the actual post before retrying.') from None
    if not (200<=r.status_code<300):raise ConnectError(f'Platform returned HTTP {r.status_code}. Check account permissions and content requirements.')
    try:return r.json()
    except ValueError:raise ConnectError('Platform returned an unreadable response; check publication manually.') from None

def bluesky_connect(handle,password):
    if not re.fullmatch(r'[A-Za-z0-9.-]+',handle) or not re.fullmatch(r'[A-Za-z0-9]{4}(?:-[A-Za-z0-9]{4}){3}',password):
        raise ConnectError('Enter your Bluesky handle and a revocable app password, not your account password.')
    s=req('POST','https://bsky.social/xrpc/com.atproto.server.createSession',json={'identifier':handle,'password':password})
    if not all(s.get(k) for k in ('did','accessJwt','refreshJwt','handle')):raise ConnectError('Session was not authorized.')
    endpoint=next((x.get('serviceEndpoint') for x in (s.get('didDoc') or {}).get('service',[]) if x.get('id') in ('#atproto_pds',s.get('did','')+'#atproto_pds')),None)
    # Bluesky-hosted PDS only; never forward credentials to a host returned by an untrusted DID document.
    if not endpoint or not _url_ok(endpoint) or not _blue_host(urlsplit(endpoint).hostname) or urlsplit(endpoint).path not in ('','/'):
        raise ConnectError('This build supports only Bluesky-hosted accounts with a recognized PDS.')
    data={'label':s['handle'],'did':s['did'],'pds':endpoint.rstrip('/'),'access':s['accessJwt'],'refresh':s['refreshJwt']}
    vault_put('Bluesky',data);return data['label']
def bluesky_refresh(a):
    if a.get('mode')=='oauth':
        from bluesky_oauth import refresh
        return refresh(a)
    s=req('POST',a['pds']+'/xrpc/com.atproto.server.refreshSession',a['refresh'])
    if s.get('did')!=a['did'] or not s.get('accessJwt') or not s.get('refreshJwt'):raise ConnectError('Reconnect the Bluesky account.')
    a=dict(a,access=s['accessJwt'],refresh=s['refreshJwt'])
    vault_put('Bluesky',a);return a
def _mastodon_oauth():
    from oauth_local import LocalOAuthCallback, pkce, authorization_code
    verifier,challenge=pkce()
    with LocalOAuthCallback() as cb:
        scope='read:accounts write:media write:statuses'
        app=req('POST','https://mastodon.social/api/v1/apps',data={'client_name':'UploadBench','redirect_uris':cb.redirect_uri,'scopes':scope})
        params={'client_id':app['client_id'],'redirect_uri':cb.redirect_uri,'scope':scope,'response_type':'code','state':cb.state,'code_challenge':challenge,'code_challenge_method':'S256'}
        code=authorization_code(cb.open_and_wait('https://mastodon.social/oauth/authorize?'+urlencode(params),allowed_hosts={'mastodon.social'}))
        result=req('POST','https://mastodon.social/oauth/token',data={'grant_type':'authorization_code','client_id':app['client_id'],'client_secret':app['client_secret'],'redirect_uri':cb.redirect_uri,'code':code,'code_verifier':verifier,'scope':scope})
        token=result.get('access_token')
        if not isinstance(token,str) or len(token)<16 or any(c.isspace() for c in token):raise ConnectError('Mastodon authorization did not return a valid session.')
        return token
def mastodon_connect():
    token=_mastodon_oauth()
    info=req('GET','https://mastodon.social/api/v1/accounts/verify_credentials',token)
    a={'label':info['acct']+'@mastodon.social' if '@' not in info['acct'] else info['acct'],'id':info['id'],'access':token}
    a['mode']='oauth';vault_put('Mastodon',a);return a['label']
def youtube_config(source):
    try:cfg=source if isinstance(source,dict) else json.loads(pathlib.Path(source).read_text('utf-8'))
    except (ValueError,OSError):raise ConnectError('Select a valid official Google Desktop OAuth client JSON.') from None
    p=cfg.get('installed',{}) if isinstance(cfg,dict) else {}
    if not isinstance(p,dict) or not re.fullmatch(r'[A-Za-z0-9_-]+\.apps\.googleusercontent\.com',str(p.get('client_id',''))) or p.get('auth_uri')!='https://accounts.google.com/o/oauth2/auth' or p.get('token_uri')!='https://oauth2.googleapis.com/token' or not p.get('client_secret'):raise ConnectError('Select an official Google Desktop OAuth client JSON.')
    return {'installed':{k:p[k] for k in ('client_id','client_secret','auth_uri','token_uri')}}
def youtube_connect(source):
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build
    cfg=youtube_config(source)
    scopes=['https://www.googleapis.com/auth/youtube.upload','https://www.googleapis.com/auth/youtube.readonly']
    flow=InstalledAppFlow.from_client_config(cfg,scopes,autogenerate_code_verifier=True)
    from oauth_local import LocalOAuthCallback, authorization_code
    with LocalOAuthCallback() as cb:
        flow.redirect_uri=cb.redirect_uri
        url,_=flow.authorization_url(access_type='offline',prompt='consent',state=cb.state)
        code=authorization_code(cb.open_and_wait(url,allowed_hosts={'accounts.google.com'}))
        flow.fetch_token(code=code)
        creds=flow.credentials
    api=build('youtube','v3',credentials=creds,cache_discovery=False)
    items=api.channels().list(part='snippet',mine=True,maxResults=50).execute().get('items',[])
    if len(items)!=1:raise ConnectError('Select a single YouTube channel during authorization.')
    a={'label':items[0]['snippet']['title'],'id':items[0]['id'],'credentials':json.loads(creds.to_json())}
    a['mode']='oauth';vault_put('YouTube',a);return a['label']
def preflight(name,title,body,files,options=None):
    if name in EXTRA_NAMES:
        from extra_publish import preflight as other_preflight
        return other_preflight(name,title,body,files,options)
    paths=[pathlib.Path(x) for x in files]
    if any(not p.is_file() or p.stat().st_size==0 for p in paths):raise ConnectError('A local media file is missing or empty.')
    mime=[mimetypes.guess_type(str(p))[0] or '' for p in paths]
    if name=='YouTube':
        if len(paths)!=1 or not mime[0].startswith('video/'):raise ConnectError('YouTube needs exactly one video.')
        if not title.strip() or len(title)>100 or len(body)>5000:raise ConnectError('YouTube needs a title of 1–100 characters and description up to 5,000 characters.')
    elif name=='Bluesky':
        if len(body)>300 or (not body.strip() and not paths):raise ConnectError('Bluesky needs content and up to 300 characters.')
        if len(paths)>4 or any(t not in ('image/jpeg','image/png') for t in mime):raise ConnectError('Direct Bluesky publishing currently supports text and up to four JPEG/PNG images. Use assisted mode for video.')
        if any(p.stat().st_size>1000000 for p in paths):raise ConnectError('Choose images under 1 MB for this Bluesky release.')
    elif name=='Mastodon':
        if len(body)>500 or (not body.strip() and not paths):raise ConnectError('Mastodon needs content and up to 500 characters.')
        if len(paths)>4 or any(t not in ('image/jpeg','image/png','image/webp','video/mp4') for t in mime) or ('video/mp4' in mime and len(paths)!=1):raise ConnectError('Mastodon supports up to four images or one MP4 in this build.')
        if any(p.stat().st_size>40*1024*1024 for p in paths):raise ConnectError('This release limits Mastodon uploads to 40 MB each.')
    else:raise ConnectError('This destination is not connected for direct publishing.')
    return paths,mime
def _facet_tags(text):
    # Bluesky hashtags need UTF-8 byte offsets rather than character indexes.
    out=[]
    for m in re.finditer(r'(?<![\w#])#([^\W#]+)',text):
        tag=m.group(1)
        if not any(c.isalnum() for c in tag):continue
        out.append({'index':{'byteStart':len(text[:m.start()].encode()),'byteEnd':len(text[:m.end()].encode())},'features':[{'$type':'app.bsky.richtext.facet#tag','tag':tag}]})
    return out
def bluesky_publish(a,body,paths,mime):
    a=bluesky_refresh(a)
    if a.get('mode')=='oauth':
        from bluesky_oauth import request as oauth_request
        send=lambda method,url,**kw:oauth_request(method,url,a,**kw)
    else:send=lambda method,url,**kw:req(method,url,a['access'],**kw)
    record={'$type':'app.bsky.feed.post','text':body,'createdAt':datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')}
    facets=_facet_tags(body)
    if facets:record['facets']=facets
    if paths:
        import io
        from PIL import Image,ImageOps
        imgs=[]
        for p,m in zip(paths,mime):
            with Image.open(p) as img:
                img=ImageOps.exif_transpose(img);buf=io.BytesIO()
                if m=='image/jpeg':img.convert('RGB').save(buf,'JPEG',quality=88)
                else:img.convert('RGBA').save(buf,'PNG',optimize=True)
                raw=buf.getvalue();ratio={'width':img.width,'height':img.height}
            if len(raw)>1000000:raise ConnectError('An image exceeds the 1 MB limit after safe metadata removal.')
            blob=send('POST',a['pds']+'/xrpc/com.atproto.repo.uploadBlob',headers={'Content-Type':m},data=raw).get('blob')
            if not blob:raise ConnectError('Image upload did not return a blob.')
            imgs.append({'alt':'','image':blob,'aspectRatio':ratio})
        record['embed']={'$type':'app.bsky.embed.images','images':imgs}
    result=send('POST',a['pds']+'/xrpc/com.atproto.repo.createRecord',json={'repo':a['did'],'collection':'app.bsky.feed.post','record':record})
    uri=result.get('uri','');match=re.fullmatch(r'at://([^/]+)/app\.bsky\.feed\.post/([A-Za-z0-9._~-]+)',uri)
    if not match or match[1]!=a['did'] or not result.get('cid'):raise ConnectError('No matching post receipt. Check the account before retrying.')
    return f'https://bsky.app/profile/{a["did"]}/post/{match[2]}'
def mastodon_publish(a,body,paths,mime,visibility,key):
    ids=[]
    for p,m in zip(paths,mime):
        with p.open('rb') as f:
            item=req('POST','https://mastodon.social/api/v2/media',a['access'],files={'file':(p.name,f,m)})
        mid=item.get('id','')
        if not re.fullmatch(r'\d+',mid):raise ConnectError('Media upload did not return a valid ID.')
        deadline=time.monotonic()+120
        while not item.get('url') and time.monotonic()<deadline:
            time.sleep(3);item=req('GET','https://mastodon.social/api/v1/media/'+mid,a['access'])
        if not item.get('url'):raise ConnectError('Media is still processing. No post sent.')
        ids.append(mid)
    result=req('POST','https://mastodon.social/api/v1/statuses',a['access'],headers={'Idempotency-Key':key},json={'status':body,'media_ids':ids,'visibility':visibility})
    link=result.get('url','')
    if not result.get('id') or result.get('account',{}).get('id')!=a['id'] or urlsplit(link).hostname!='mastodon.social':raise ConnectError('No matching post receipt. Verify the account before retrying.')
    return link
def youtube_publish(a,title,body,paths,privacy,tag_text):
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload
    c=Credentials.from_authorized_user_info(a['credentials'])
    if not c.valid:
        c.refresh(Request());vault_put('YouTube',dict(a,credentials=json.loads(c.to_json())))
    api=build('youtube','v3',credentials=c,cache_discovery=False)
    items=api.channels().list(part='id',mine=True,maxResults=50).execute().get('items',[])
    if [x['id'] for x in items]!=[a['id']]:raise ConnectError('Authorized YouTube channel no longer matches.')
    post=api.videos().insert(part='snippet,status',notifySubscribers=False,body={'snippet':{'title':title,'description':body,'tags':[t.lstrip('#') for t in tags(tag_text)],'categoryId':'22'},'status':{'privacyStatus':privacy,'selfDeclaredMadeForKids':False}},media_body=MediaFileUpload(str(paths[0]),mimetype=mimetypes.guess_type(str(paths[0]))[0],chunksize=8*1024*1024,resumable=True))
    result=None
    while result is None:
        _,result=post.next_chunk(num_retries=0)
    video=result.get('id','')
    if not re.fullmatch(r'[A-Za-z0-9_-]{11}',video):raise ConnectError('YouTube did not return a valid video ID.')
    return 'https://www.youtube.com/watch?v='+video
def publish(name,a,title,body,files,visibility,key,tag_text='',made_for_kids=None,options=None):
    if name in EXTRA_NAMES:
        from extra_publish import publish as other_publish
        preflight(name,title,body,files,options)
        if name=='Threads':
            from meta_oauth import refresh_threads
            a=refresh_threads(a)
        elif name=='LinkedIn':
            from oauth_link_pin import linkedin_refresh
            a=linkedin_refresh(a)
        elif name=='Pinterest':
            from oauth_link_pin import pinterest_refresh
            a=pinterest_refresh(a)
        return other_publish(name,a,title,body,files,visibility,options)
    paths,mime=preflight(name,title,body,files)
    if name=='Bluesky':
        if visibility!='public':raise ConnectError('Bluesky posts are public.')
        return bluesky_publish(a,body,paths,mime)
    if name=='Mastodon':
        if visibility not in ('public','unlisted','private'):raise ConnectError('Choose a Mastodon visibility.')
        return mastodon_publish(a,body,paths,mime,visibility,key)
    if visibility not in ('public','unlisted','private'):raise ConnectError('Choose a YouTube visibility.')
    if made_for_kids is not False:raise ConnectError('This version only supports videos explicitly declared not made for kids; use assisted mode otherwise.')
    return youtube_publish(a,title,body,paths,visibility,tag_text)

def youtube_metrics(a,link):
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    from googleapiclient.discovery import build
    u=urlsplit(link)
    if u.scheme!='https' or u.hostname!='www.youtube.com' or u.path!='/watch':raise ConnectError('Use the returned YouTube video link.')
    v=parse_qs(u.query).get('v',[''])[0]
    if not re.fullmatch(r'[A-Za-z0-9_-]{11}',v):raise ConnectError('Invalid YouTube video reference.')
    c=Credentials.from_authorized_user_info(a['credentials'])
    if not c.valid:
        c.refresh(Request());vault_put('YouTube',dict(a,credentials=json.loads(c.to_json())))
    items=build('youtube','v3',credentials=c,cache_discovery=False).videos().list(part='snippet,statistics',id=v).execute().get('items',[])
    if len(items)!=1 or items[0].get('snippet',{}).get('channelId')!=a['id']:raise ConnectError('Video is not available in the connected channel.')
    x=items[0].get('statistics',{})
    def count(key):
        try:
            n=int(x[key]);return n if n>=0 else None
        except (KeyError,TypeError,ValueError):return None
    return {'platform':'YouTube','post_id':v,'link':link,'source':'Authorized API snapshot','time':int(time.time()),'views':count('viewCount'),'likes':count('likeCount'),'comments':count('commentCount'),'shares':None}
