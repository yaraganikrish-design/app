"""Non-secret configuration metadata for personal, local OAuth developer tests.
All actual credentials are saved by the caller in Windows Credential Manager.
"""
from pathlib import Path
import re
from direct_publish import ConnectError, youtube_config

META_REDIRECT='http://localhost:8765/callback'
THREADS_REDIRECT='https://uploadbench.local:8766/callback'
PINTEREST_REDIRECT='http://localhost:8767/callback'
LINKEDIN_REDIRECT='http://localhost:8768/callback'
PORTALS={
 'YouTube':'https://console.cloud.google.com/apis/credentials',
 'Meta':'https://developers.facebook.com/apps/',
 'Threads':'https://developers.facebook.com/apps/',
 'LinkedIn':'https://www.linkedin.com/developers/apps',
 'Pinterest':'https://developers.pinterest.com/apps/',
}
GUIDES={
 'YouTube':'Enable YouTube Data API v3 in your Google project. Configure the consent screen and test users, then create a Desktop app OAuth client and download its JSON. UploadBench imports that file once. No access-token copying.',
 'Meta':'Create your own Meta app using Facebook Login for Business, enable the Page and Instagram publishing features, and add your account as an eligible app tester. Register the exact callback below in its developer settings. Create a Login for Business configuration that authorizes user access to eligible Pages, and linked Instagram professional accounts.',
 'Threads':'Create a Meta app with the separate Threads use case. Register the exact HTTPS callback below. The official local-test approach requires a domain mapped to 127.0.0.1 and a locally trusted TLS certificate for that domain. UploadBench will only listen locally. Prepare the certificate and hosts mapping yourself; the app never changes Windows trust settings.',
 'LinkedIn':'Create a LinkedIn app with Sign In with LinkedIn using OpenID Connect and Share on LinkedIn. Request native PKCE enablement from LinkedIn for a public client. Alternatively, for your own developer test only, register the exact localhost callback and use its private app secret locally.',
 'Pinterest':'Create your Pinterest developer app, request the necessary access tier, and register the exact callback below. Production access may require Standard approval. UploadBench discovers your eligible owned boards after browser authorization.',
}
def key_for(platform):
    return 'Meta' if platform in ('Facebook','Instagram') else platform
def vault_key(platform):return 'OAuthConfig:'+key_for(platform)
def redirect_for(key,mode=''):
    return {'Meta':META_REDIRECT,'Threads':THREADS_REDIRECT,'Pinterest':PINTEREST_REDIRECT,'LinkedIn':LINKEDIN_REDIRECT if mode=='owner_test' else ''}.get(key,'')
def validate(key,raw):
    if key=='YouTube':return youtube_config(raw)
    if key not in ('Meta','Threads','LinkedIn','Pinterest'):raise ConnectError('Unknown developer setup.')
    cid=str(raw.get('client_id','')).strip()
    if not re.fullmatch(r'[0-9]{1,40}' if key in ('Meta','Threads') else r'[A-Za-z0-9_-]{3,200}',cid):raise ConnectError('Enter the official app client ID.')
    out={'client_id':cid}
    mode='owner_test' if raw.get('mode')=='owner_test' and key=='LinkedIn' else 'native'
    out['mode']=mode
    if key!='LinkedIn' or mode=='owner_test':
        secret=str(raw.get('client_secret','')).strip()
        if len(secret)<8 or len(secret)>500 or any(c.isspace() for c in secret) or (key in ('Meta','Threads') and not re.fullmatch(r'[A-Za-z0-9_-]{16,128}',secret)):raise ConnectError('Enter your own official application secret. Do not use your account password.')
        out['client_secret']=secret
    out['redirect_uri']=redirect_for(key,mode)
    if key=='Meta':
        conf=str(raw.get('config_id','')).strip()
        if not re.fullmatch(r'[0-9]{1,40}',conf):raise ConnectError('Enter the numeric Facebook Login for Business configuration ID.')
        out['config_id']=conf
    if key=='Threads':
        for field in ('tls_cert','tls_key'):
            p=Path(str(raw.get(field,'')))
            if not p.is_file():raise ConnectError('Select both local PEM certificate and key files for uploadbench.local.')
            out[field]=str(p.resolve())
    return out
