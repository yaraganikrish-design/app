import http.client
import json
import sys
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import patch, MagicMock
from urllib.parse import urlsplit,parse_qs,urlencode
import direct_publish as direct
import meta_oauth as meta
import oauth_link_pin as link
import oauth_setup as setup
from oauth_local import LocalOAuthCallback, pkce, authorization_code
from direct_publish import ConnectError

class LoopbackTests(unittest.TestCase):
    def test_state_and_host_bound_callback(self):
        with LocalOAuthCallback(timeout=2) as cb:
            u=urlsplit(cb.redirect_uri)
            self.assertEqual(cb._validate('/callback?state=bad&code=xyz',[u.netloc])[0],400)
            query=urlencode({'state':cb.state,'code':'authorized-code'})
            self.assertEqual(cb._validate('/callback?'+query,['attacker.invalid'])[0],400)
            self.assertEqual(cb._validate('/callback?'+query+'&code=again',[u.netloc])[0],400)
            self.assertEqual(cb._validate('/wrong?'+query,[u.netloc])[0],404)
            result={}
            def client():
                c=http.client.HTTPConnection('127.0.0.1',u.port,timeout=2)
                c.request('GET','/callback?'+query)
                r=c.getresponse();result['status']=r.status;result['body']=r.read();result['cache']=r.getheader('Cache-Control');c.close()
            t=threading.Thread(target=client);t.start()
            self.assertEqual(cb.wait()['code'],'authorized-code');t.join(3)
            self.assertEqual(result['status'],200)
            self.assertNotIn(b'authorized-code',result['body'])
            self.assertEqual(result['cache'],'no-store')
    def test_nonlocal_http_rejected(self):
        for bad in ('http://example.com:8080/callback','http://127.0.0.1:8888/callback?x=1','http://localhost:1234/a/../b'):
            with self.subTest(bad=bad),self.assertRaises(ConnectError):LocalOAuthCallback(bad)
    def test_cancel(self):
        with self.assertRaises(ConnectError):authorization_code({'error':'access_denied','error_description':'sensitive'})
    def test_pkce(self):
        v,c=pkce()
        self.assertTrue(43<=len(v)<=128)
        import hashlib,base64
        self.assertEqual(c,base64.urlsafe_b64encode(hashlib.sha256(v.encode()).digest()).decode().rstrip('='))

class MockCallback:
    def __init__(self,redirect_uri=None,**kwargs):
        self.redirect_uri=redirect_uri or 'http://127.0.0.1:12345/callback'
        self.state='test-state'
        self.url=None
    def __enter__(self):return self
    def __exit__(self,*exc):pass
    def open_and_wait(self,url,**kwargs):
        self.url=url
        q=parse_qs(urlsplit(url).query)
        assert q['state']==[self.state] and q['redirect_uri']==[self.redirect_uri]
        assert 'client_secret' not in q
        return {'code':'from-browser'}

class ProviderTests(unittest.TestCase):
    @patch.object(link,'LocalOAuthCallback',MockCallback)
    @patch.object(link,'vault_put')
    @patch.object(link,'request')
    @patch.object(link,'oauth_request')
    def test_linkedin_native(self,exchange,api,save):
        exchange.return_value={'access_token':'x'*50,'expires_in':3600,'scope':'openid profile w_member_social'}
        api.return_value={'sub':'member_1','name':'Test Member'}
        link.linkedin_connect({'client_id':'my-client','mode':'native'})
        payload=exchange.call_args.kwargs['data']
        self.assertIn('code_verifier',payload)
        self.assertNotIn('client_secret',payload)
        self.assertEqual(payload['code'],'from-browser')
        self.assertEqual(save.call_args.args[1]['id'],'urn:li:person:member_1')
    @patch.object(link,'LocalOAuthCallback',MockCallback)
    @patch.object(link,'vault_put')
    @patch.object(link,'request')
    @patch.object(link,'oauth_request')
    def test_linkedin_declined_scope(self,exchange,api,save):
        exchange.return_value={'access_token':'x'*50,'expires_in':3600,'scope':'openid profile'}
        with self.assertRaises(ConnectError):link.linkedin_connect({'client_id':'my-client','mode':'native'})
        save.assert_not_called();api.assert_not_called()
    @patch.object(link,'LocalOAuthCallback',MockCallback)
    @patch.object(link,'vault_put')
    @patch.object(link,'request')
    @patch.object(link,'oauth_request')
    def test_pinterest_board_selection(self,exchange,api,save):
        exchange.return_value={'access_token':'pin-access'*5,'refresh_token':'pin-refresh'*5,'expires_in':3600,'scope':','.join(link.PIN_SCOPES)}
        api.side_effect=[{'username':'creator'}, {'items':[{'id':'123','name':'Test Board','privacy':'SECRET','owner':{'username':'creator'}},{'id':'456','privacy':'PUBLIC','owner':{'username':'other'}}]}, {'id':'123','privacy':'SECRET','owner':{'username':'creator'},'name':'Test Board'}]
        config={'client_id':'pinterest','client_secret':'example-secret','redirect_uri':link.PINTEREST_REDIRECT}
        def select(title,choices):
            self.assertEqual(len(choices),1)
            self.assertNotIn('access',choices[0])
            return choices[0]
        link.pinterest_connect(config,select)
        self.assertEqual(exchange.call_args.kwargs['auth'],('pinterest','example-secret'))
        rec=save.call_args.args[1];self.assertEqual(rec['board_id'],'123');self.assertEqual(rec['board_privacy'],'SECRET')
    @patch.object(link,'vault_put')
    @patch.object(link,'request')
    @patch.object(link,'oauth_request')
    @patch.object(link,'vault_get')
    def test_pinterest_refresh_mismatch(self,get,exchange,api,save):
        get.return_value={'client_id':'cid','client_secret':'owner-secret'}
        exchange.return_value={'access_token':'new-access-token','expires_in':2000,'refresh_token':'new-refresh-token'}
        api.return_value={'username':'other'}
        a={'id':'creator','mode':'oauth','client_id':'cid','access':'old-access-token','refresh':'old-refresh-token','expires_at':0}
        with self.assertRaises(ConnectError):link.pinterest_refresh(a)
        save.assert_not_called()
    @patch.object(meta,'LocalOAuthCallback',MockCallback)
    @patch.object(meta,'vault_put')
    @patch.object(meta,'request')
    @patch.object(meta,'oauth_request')
    def test_shared_meta_login_and_selection(self,exchange,api,save):
        exchange.side_effect=[{'access_token':'short'*10},{'access_token':'long'*10}]
        scopes=meta.SCOPES['Facebook']|meta.SCOPES['Instagram']
        api.side_effect=[{'data':[{'permission':x,'status':'granted'} for x in scopes]},
          {'data':[{'id':'123','name':'Test Page','tasks':['CREATE_CONTENT'],'access_token':'page-token'*5,'instagram_business_account':{'id':'456'}}]},
          {'id':'123','name':'Test Page','category':'Creator'},
          {'id':'456','username':'test_ig'}]
        def select(title,choices):
            self.assertNotIn('access',choices[0]);return choices[0]
        result=meta.meta_connect({'client_id':'12345','client_secret':'a'*32,'config_id':'678','redirect_uri':meta.FACEBOOK_REDIRECT},select)
        self.assertEqual(result,{'Facebook':'Test Page','Instagram':'test_ig'})
        self.assertEqual(save.call_count,2)
    @patch.object(meta,'LocalOAuthCallback',MockCallback)
    @patch.object(meta,'vault_put')
    @patch.object(meta,'request')
    @patch.object(meta,'oauth_request')
    def test_threads_oauth(self,exchange,api,save):
        exchange.side_effect=[{'user_id':'123','access_token':'short-token'*5},{'access_token':'long-token'*5,'expires_in':5184000},{'access_token':'app-token'*5},{'data':{'is_valid':True,'user_id':'123','scopes':['threads_basic','threads_content_publish']}}]
        api.return_value={'id':'123','username':'creator'}
        cfg={'client_id':'1234','client_secret':'a'*32,'redirect_uri':meta.THREADS_REDIRECT,'tls_cert':'certificate.pem','tls_key':'key.pem'}
        meta.threads_connect(cfg)
        self.assertEqual(save.call_args.args[1]['id'],'123')
        self.assertEqual(save.call_args.args[1]['mode'],'oauth')
    @patch.object(meta,'vault_put')
    def test_threads_expiry(self,save):
        with self.assertRaises(ConnectError):meta.refresh_threads({'oauth':True,'expires_at':0})
        save.assert_not_called()
    def test_setup_native_never_keeps_secret(self):
        cfg=setup.validate('LinkedIn',{'client_id':'abc','mode':'native','client_secret':'unused-secret'})
        self.assertNotIn('client_secret',cfg)
        self.assertEqual(cfg['redirect_uri'],'')
    def test_google_rejects_bad_token_endpoint(self):
        with self.assertRaises(ConnectError):
            direct.youtube_config({'installed':{'client_id':'test.apps.googleusercontent.com','client_secret':'test','auth_uri':'https://accounts.google.com/o/oauth2/auth','token_uri':'https://example.com/token'}})

class VaultTests(unittest.TestCase):
    def test_chunked_vault_and_legacy_record(self):
        store={}
        mock=SimpleNamespace(set_password=lambda service,name,val:store.__setitem__((service,name),val),get_password=lambda service,name:store.get((service,name)),delete_password=lambda service,name:store.pop((service,name),None))
        original={'access':'a'*4500,'refresh':'b'*4200}
        with patch.object(direct,'_vault_backend',return_value=mock):
            direct.vault_put('Bluesky',original)
            self.assertGreater(len(store),1)
            self.assertEqual(direct.vault_get('Bluesky'),original)
            direct.vault_put('Bluesky',{'access':'short'})
            self.assertEqual(len(store),1)
            self.assertEqual(direct.vault_get('Bluesky'),{'access':'short'})
            direct.vault_remove('Bluesky');self.assertEqual(store,{})
    def test_incomplete_vault_refuses_to_load(self):
        store={}
        mock=SimpleNamespace(set_password=lambda service,name,val:store.__setitem__((service,name),val),get_password=lambda service,name:store.get((service,name)),delete_password=lambda service,name:store.pop((service,name),None))
        with patch.object(direct,'_vault_backend',return_value=mock):
            direct.vault_put('Bluesky',{'access':'a'*2000})
            chunk=next(k for k in store if '--' in k[1]);store.pop(chunk)
            with self.assertRaises(ConnectError):direct.vault_get('Bluesky')

if __name__=='__main__':unittest.main()
