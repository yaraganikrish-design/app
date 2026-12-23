"""Official Meta OAuth for a private developer-owned Windows test installation.

The browser handles official sign-in and consent. Redirects are accepted only by
an ephemeral local callback listener. Access tokens are placed in Windows
Credential Manager, never in the project workspace. No shared app secrets,
remote relay, or manually copied social access token is used.

For production distribution, app access/permissions must be approved and Meta's
confidential app secret must not be embedded in a desktop application. Threads'
official local sample requires a loopback-mapped hostname and a trusted HTTPS
certificate. UploadBench does not install a root CA or edit the hosts file.
"""
import re
import time
from collections.abc import Mapping
from urllib.parse import urlencode, urlsplit

from direct_publish import ConnectError, vault_put
from extra_publish import META, THREADS, checked_id, request
from oauth_local import LocalOAuthCallback, oauth_request

FACEBOOK_REDIRECT = 'http://localhost:8765/callback'
THREADS_REDIRECT = 'https://uploadbench.local:8766/callback'
FB_AUTH = 'https://www.facebook.com/v26.0/dialog/oauth'
THREADS_AUTH = 'https://www.threads.com/oauth/authorize'
THREADS_TOKEN = 'https://graph.threads.com'
META_HOSTS = {'graph.facebook.com'}
THREADS_HOSTS = {'graph.threads.com'}

SCOPES = {
    'Facebook': frozenset(('pages_show_list','pages_read_engagement','pages_manage_posts')),
    'Instagram': frozenset(('pages_show_list','pages_read_engagement','instagram_basic','instagram_content_publish')),
    'Threads': frozenset(('threads_basic','threads_content_publish')),
}
_PAGE_TASKS = {'CREATE_CONTENT', 'MANAGE', 'PROFILE_PLUS_CREATE_CONTENT', 'PROFILE_PLUS_MANAGE'}


def _client(config):
    """Validate owner-supplied registration; neither value is a social access token."""
    if not isinstance(config, Mapping):
        raise ConnectError('Register your own developer application first.')
    cid = str(config.get('client_id') or '').strip()
    secret = str(config.get('client_secret') or '').strip()
    if not re.fullmatch(r'[0-9]{1,40}', cid) or not re.fullmatch(r'[A-Za-z0-9_-]{16,128}', secret):
        raise ConnectError('Enter your developer app ID and app secret in local setup, not an account password or access token.')
    conf = str(config.get('config_id') or '').strip()
    if conf and not re.fullmatch(r'[0-9]{1,40}', conf):
        raise ConnectError('Enter the numeric Facebook Login for Business configuration ID.')
    return cid, secret, conf


def _access(value):
    if not isinstance(value, str) or len(value)<16 or len(value)>16384 or any(c.isspace() for c in value):
        raise ConnectError('The platform did not return a valid access token.')
    return value


def _expires(data):
    val = data.get('expires_in')
    if isinstance(val, str) and val.isdigit() and len(val)<12:
        val = int(val)
    if type(val) is not int or val <= 0 or val > 365*86400:
        raise ConnectError('The platform did not return a valid session expiration.')
    return int(time.time())+val


def _label(value, fallback):
    """Names are server-provided display strings only; no rendering markup."""
    if not isinstance(value, str):
        return fallback
    clean = ''.join(ch for ch in value if ch.isprintable()).strip()
    return clean[:128] or fallback


def _auth_params(callback,cid,scope,config_id=''):
    params = {'client_id':cid,'redirect_uri':callback.redirect_uri,'state':callback.state,'response_type':'code'}
    if config_id:
        # Login for Business config defines the user token's requested permissions.
        # Keep the authorization request to that registered configuration.
        params.update(config_id=config_id,override_default_response_type='true')
    else:
        params['scope']=','.join(sorted(scope))
    return params


def _code(callback,auth_url,params):
    result = callback.open_and_wait(auth_url+'?'+urlencode(params))
    code = result.get('code','')
    if result.get('error') or not isinstance(code,str) or not code or len(code)>16384 or any(c.isspace() for c in code):
        raise ConnectError('Authorization was cancelled, denied, or expired. Nothing was connected.')
    return code


def _pages(token,need_ig):
    # Never follow an arbitrary URL supplied by paging.next. Use only the
    # official fixed endpoint with the response cursor and enforce a limit.
    params = {'fields':'id,name,access_token,tasks'+(',instagram_business_account' if need_ig else ''),'limit':100}
    rows = []
    seen = set()
    for _ in range(20):
        result = request('GET', META+'/me/accounts', token, params=dict(params))
        data = result.get('data')
        if not isinstance(data,list):
            raise ConnectError('Facebook did not return managed Page accounts.')
        rows.extend(data)
        paging = result.get('paging') or {}
        if not isinstance(paging,dict):
            raise ConnectError('Invalid managed account response.')
        if not paging.get('next'):
            return rows
        cursors = paging.get('cursors') or {}
        after = cursors.get('after') if isinstance(cursors,dict) else None
        if not isinstance(after,str) or not after or len(after)>4096 or after in seen:
            raise ConnectError('Managed Page list could not be completed safely.')
        params['after']=after
        seen.add(after)
    raise ConnectError('Too many managed Pages to complete discovery in this test release.')


def _granted(token,needed):
    # Facebook Login supports a live check of granted and declined scopes.
    result = request('GET',META+'/me/permissions',token,params={'limit':100})
    data=result.get('data')
    if not isinstance(data,list):
        raise ConnectError('Could not verify the granted Meta publishing permissions.')
    granted={v.get('permission') for v in data if isinstance(v,dict) and v.get('status')=='granted' and isinstance(v.get('permission'),str)}
    missing=needed-granted
    if missing:
        raise ConnectError('The developer app or account has not granted: '+', '.join(sorted(missing))+'. Review its permissions and sign in again.')


def _eligible_pages(token,need_ig):
    result=[]
    seen=set()
    for row in _pages(token,need_ig):
        if not isinstance(row,dict):
            continue
        tasks=row.get('tasks')
        if not isinstance(tasks,list) or not any(isinstance(t,str) and t in _PAGE_TASKS for t in tasks):
            continue
        try:
            pid=checked_id(row.get('id'))
            access=_access(row.get('access_token'))
        except ConnectError:
            continue
        if pid in seen:
            continue
        seen.add(pid)
        ig=row.get('instagram_business_account')
        igid=''
        if isinstance(ig,dict):
            try:igid=checked_id(ig.get('id'))
            except ConnectError:pass
        result.append(dict(id=pid,label=_label(row.get('name'),'Facebook Page '+pid),access=access,instagram_id=igid))
    return result


def _choose(title,candidates,select):
    """select sees only IDs and human labels, not credentials."""
    if not candidates:
        raise ConnectError('No eligible accounts found for '+title+'. Check Page ownership, assigned content tasks, and app permissions.')
    choices=[{'id':d['id'],'label':d['label']} for d in candidates]
    answer=select(title,choices)
    if isinstance(answer,dict):
        ident=answer.get('id')
    elif isinstance(answer,str):
        ident=answer
    else:
        ident=None
    match=next((d for d in candidates if d['id']==ident),None)
    if match is None:
        raise ConnectError('Account selection was cancelled. No new accounts were connected.')
    return match


def meta_connect(config,select,names=('Facebook','Instagram')):
    """Sign in once with Facebook and choose Pages/linked professional Instagram.

    Requires private developer app registration and local registered callback.
    Use a Facebook Login for Business USER-token configuration if supplied. Test
    apps/roles need requested permissions; production requires review/approval.
    select(title, choices) returns a choice dict or selected ID, or None.
    Returns {destination: display_label}; token records match extra_publish.py.
    """
    if not isinstance(names,(tuple,list)) or not names or any(n not in ('Facebook','Instagram') for n in names) or len(set(names))!=len(names):
        raise ConnectError('Choose Facebook and/or Instagram before signing in.')
    cid,secret,conf=_client(config)
    redirect=str(config.get('redirect_uri') or FACEBOOK_REDIRECT)
    if redirect!=FACEBOOK_REDIRECT:
        raise ConnectError('Register exactly '+FACEBOOK_REDIRECT+' for this local Facebook test build.')
    needed=frozenset().union(*(SCOPES[n] for n in names))
    with LocalOAuthCallback(redirect_uri=redirect) as cb:
        code=_code(cb,FB_AUTH,_auth_params(cb,cid,needed,conf))
        # The Graph authorization-code exchange uses an HTTPS API request and
        # secret-bearing parameters. Never expose these in the browser or logs.
        short=oauth_request('GET',META+'/oauth/access_token',allowed_hosts=META_HOSTS,
                            params={'client_id':cid,'client_secret':secret,'redirect_uri':cb.redirect_uri,'code':code})
    short_access=_access(short.get('access_token'))
    long=oauth_request('GET',META+'/oauth/access_token',allowed_hosts=META_HOSTS,
                       params={'grant_type':'fb_exchange_token','client_id':cid,'client_secret':secret,'fb_exchange_token':short_access})
    user_token=_access(long.get('access_token'))
    _granted(user_token,needed)
    pages=_eligible_pages(user_token,'Instagram' in names)
    pending={}
    if 'Facebook' in names:
        page=_choose('Facebook Page',pages,select)
        me=request('GET',META+'/me',page['access'],params={'fields':'id,name,category'})
        if str(me.get('id'))!=page['id'] or not me.get('category'):
            raise ConnectError('The selected Page token could not be verified. Choose a managed Facebook Page, not a personal profile.')
        pending['Facebook']={'id':page['id'],'label':_label(me.get('name'),page['label']),'access':page['access'],'oauth':True,'mode':'oauth'}
    if 'Instagram' in names:
        # The Facebook-login publishing API uses the attached Page token.
        # Confirm the IG identity from Graph; do not take account IDs as input.
        ig_accounts=[]
        known=set()
        for page in pages:
            if not page['instagram_id'] or page['instagram_id'] in known:
                continue
            try:
                me=request('GET',META+'/'+page['instagram_id'],page['access'],params={'fields':'id,username'})
            except ConnectError:
                continue
            if str(me.get('id'))!=page['instagram_id'] or not isinstance(me.get('username'),str) or not me['username'].strip():
                continue
            known.add(page['instagram_id'])
            ig_accounts.append({'id':page['instagram_id'],'label':_label(me['username'],'Instagram account')+' · '+page['label'],'username':_label(me['username'],'Instagram account'),'access':page['access']})
        ig=_choose('Instagram professional account',ig_accounts,select)
        pending['Instagram']={'id':ig['id'],'label':ig['username'],'access':ig['access'],'oauth':True,'mode':'oauth'}
    # Selection and identity checks must all succeed before persisting anything.
    for name,a in pending.items():
        vault_put(name,a)
    return {name:a['label'] for name,a in pending.items()}


def _debug_threads(token,cid,secret,expected_user):
    app=oauth_request('GET',THREADS_TOKEN+'/oauth/access_token',allowed_hosts=THREADS_HOSTS,
                      params={'grant_type':'client_credentials','client_id':cid,'client_secret':secret})
    app_token=_access(app.get('access_token'))
    raw=oauth_request('GET',THREADS_TOKEN+'/debug_token',allowed_hosts=THREADS_HOSTS,
                      params={'input_token':token},headers={'Authorization':'Bearer '+app_token})
    data=raw.get('data')
    if not isinstance(data,dict) or data.get('is_valid') is not True:
        raise ConnectError('Threads could not verify the authorized session.')
    # The debugger may not include user_id in all response versions. The profile
    # identity is separately confirmed against the initial code-exchange ID.
    if data.get('user_id') is not None and str(data['user_id'])!=expected_user:
        raise ConnectError('Threads returned a different account than the signed-in one.')
    scopes=data.get('scopes')
    if not isinstance(scopes,list) or not SCOPES['Threads'].issubset({s for s in scopes if isinstance(s,str)}):
        raise ConnectError('Threads publishing permissions were not granted. Review developer app permissions and reconnect.')


def threads_connect(config,select=None):
    """Official Threads OAuth using an explicitly provisioned local HTTPS callback.

    Threads requires a registered HTTPS hostname mapped to IPv4 loopback, a
    certificate valid for that hostname and trusted by the default browser, and
    its private key. UploadBench never changes OS trust or host records.
    """
    cid,secret,_=_client(config)
    redirect=str(config.get('redirect_uri') or THREADS_REDIRECT)
    if redirect!=THREADS_REDIRECT or not config.get('tls_cert') or not config.get('tls_key'):
        raise ConnectError('Threads local developer setup requires '+THREADS_REDIRECT+' and matching trusted local TLS certificate/key files. It does not support localhost HTTP.')
    with LocalOAuthCallback(redirect_uri=redirect,tls_cert=config['tls_cert'],tls_key=config['tls_key']) as cb:
        code=_code(cb,THREADS_AUTH,_auth_params(cb,cid,SCOPES['Threads']))
        short=oauth_request('POST',THREADS_TOKEN+'/oauth/access_token',allowed_hosts=THREADS_HOSTS,
                            data={'client_id':cid,'client_secret':secret,'grant_type':'authorization_code','redirect_uri':cb.redirect_uri,'code':code})
    ident=checked_id(short.get('user_id'))
    short_access=_access(short.get('access_token'))
    long=oauth_request('GET',THREADS_TOKEN+'/access_token',allowed_hosts=THREADS_HOSTS,
                       params={'grant_type':'th_exchange_token','client_secret':secret},
                       headers={'Authorization':'Bearer '+short_access})
    access=_access(long.get('access_token'))
    expires=_expires(long)
    _debug_threads(access,cid,secret,ident)
    me=request('GET',THREADS+'/me',access,params={'fields':'id,username'})
    if str(me.get('id'))!=ident or not isinstance(me.get('username'),str) or not me['username'].strip():
        raise ConnectError('The Threads account identity could not be verified.')
    label=_label(me['username'],'Threads account '+ident)
    if select is not None:
        _choose('Threads account',[{'id':ident,'label':label}],select)
    vault_put('Threads',{'id':ident,'label':label,'access':access,'oauth':True,'mode':'oauth','expires_at':expires})
    return label


def refresh_threads(a):
    """Refresh an unexpired long-lived Threads OAuth session before any upload.

    The official refresh operation can rotate the token. Refresh at 7 days
    remaining, never retry a failed publication. Old manual-token records are
    left alone; their owner must reconnect to migrate.
    """
    if not a.get('oauth'):
        return a
    now=int(time.time())
    expires=a.get('expires_at')
    if type(expires) is not int or expires<=now:
        raise ConnectError('Threads authorization expired. Reconnect using official browser sign-in.')
    if expires-now>7*86400:
        return a
    ident=checked_id(a.get('id'))
    previous=_access(a.get('access'))
    renewed=oauth_request('GET',THREADS_TOKEN+'/refresh_access_token',allowed_hosts=THREADS_HOSTS,
                          params={'grant_type':'th_refresh_token'},headers={'Authorization':'Bearer '+previous})
    access=_access(renewed.get('access_token'))
    expires=_expires(renewed)
    me=request('GET',THREADS+'/me',access,params={'fields':'id,username'})
    if str(me.get('id'))!=ident:
        raise ConnectError('Threads refreshed a different account. Sign in again.')
    result=dict(a,access=access,expires_at=expires,label=_label(me.get('username'),a.get('label') or 'Threads account'))
    vault_put('Threads',result)
    return result
