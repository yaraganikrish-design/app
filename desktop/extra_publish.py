"""Official local media and text routes for the five additional non-paid endpoints.
User-issued, scoped developer test tokens only. Never embed an OAuth client secret or
transmit a token to any non-platform host. API write outcomes are never blindly retried.
"""
import base64, mimetypes, pathlib, re, time
from urllib.parse import urlsplit, quote
from direct_publish import ConnectError, vault_put

NAMES=('Facebook','Instagram','Threads','LinkedIn','Pinterest')
META='https://graph.facebook.com/v26.0'
THREADS='https://graph.threads.com/v1.0'
LINKED='https://api.linkedin.com'
PIN='https://api.pinterest.com/v5'
API_HOSTS={'graph.facebook.com','graph.threads.com','api.linkedin.com','api.pinterest.com','rupload.facebook.com'}
LI_HEADERS={'Linkedin-Version':'202610','X-Restli-Protocol-Version':'2.0.0'}

def https_url(value):
    try:
        if not isinstance(value,str) or not value or any(c.isspace() for c in value):return False
        p=urlsplit(value)
        return p.scheme=='https' and bool(p.hostname) and not p.username and not p.password and p.port in (None,443)
    except ValueError:return False

def checked_id(value,pattern=r'[0-9]{1,40}'):
    s=str(value or '')
    if not re.fullmatch(pattern,s):raise ConnectError('Platform did not return the expected ID.')
    return s

def request(method,url,token=None,*,headers=None,raw=False,upload_kind=None,**kwargs):
    import requests
    if not https_url(url):raise ConnectError('Unexpected service address.')
    u=urlsplit(url);h=u.hostname
    hd=dict(headers or {})
    auth=any(k.lower()=='authorization' for k in hd)
    if upload_kind in ('linkedin_image','linkedin_video'):
        if h!='www.linkedin.com' or not u.path.startswith('/dms-uploads/') or method!='PUT' or auth or (upload_kind=='linkedin_image')!=bool(token):raise ConnectError('Unrecognized LinkedIn signed upload request.')
    elif upload_kind=='pinterest':
        if h not in ('pinterest-media-upload.s3-accelerate.amazonaws.com','pinterest-media-upload.s3.amazonaws.com') or token or auth or method!='POST':raise ConnectError('Unrecognized Pinterest signed upload request.')
    elif upload_kind is not None or h not in API_HOSTS:raise ConnectError('Unexpected platform service address.')
    if token:
        if auth:raise ConnectError('Conflicting authorization.')
        hd['Authorization']='Bearer '+token
    try:r=requests.request(method,url,headers=hd,allow_redirects=False,timeout=(15,180),**kwargs)
    except requests.RequestException:raise ConnectError('Request interrupted. Check the account before attempting another publication.') from None
    if not (200<=r.status_code<300):raise ConnectError(f'Platform returned HTTP {r.status_code}. Verify token scope, content and account access.')
    if raw:return r
    if r.status_code==204 or not r.content:return {}
    try:d=r.json()
    except ValueError:raise ConnectError('Unreadable API response. Verify the account manually.') from None
    if not isinstance(d,dict) or 'error' in d or 'errors' in d:raise ConnectError('Platform returned an API error.')
    return d

def connect(name,token,account_id='',board_id=''):
    if name not in NAMES or not isinstance(token,str) or len(token)<16 or any(c.isspace() for c in token):raise ConnectError('Enter a scoped access token issued by the official developer portal.')
    if name=='Facebook':
        me=request('GET',META+'/me',token,params={'fields':'id,name,category'})
        if not me.get('category'):raise ConnectError('Use a Facebook Page access token, not a personal profile token.')
        a={'id':checked_id(me.get('id')),'label':str(me.get('name') or 'Facebook Page')}
    elif name=='Instagram':
        ident=checked_id(account_id)
        me=request('GET',META+'/'+ident,token,params={'fields':'id,username'})
        if str(me.get('id'))!=ident or not me.get('username'):raise ConnectError('Instagram professional account could not be confirmed.')
        a={'id':ident,'label':me['username']}
    elif name=='Threads':
        me=request('GET',THREADS+'/me',token,params={'fields':'id,username'})
        a={'id':checked_id(me.get('id')),'label':str(me.get('username') or 'Threads account')}
    elif name=='LinkedIn':
        me=request('GET',LINKED+'/v2/userinfo',token)
        ident=checked_id(me.get('sub'),r'[A-Za-z0-9_-]{1,100}')
        a={'id':'urn:li:person:'+ident,'label':str(me.get('name') or 'LinkedIn member')}
    else:
        ident=checked_id(board_id)
        me=request('GET',PIN+'/user_account',token)
        board=request('GET',PIN+'/boards/'+ident,token)
        if str(board.get('id'))!=ident or not me.get('username'):raise ConnectError('Pinterest board and account could not be confirmed.')
        owner=board.get('owner',{}).get('username')
        if owner!=me['username']:raise ConnectError('Select a board owned by the authorized account.')
        a={'id':str(me['username']),'board_id':ident,'board_privacy':str(board.get('privacy','UNKNOWN')),'label':str(me['username'])+' / '+str(board.get('name','Board'))}
    a['access']=token
    vault_put(name,a);return a['label']

def preflight(name,title,body,files,options=None):
    options=options or {};paths=[pathlib.Path(x) for x in files]
    if any(not p.is_file() or not p.stat().st_size for p in paths):raise ConnectError('A selected file is missing or empty.')
    mime=[mimetypes.guess_type(str(p))[0] or '' for p in paths]
    image={'image/jpeg','image/png'};video={'video/mp4','video/quicktime'}
    if name=='Facebook':
        if not body.strip() and not paths:raise ConnectError('Add content.')
        if len(paths)>1 or any(m not in image|video for m in mime):raise ConnectError('Direct Facebook: text or one JPEG/PNG or MP4/MOV.')
        if paths and paths[0].stat().st_size>(10 if mime[0] in image else 200)*1024**2:raise ConnectError('Facebook direct limit: 10 MB image / 200 MB video.')
    elif name=='Instagram':
        if len(body)>2200:raise ConnectError('Instagram caption exceeds 2,200 characters.')
        if len(paths)!=1 or mime[0] not in image|video:raise ConnectError('Direct Instagram: select one JPEG/PNG or MP4/MOV.')
        if mime[0] in image and not https_url(options.get('media_url','')):raise ConnectError('Instagram image publishing requires your existing public HTTPS image URL; local video Reels do not.')
        if mime[0] in video and paths[0].stat().st_size>1024**3:raise ConnectError('Instagram Reel exceeds 1 GB.')
    elif name=='Threads':
        if len(body)>500 or (not body.strip() and not paths):raise ConnectError('Threads requires content and at most 500 characters.')
        if len(paths)>1 or any(m not in image|video for m in mime):raise ConnectError('Direct Threads: one image/video or text.')
        if paths and not https_url(options.get('media_url','')):raise ConnectError('Threads media requires an existing public HTTPS URL. No local video/image upload is available via this route.')
    elif name=='LinkedIn':
        if len(body)>3000 or (not body.strip() and not paths):raise ConnectError('LinkedIn requires content and at most 3,000 characters.')
        if len(paths)>1 or any(m not in image|{'video/mp4'} for m in mime):raise ConnectError('Direct LinkedIn: text or one JPEG/PNG or MP4.')
        if paths and paths[0].stat().st_size>(10 if mime[0] in image else 500)*1024**2:raise ConnectError('LinkedIn file exceeds local upload limit.')
    elif name=='Pinterest':
        if len(title)>100 or len(body)>800 or len(paths)!=1 or mime[0] not in image|video:raise ConnectError('Pinterest needs one image/video, title ≤100 and description ≤800 characters.')
        if paths[0].stat().st_size>(10 if mime[0] in image else 200)*1024**2:raise ConnectError('Pinterest direct limit: 10 MB image / 200 MB video.')
        if mime[0] in video:
            cover=pathlib.Path(options.get('cover_path',''))
            if not cover.is_file() or mimetypes.guess_type(str(cover))[0] not in image or cover.stat().st_size>10*1024**2:raise ConnectError('Choose a local JPEG/PNG cover (under 10 MB) for the Pinterest video.')
    else:raise ConnectError('Unsupported direct destination.')
    return paths,mime

def poll(fn,key,success,failure,timeout=180):
    end=time.monotonic()+timeout
    while True:
        d=fn();status=d.get(key)
        if status in success:return d
        if status in failure:raise ConnectError('Platform failed to process the uploaded media. No final publication requested.')
        if time.monotonic()>=end:raise ConnectError('Media processing timed out. Check the destination before retrying.')
        time.sleep(3)

def rupload(uri,ident,path,token,kind):
    if kind not in ('video-upload','ig-api-upload') or not https_url(uri):raise ConnectError('Unexpected Meta upload endpoint.')
    u=urlsplit(uri)
    if u.hostname!='rupload.facebook.com' or not re.fullmatch(r'/'+kind+r'/v[0-9]{1,3}\.[0-9]{1,2}/'+re.escape(ident),u.path) or u.query or u.fragment:raise ConnectError('Unexpected Meta upload endpoint.')
    with path.open('rb') as f:
        d=request('POST',uri,headers={'Authorization':'OAuth '+token,'offset':'0','file_size':str(path.stat().st_size),'Content-Type':'application/octet-stream'},data=f)
    if d.get('success') is not True:raise ConnectError('Meta did not confirm media upload.')

def facebook(a,title,body,paths,mime,visibility):
    if visibility not in ('public','draft'):raise ConnectError('Select public or draft for Facebook Page.')
    ident=checked_id(a['id']);token=a['access'];pub=visibility=='public'
    if not paths:
        d=request('POST',META+'/'+ident+'/feed',token,data={'message':body,'published':str(pub).lower()})
        post=checked_id(d.get('id'),r'[0-9]+(?:_[0-9]+)?')
    elif mime[0].startswith('image/'):
        with paths[0].open('rb') as f:d=request('POST',META+'/'+ident+'/photos',token,data={'message':body,'published':str(pub).lower()},files={'source':(paths[0].name,f,mime[0])})
        post=checked_id(d.get('post_id') or d.get('id'),r'[0-9]+(?:_[0-9]+)?')
    else:
        d=request('POST',META+'/'+ident+'/video_reels',token,data={'upload_phase':'start'})
        post=checked_id(d.get('video_id'))
        rupload(d.get('upload_url',''),post,paths[0],token,'video-upload')
        d=request('POST',META+'/'+ident+'/video_reels',token,data={'upload_phase':'finish','video_id':post,'video_state':'PUBLISHED' if pub else 'DRAFT','description':body,'title':title})
        if d.get('success') is not True:raise ConnectError('Facebook Reel finish receipt unavailable.')
    return ('https://www.facebook.com/'+post) if pub else ('Facebook draft receipt '+post)

def instagram(a,body,paths,mime,options):
    ident=checked_id(a['id']);token=a['access']
    if mime[0].startswith('video/'):
        d=request('POST',META+'/'+ident+'/media',token,data={'media_type':'REELS','upload_type':'resumable','caption':body})
        container=checked_id(d.get('id'))
        rupload(d.get('uri',''),container,paths[0],token,'ig-api-upload')
    else:
        d=request('POST',META+'/'+ident+'/media',token,data={'image_url':options['media_url'],'caption':body})
        container=checked_id(d.get('id'))
    poll(lambda:request('GET',META+'/'+container,token,params={'fields':'status_code'}),'status_code',{'FINISHED'},{'ERROR','EXPIRED'})
    result=request('POST',META+'/'+ident+'/media_publish',token,data={'creation_id':container})
    post=checked_id(result.get('id'))
    # Receipt is authoritative even if the subsequent permalink lookup fails.
    return media_permalink(META,post,token,'https://www.instagram.com/',{'www.instagram.com','instagram.com'})

def media_permalink(base,post,token,fallback,hosts):
    try:
        d=request('GET',base+'/'+post,token,params={'fields':'id,permalink'})
        link=d.get('permalink','')
        if str(d.get('id'))==post and https_url(link) and urlsplit(link).hostname in hosts:return link
    except ConnectError:pass
    # Preserve the receipt without inventing a post permalink.
    return 'API receipt '+post+' (permalink unavailable)'

def threads(a,body,paths,mime,options):
    ident=checked_id(a['id']);token=a['access'];data={'text':body,'media_type':'TEXT'}
    if paths:
        kind='IMAGE' if mime[0].startswith('image/') else 'VIDEO'
        data.update(media_type=kind);data[kind.lower()+'_url']=options['media_url']
    container=checked_id(request('POST',THREADS+'/'+ident+'/threads',token,data=data).get('id'))
    if paths:poll(lambda:request('GET',THREADS+'/'+container,token,params={'fields':'status'}),'status',{'FINISHED'},{'ERROR','EXPIRED'})
    post=checked_id(request('POST',THREADS+'/'+ident+'/threads_publish',token,data={'creation_id':container}).get('id'))
    return media_permalink(THREADS,post,token,'https://www.threads.com/',{'www.threads.com','threads.com','www.threads.net','threads.net'})

def linkedin(a,title,body,paths,mime):
    owner=checked_id(a['id'],r'urn:li:person:[A-Za-z0-9_-]{1,100}');token=a['access']
    data={'author':owner,'commentary':body,'visibility':'PUBLIC','distribution':{'feedDistribution':'MAIN_FEED','targetEntities':[],'thirdPartyDistributionChannels':[]},'lifecycleState':'PUBLISHED','isReshareDisabledByAuthor':False}
    if paths:
        typ='images' if mime[0].startswith('image/') else 'videos'
        payload={'owner':owner}
        if typ=='videos':payload.update(fileSizeBytes=paths[0].stat().st_size,uploadCaptions=False,uploadThumbnail=False)
        v=request('POST',LINKED+'/rest/'+typ+'?action=initializeUpload',token,headers=LI_HEADERS,json={'initializeUploadRequest':payload}).get('value',{})
        urn_kind='image' if typ=='images' else 'video'
        urn=checked_id(v.get(urn_kind),r'urn:li:'+urn_kind+r':[A-Za-z0-9_-]+')
        if typ=='images':
            with paths[0].open('rb') as f:request('PUT',v.get('uploadUrl',''),token,raw=True,upload_kind='linkedin_image',headers={'Content-Type':mime[0]},data=f)
        else:
            parts=[];pos=0;size=paths[0].stat().st_size
            with paths[0].open('rb') as f:
                for part in v.get('uploadInstructions',[]):
                    first,last=part.get('firstByte'),part.get('lastByte')
                    if type(first)!=int or type(last)!=int or first!=pos or last<first or last-first+1>16*1024**2 or first>=size or last>=size:raise ConnectError('Unexpected LinkedIn upload part range.')
                    length=last+1-first;b=f.read(length)
                    if len(b)!=length:raise ConnectError('Video changed while uploading.')
                    r=request('PUT',part.get('uploadUrl',''),raw=True,upload_kind='linkedin_video',headers={'Content-Type':'application/octet-stream'},data=b)
                    etag=r.headers.get('ETag','').strip('"')
                    if not etag:raise ConnectError('LinkedIn did not confirm the uploaded part.')
                    parts.append(etag);pos+=length
            if pos!=size:raise ConnectError('Incomplete LinkedIn video upload.')
            request('POST',LINKED+'/rest/videos?action=finalizeUpload',token,headers=LI_HEADERS,json={'finalizeUploadRequest':{'video':urn,'uploadToken':v.get('uploadToken',''),'uploadedPartIds':parts}})
            poll(lambda:request('GET',LINKED+'/rest/'+typ+'/'+quote(urn,safe=''),token,headers=LI_HEADERS),'status',{'AVAILABLE'},{'PROCESSING_FAILED','FAILED'})
        # The w_member_social scope is write-only for versioned Images API. The
        # upload PUT must succeed, then Posts API decides if the image is ready.
        # Never retry a publication automatically if it fails.
        data['content']={'media':{'id':urn,'title':title or paths[0].name}}
    r=request('POST',LINKED+'/rest/posts',token,headers=LI_HEADERS,json=data,raw=True)
    post=checked_id(r.headers.get('x-restli-id'),r'urn:li:(?:share|ugcPost):[0-9]+')
    return 'https://www.linkedin.com/feed/update/'+post+'/'

def pinterest(a,title,body,paths,mime,options,visibility):
    if visibility not in ('private','public'):raise ConnectError('Select public or private for Pinterest.')
    token=a['access'];board=checked_id(a['board_id'])
    info=request('GET',PIN+'/boards/'+board,token)
    if str(info.get('id'))!=board or info.get('owner',{}).get('username')!=a['id']:raise ConnectError('Pinterest board ownership changed.')
    privacy=info.get('privacy')
    if visibility=='private' and privacy!='SECRET':raise ConnectError('Select a secret Pinterest board for private publishing.')
    if visibility=='public' and privacy!='PUBLIC':raise ConnectError('Selected board is not public; review its privacy.')
    path=paths[0];m=mime[0]
    if m.startswith('image/'):
        source={'source_type':'image_base64','content_type':m,'data':base64.b64encode(path.read_bytes()).decode()}
    else:
        d=request('POST',PIN+'/media',token,json={'media_type':'video'})
        ident=checked_id(d.get('media_id'),r'[A-Za-z0-9_-]{1,100}')
        params=d.get('upload_parameters',{})
        if not isinstance(params,dict) or any(not isinstance(k,str) or not isinstance(v,str) for k,v in params.items()):raise ConnectError('Invalid Pinterest upload parameters.')
        with path.open('rb') as f:request('POST',d.get('upload_url',''),raw=True,upload_kind='pinterest',data=params,files={'file':(path.name,f,m)})
        poll(lambda:request('GET',PIN+'/media/'+ident,token),'status',{'succeeded'},{'failed'})
        c=pathlib.Path(options['cover_path'])
        source={'source_type':'video_id','media_id':ident,'cover_image_content_type':mimetypes.guess_type(str(c))[0],'cover_image_data':base64.b64encode(c.read_bytes()).decode()}
    post=checked_id(request('POST',PIN+'/pins',token,json={'board_id':board,'title':title,'description':body,'media_source':source}).get('id'))
    return 'https://www.pinterest.com/pin/'+post+'/'

def publish(name,a,title,body,files,visibility,options=None):
    options=options or {}
    paths,mime=preflight(name,title,body,files,options)
    if name in ('Instagram','Threads','LinkedIn') and visibility!='public':raise ConnectError('This direct route requires explicit public posting.')
    if name=='Facebook':return facebook(a,title,body,paths,mime,visibility)
    if name=='Instagram':return instagram(a,body,paths,mime,options)
    if name=='Threads':return threads(a,body,paths,mime,options)
    if name=='LinkedIn':return linkedin(a,title,body,paths,mime)
    if name=='Pinterest':return pinterest(a,title,body,paths,mime,options,visibility)
    raise ConnectError('Unsupported destination.')
