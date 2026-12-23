"""Local browser authorization for LinkedIn and Pinterest personal test clients.
The private owner's app secret is never distributed with the executable.
"""
from collections.abc import Mapping
import re
import time
from urllib.parse import urlencode
from direct_publish import ConnectError, vault_put, vault_get
from oauth_local import LocalOAuthCallback, authorization_code, pkce, oauth_request
from extra_publish import request, LINKED, PIN, checked_id

LINKEDIN_REDIRECT='http://localhost:8768/callback'
PINTEREST_REDIRECT='http://localhost:8767/callback'
LI_SCOPES=('openid','profile','w_member_social')
PIN_SCOPES=('user_accounts:read','boards:read','pins:write')
LI_AUTH='https://www.linkedin.com/oauth/native-pkce/authorization'
LI_WEB_AUTH='https://www.linkedin.com/oauth/v2/authorization'
LI_TOKEN='https://www.linkedin.com/oauth/v2/accessToken'
PIN_AUTH='https://www.pinterest.com/oauth/'
PIN_TOKEN=PIN+'/oauth/token'

def _config(config,secret_required):
    if not isinstance(config,Mapping):raise ConnectError('Complete the official developer setup first.')
    cid=str(config.get('client_id','')).strip()
    secret=str(config.get('client_secret','')).strip()
    if not re.fullmatch(r'[A-Za-z0-9_-]{3,200}',cid):raise ConnectError('Enter a valid official app client ID.')
    if secret_required and (len(secret)<8 or len(secret)>500 or any(c.isspace() for c in secret)):
        raise ConnectError('Enter your own developer app secret, not your social account password.')
    return cid,secret

def _token(value):
    if not isinstance(value,str) or not 8<=len(value)<=16384 or any(c.isspace() or ord(c)<32 for c in value):
        raise ConnectError('The authorization service did not return a valid token.')
    return value

def _expiry(result):
    raw=result.get('expires_in')
    try:
        if isinstance(raw,bool):raise ValueError()
        seconds=int(raw)
        if seconds<=0 or seconds>365*86400:raise ValueError()
    except (ValueError,TypeError,OverflowError):
        raise ConnectError('The official authorization did not specify a valid lifetime.') from None
    return int(time.time())+seconds

def _scopes(result,required):
    # Some official exchanges omit scope when the granted scope is unchanged.
    scope=result.get('scope')
    if scope is None:return
    if not isinstance(scope,str) or not set(required).issubset(set(re.split(r'[ ,]+',scope.strip()))):
        raise ConnectError('Not all publishing permissions were granted. Reconnect with the required scopes.')

def _label(value,fallback):
    return ''.join(c for c in str(value or fallback) if c.isprintable()).strip()[:160] or fallback

def linkedin_connect(config,select=None):
    mode=config.get('mode','native') if isinstance(config,Mapping) else 'native'
    if mode not in ('native','owner_test'):raise ConnectError('Choose native PKCE or your own private developer test.')
    private=mode=='owner_test'
    cid,secret=_config(config,private)
    redirect=LINKEDIN_REDIRECT if private else None
    if private and config.get('redirect_uri')!=redirect:raise ConnectError('Register the exact private-test callback: '+redirect)
    with LocalOAuthCallback(redirect_uri=redirect) as cb:
        params={'response_type':'code','client_id':cid,'redirect_uri':cb.redirect_uri,'state':cb.state,'scope':' '.join(LI_SCOPES)}
        body={'grant_type':'authorization_code','client_id':cid,'redirect_uri':cb.redirect_uri}
        if private:
            body['client_secret']=secret
        else:
            verifier,challenge=pkce()
            params.update(code_challenge=challenge,code_challenge_method='S256')
            body['code_verifier']=verifier
        auth_url=(LI_WEB_AUTH if private else LI_AUTH)+'?'+urlencode(params)
        body['code']=authorization_code(cb.open_and_wait(auth_url,allowed_hosts={'www.linkedin.com'}))
        result=oauth_request('POST',LI_TOKEN,allowed_hosts={'www.linkedin.com'},data=body)
    _scopes(result,LI_SCOPES)
    access=_token(result.get('access_token'));expires=_expiry(result)
    me=request('GET',LINKED+'/v2/userinfo',access)
    sub=checked_id(me.get('sub'),r'[A-Za-z0-9_-]{1,100}')
    record={'id':'urn:li:person:'+sub,'access':access,'label':_label(me.get('name'),'LinkedIn member'),'mode':'oauth','expires_at':expires,'client_id':cid,'auth_mode':mode}
    # Programmatic refresh is limited to approved partners. Ordinary members reconnect in browser.
    if private and result.get('refresh_token'):record['refresh']=_token(result['refresh_token'])
    vault_put('LinkedIn',record);return record['label']

def linkedin_refresh(a):
    if a.get('mode')!='oauth' or int(a.get('expires_at',0))>time.time()+120:return a
    if not a.get('refresh') or a.get('auth_mode')!='owner_test':
        raise ConnectError('LinkedIn authorization needs renewal. Open Accounts and reconnect in your browser before publishing.')
    cfg=vault_get('OAuthConfig:LinkedIn') or {}
    cid,secret=_config(cfg,True)
    if cid!=a.get('client_id'):raise ConnectError('LinkedIn developer setup changed. Reconnect first.')
    result=oauth_request('POST',LI_TOKEN,allowed_hosts={'www.linkedin.com'},data={'grant_type':'refresh_token','refresh_token':_token(a['refresh']),'client_id':cid,'client_secret':secret})
    _scopes(result,LI_SCOPES)
    access=_token(result.get('access_token'))
    updated=dict(a,access=access,expires_at=_expiry(result),refresh=_token(result.get('refresh_token') or a['refresh']))
    me=request('GET',LINKED+'/v2/userinfo',access)
    if 'urn:li:person:'+str(me.get('sub'))!=a['id']:raise ConnectError('Refreshed LinkedIn session does not match the connected account.')
    vault_put('LinkedIn',updated);return updated

def _boards(access,username):
    cursor=None;seen=set();ids=set();result=[]
    for _ in range(20):
        params={'page_size':100,'privacy':'PUBLIC_AND_SECRET'}
        if cursor:params['bookmark']=cursor
        data=request('GET',PIN+'/boards',access,params=params)
        items=data.get('items')
        if not isinstance(items,list):raise ConnectError('Pinterest did not return a valid board list.')
        for row in items:
            if not isinstance(row,dict) or not isinstance(row.get('owner'),dict) or row['owner'].get('username')!=username:continue
            privacy=row.get('privacy')
            if privacy not in ('PUBLIC','SECRET'):continue
            try:ident=checked_id(row.get('id'))
            except ConnectError:continue
            if ident in ids:continue
            ids.add(ident)
            result.append({'id':ident,'label':_label(row.get('name'),'Pinterest board')+' · '+('Secret' if privacy=='SECRET' else 'Public'),'privacy':privacy})
        cursor=data.get('bookmark')
        if not cursor:return result
        if not isinstance(cursor,str) or len(cursor)>4096 or cursor in seen:raise ConnectError('Pinterest returned an invalid board cursor.')
        seen.add(cursor)
    raise ConnectError('Too many Pinterest boards to finish discovery safely.')

def pinterest_connect(config,select):
    cid,secret=_config(config,True)
    if config.get('redirect_uri')!=PINTEREST_REDIRECT:raise ConnectError('Register the exact callback: '+PINTEREST_REDIRECT)
    with LocalOAuthCallback(redirect_uri=PINTEREST_REDIRECT) as cb:
        params={'client_id':cid,'redirect_uri':cb.redirect_uri,'response_type':'code','scope':','.join(PIN_SCOPES),'state':cb.state}
        code=authorization_code(cb.open_and_wait(PIN_AUTH+'?'+urlencode(params),allowed_hosts={'www.pinterest.com'}))
        result=oauth_request('POST',PIN_TOKEN,allowed_hosts={'api.pinterest.com'},auth=(cid,secret),data={'grant_type':'authorization_code','code':code,'redirect_uri':cb.redirect_uri,'continuous_refresh':'true'})
    _scopes(result,PIN_SCOPES)
    access=_token(result.get('access_token'));expires=_expiry(result)
    me=request('GET',PIN+'/user_account',access)
    username=me.get('username')
    if not isinstance(username,str) or not username.strip():raise ConnectError('Pinterest account identity could not be verified.')
    boards=_boards(access,username)
    if not boards:raise ConnectError('No eligible owned public or secret board was found. Check developer access and create an owned board.')
    chosen=select('Choose your Pinterest board',boards)
    chosen_id=chosen.get('id') if isinstance(chosen,dict) else chosen
    board=next((x for x in boards if x['id']==chosen_id),None)
    if not board:raise ConnectError('Pinterest board selection cancelled. No account was connected.')
    # Verify selected board again before persisting it; changing privacy later also requires checking before every post.
    info=request('GET',PIN+'/boards/'+board['id'],access)
    if str(info.get('id'))!=board['id'] or info.get('privacy')!=board['privacy'] or (info.get('owner') or {}).get('username')!=username:
        raise ConnectError('Selected Pinterest board no longer matches its verified owner or visibility.')
    record={'id':username,'board_id':board['id'],'board_privacy':board['privacy'],'label':_label(username,'Pinterest')+' / '+_label(info.get('name'),'Board'),'access':access,'mode':'oauth','expires_at':expires,'client_id':cid}
    if result.get('refresh_token'):record['refresh']=_token(result['refresh_token'])
    vault_put('Pinterest',record);return record['label']

def pinterest_refresh(a):
    if a.get('mode')!='oauth' or int(a.get('expires_at',0))>time.time()+120:return a
    if not a.get('refresh'):raise ConnectError('Pinterest authorization expired. Reconnect in Accounts.')
    cfg=vault_get('OAuthConfig:Pinterest') or {}
    cid,secret=_config(cfg,True)
    if cid!=a.get('client_id'):raise ConnectError('Pinterest developer setup changed. Reconnect first.')
    result=oauth_request('POST',PIN_TOKEN,allowed_hosts={'api.pinterest.com'},auth=(cid,secret),data={'grant_type':'refresh_token','refresh_token':_token(a['refresh'])})
    _scopes(result,PIN_SCOPES)
    access=_token(result.get('access_token'))
    updated=dict(a,access=access,expires_at=_expiry(result),refresh=_token(result.get('refresh_token') or a['refresh']))
    me=request('GET',PIN+'/user_account',access)
    if me.get('username')!=a['id']:raise ConnectError('Refreshed Pinterest session does not match the connected account.')
    vault_put('Pinterest',updated);return updated
