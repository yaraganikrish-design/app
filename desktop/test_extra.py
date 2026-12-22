"""Offline protocol fixtures; no accounts, network, or credentials required."""
import base64,pathlib,tempfile,unittest,sys,types
from unittest.mock import patch,Mock
import extra_publish as e

TOK='fake-token-for-mocks-only'
class ProtocolTests(unittest.TestCase):
    def setUp(self):
        # A transport fixture is intentionally usable without pip/network.
        module=types.SimpleNamespace(request=Mock(),RequestException=type('RequestException',(Exception,),{}))
        self.request_module=patch.dict(sys.modules,{'requests':module});self.request_module.start();self.addCleanup(self.request_module.stop)
        self.tmp=tempfile.TemporaryDirectory()
        self.root=pathlib.Path(self.tmp.name)
        self.img=self.root/'image.jpg';self.img.write_bytes(b'image fixture')
        self.vid=self.root/'video.mp4';self.vid.write_bytes(b'video fixture')
        self.a={'id':'123','access':TOK}
        self.li={'id':'urn:li:person:AbC1','access':TOK}
        self.pin={'id':'creator','board_id':'987','access':TOK}
    def tearDown(self):self.tmp.cleanup()
    def publish(self,n,paths=(),visibility='public',options=None,body='Caption',account=None,title='Title'):
        return e.publish(n,account or self.a,title,body,[str(p) for p in paths],visibility,options)
    def test_reject_foreign_hosts_and_auth(self):
        for url,token,kind,method in [
          ('https://evil.test/',TOK,None,'GET'),
          ('https://graph.facebook.com.evil.test/',TOK,None,'GET'),
          ('https://evil.test@graph.facebook.com/',TOK,None,'GET'),
          ('http://graph.facebook.com/',TOK,None,'GET'),
          ('https://graph.facebook.com:444/',TOK,None,'GET'),
          ('https://www.linkedin.com/not-upload?q=1',TOK,'linkedin_image','PUT'),
          ('https://evil.test/dms-uploads/test',TOK,'linkedin_image','PUT'),
          ('https://www.linkedin.com/dms-uploads/test',TOK,'linkedin_video','PUT'),
          ('https://pinterest-media-upload.s3-accelerate.amazonaws.com.evil.test/',None,'pinterest','POST'),
          ('https://pinterest-media-upload.s3-accelerate.amazonaws.com/',TOK,'pinterest','POST'),
          ]:
            with self.subTest(url=url,kind=kind),patch('requests.request') as req:
                with self.assertRaises(e.ConnectError):e.request(method,url,token,upload_kind=kind)
                req.assert_not_called()
        self.assertFalse(e.https_url(None));self.assertFalse(e.https_url('https://a.test\n'))
    def test_no_redirect_or_auth_on_signed_uploads(self):
        r=Mock(status_code=200,content=b'');r.json.return_value={}
        with patch('requests.request',return_value=r) as req:
            e.request('PUT','https://www.linkedin.com/dms-uploads/test',TOK,upload_kind='linkedin_image',raw=True)
            self.assertEqual(req.call_args.kwargs['headers']['Authorization'],'Bearer '+TOK)
            self.assertFalse(req.call_args.kwargs['allow_redirects'])
            e.request('PUT','https://www.linkedin.com/dms-uploads/test',upload_kind='linkedin_video',raw=True)
            self.assertNotIn('Authorization',req.call_args.kwargs['headers'])
            e.request('POST','https://pinterest-media-upload.s3-accelerate.amazonaws.com/',upload_kind='pinterest',raw=True)
            self.assertNotIn('Authorization',req.call_args.kwargs['headers'])
            with self.assertRaises(e.ConnectError):e.request('PUT','https://www.linkedin.com/dms-uploads/test',headers={'authorization':'secret'},upload_kind='linkedin_video',raw=True)
    def test_redirect_and_error_not_retried(self):
        r=Mock(status_code=302,content=b'');r.json.return_value={}
        with patch('requests.request',return_value=r) as req:
            with self.assertRaises(e.ConnectError):e.request('POST',e.META+'/123/feed',TOK)
            self.assertEqual(req.call_count,1);self.assertFalse(req.call_args.kwargs['allow_redirects'])
    def test_connect_identities(self):
        fixtures=[
          ('Facebook',{'id':'321','name':'Page','category':'Creator'},'', '', 'Page'),
          ('Instagram',{'id':'321','username':'ig'},'321','','ig'),
          ('Threads',{'id':'321','username':'threads'},'','','threads'),
          ('LinkedIn',{'sub':'AbC','name':'Member'},'','','Member')]
        for name,me,account,board,label in fixtures:
            with self.subTest(name=name),patch.object(e,'request',return_value=me),patch.object(e,'vault_put') as v:
                self.assertEqual(e.connect(name,TOK,account,board),label)
                self.assertEqual(v.call_args.args[0],name);self.assertEqual(v.call_args.args[1]['access'],TOK)
        with patch.object(e,'request',side_effect=[{'username':'owner'},{'id':'55','owner':{'username':'owner'},'privacy':'SECRET','name':'Board'}]),patch.object(e,'vault_put') as v:
            self.assertEqual(e.connect('Pinterest',TOK,board_id='55'),'owner / Board')
            self.assertEqual(v.call_args.args[1]['board_privacy'],'SECRET')
    def test_wrong_identity_not_persisted(self):
        with patch.object(e,'request',return_value={'id':'123','name':'Person'}),patch.object(e,'vault_put') as v:
            with self.assertRaises(e.ConnectError):e.connect('Facebook',TOK)
            v.assert_not_called()
        with patch.object(e,'request',side_effect=[{'username':'owner'},{'id':'55','owner':{'username':'other'}}]),patch.object(e,'vault_put') as v:
            with self.assertRaises(e.ConnectError):e.connect('Pinterest',TOK,board_id='55')
            v.assert_not_called()
    def test_preflight_blocks_unsupported_or_missing_parameters(self):
        fixtures=[
          ('Facebook',[],'',{}),
          ('Facebook',[self.img,self.vid],'x',{}),
          ('Instagram',[self.img],'x',{}),
          ('Instagram',[self.img],'x',{'media_url':'http://example.test/p.jpg'}),
          ('Threads',[self.vid],'x',{}),
          ('Threads',[],'a'*501,{}),
          ('LinkedIn',[self.img,self.vid],'x',{}),
          ('Pinterest',[self.vid],'x',{}),
          ('Pinterest',[self.vid],'x',{'cover_path':str(self.vid)}),
          ('Facebook',[self.root/'missing.jpg'],'x',{}),
          ('X',[],'hi',{})]
        for name,files,body,options in fixtures:
            with self.subTest(name=name,body=body[:10],files=files),patch.object(e,'request') as req:
                with self.assertRaises(e.ConnectError):self.publish(name,files,options=options,body=body)
                req.assert_not_called()
    def test_public_only_routes_reject_private_before_network(self):
        for name,files in [('Instagram',[self.vid]),('Threads',[]),('LinkedIn',[])]:
            with self.subTest(name=name),patch.object(e,'request') as req:
                with self.assertRaises(e.ConnectError):self.publish(name,files,'private')
                req.assert_not_called()
    def test_facebook_text_draft_and_photo(self):
        with patch.object(e,'request',return_value={'id':'123_456'}) as req:
            self.assertEqual(self.publish('Facebook',visibility='draft'),'Facebook draft receipt 123_456')
            self.assertEqual(req.call_args.kwargs['data'],{'message':'Caption','published':'false'})
        def fake(method,url,token,**kw):
            self.assertEqual(url,e.META+'/123/photos');self.assertEqual(token,TOK)
            self.assertEqual(kw['files']['source'][1].read(),b'image fixture')
            self.assertEqual(kw['data']['published'],'true')
            return {'post_id':'123_789','id':'789'}
        with patch.object(e,'request',side_effect=fake):
            self.assertEqual(self.publish('Facebook',[self.img]),'https://www.facebook.com/123_789')
    def test_facebook_local_reel_uses_returned_version_and_draft(self):
        log=[]
        def fake(method,url,token=None,**kw):
            log.append(url)
            if kw.get('data')=={'upload_phase':'start'}:
                return {'video_id':'678','upload_url':'https://rupload.facebook.com/video-upload/v26.0/678'}
            if url.startswith('https://rupload.'):
                self.assertIsNone(token);self.assertEqual(kw['headers']['Authorization'],'OAuth '+TOK)
                self.assertEqual(kw['headers']['offset'],'0');self.assertEqual(kw['data'].read(),b'video fixture')
                return {'success':True}
            self.assertEqual(kw['data']['video_state'],'DRAFT');self.assertEqual(kw['data']['video_id'],'678')
            return {'success':True}
        with patch.object(e,'request',side_effect=fake):
            self.assertEqual(self.publish('Facebook',[self.vid],'draft'),'Facebook draft receipt 678')
        self.assertEqual(len(log),3)
    def test_meta_refuses_untrusted_upload_endpoint(self):
        for uri in ['https://evil.test/video-upload/v26.0/678','https://rupload.facebook.com/video-upload/v26.0/679','https://rupload.facebook.com/video-upload/v26.0/678?x=1']:
            with self.subTest(uri=uri),patch.object(e,'request',return_value={'video_id':'678','upload_url':uri}) as req:
                with self.assertRaises(e.ConnectError):self.publish('Facebook',[self.vid])
                self.assertEqual(req.call_count,1)
    def test_instagram_local_reel_and_explicit_publish_receipt(self):
        series=[]
        def fake(method,url,token=None,**kw):
            series.append((method,url))
            if url.endswith('/media'):
                self.assertEqual(kw['data']['upload_type'],'resumable');self.assertEqual(kw['data']['media_type'],'REELS')
                return {'id':'333','uri':'https://rupload.facebook.com/ig-api-upload/v26.0/333'}
            if url.startswith('https://rupload.'):
                self.assertEqual(kw['data'].read(),b'video fixture');self.assertEqual(kw['headers']['Authorization'],'OAuth '+TOK)
                return {'success':True}
            if url.endswith('/333'):return {'status_code':'FINISHED'}
            if url.endswith('/media_publish'):
                self.assertEqual(kw['data']['creation_id'],'333');return {'id':'456'}
            return {'id':'456','permalink':'https://www.instagram.com/reel/Test/'}
        with patch.object(e,'request',side_effect=fake):
            self.assertEqual(self.publish('Instagram',[self.vid]),'https://www.instagram.com/reel/Test/')
        self.assertEqual([m for m,_ in series],['POST','POST','GET','POST','GET'])
    def test_instagram_hosted_photo_no_fake_permalink(self):
        with patch.object(e,'request',side_effect=[{'id':'333'},{'status_code':'FINISHED'},{'id':'456'}, e.ConnectError('no permalink')]) as req:
            self.assertEqual(self.publish('Instagram',[self.img],options={'media_url':'https://example.test/image.jpg'}),'API receipt 456 (permalink unavailable)')
            self.assertEqual(req.call_args_list[0].kwargs['data']['image_url'],'https://example.test/image.jpg')
    def test_instagram_processing_failure_no_publish(self):
        with patch.object(e,'request',side_effect=[{'id':'333','uri':'https://rupload.facebook.com/ig-api-upload/v26.0/333'},{'success':True},{'status_code':'ERROR'}]) as req:
            with self.assertRaises(e.ConnectError):self.publish('Instagram',[self.vid])
            self.assertEqual(req.call_count,3);self.assertFalse(any('/media_publish' in c.args[1] for c in req.call_args_list))
    def test_threads_text_and_hosted_media(self):
        with patch.object(e,'request',side_effect=[{'id':'333'},{'id':'456'},{'id':'456','permalink':'https://www.threads.com/@creator/post/test'}]) as req:
            self.assertEqual(self.publish('Threads'),'https://www.threads.com/@creator/post/test')
            self.assertEqual(req.call_args_list[0].kwargs['data'],{'text':'Caption','media_type':'TEXT'})
        with patch.object(e,'request',side_effect=[{'id':'333'},{'status':'FINISHED'},{'id':'456'},{'id':'456','permalink':'https://evil.test/post'}]) as req:
            self.assertEqual(self.publish('Threads',[self.vid],options={'media_url':'https://example.test/video.mp4'}),'API receipt 456 (permalink unavailable)')
            self.assertEqual(req.call_args_list[0].kwargs['data']['video_url'],'https://example.test/video.mp4')
    def test_linkedin_text(self):
        r=Mock(headers={'x-restli-id':'urn:li:share:1234'})
        with patch.object(e,'request',return_value=r) as req:
            self.assertEqual(self.publish('LinkedIn',account=self.li),'https://www.linkedin.com/feed/update/urn:li:share:1234/')
            self.assertEqual(req.call_args.kwargs['json']['author'],self.li['id'])
            self.assertEqual(req.call_args.kwargs['json']['visibility'],'PUBLIC')
    def test_linkedin_image_put_auth_no_forced_read(self):
        url='https://www.linkedin.com/dms-uploads/test/uploaded-image/0'
        def fake(method,endpoint,token=None,**kw):
            if endpoint.endswith('initializeUpload'):
                return {'value':{'image':'urn:li:image:ABC','uploadUrl':url}}
            if endpoint==url:
                self.assertEqual(token,TOK);self.assertEqual(kw['upload_kind'],'linkedin_image')
                self.assertEqual(kw['data'].read(),b'image fixture');return Mock()
            self.assertEqual(method,'POST');self.assertEqual(kw['json']['content']['media']['id'],'urn:li:image:ABC')
            return Mock(headers={'x-restli-id':'urn:li:share:1234'})
        with patch.object(e,'request',side_effect=fake) as req:
            self.assertEqual(self.publish('LinkedIn',[self.img],account=self.li),'https://www.linkedin.com/feed/update/urn:li:share:1234/')
            self.assertEqual(req.call_count,3)
    def test_linkedin_video_parts_and_finalize(self):
        url='https://www.linkedin.com/dms-uploads/test/'
        def fake(method,endpoint,token=None,**kw):
            if endpoint.endswith('initializeUpload'):
                self.assertEqual(kw['json']['initializeUploadRequest']['fileSizeBytes'],len(b'video fixture'))
                return {'value':{'video':'urn:li:video:ABC','uploadToken':'upload-token','uploadInstructions':[{'firstByte':0,'lastByte':4,'uploadUrl':url+'0'},{'firstByte':5,'lastByte':12,'uploadUrl':url+'1'}]}}
            if endpoint.startswith(url):
                self.assertEqual(kw['upload_kind'],'linkedin_video');self.assertIsNone(token)
                self.assertEqual(kw['data'],b'video' if endpoint.endswith('0') else b' fixture')
                return Mock(headers={'ETag':'"etag-'+endpoint[-1]+'"'})
            if endpoint.endswith('finalizeUpload'):
                self.assertEqual(kw['json']['finalizeUploadRequest']['uploadedPartIds'],['etag-0','etag-1']);return {}
            if method=='GET':return {'status':'AVAILABLE'}
            self.assertEqual(kw['json']['content']['media']['id'],'urn:li:video:ABC')
            return Mock(headers={'x-restli-id':'urn:li:ugcPost:1234'})
        with patch.object(e,'request',side_effect=fake):
            self.assertEqual(self.publish('LinkedIn',[self.vid],account=self.li),'https://www.linkedin.com/feed/update/urn:li:ugcPost:1234/')
    def test_linkedin_invalid_ranges_fail_before_put(self):
        bad={'value':{'video':'urn:li:video:ABC','uploadInstructions':[{'firstByte':1,'lastByte':12,'uploadUrl':'https://www.linkedin.com/dms-uploads/test/'}]}}
        with patch.object(e,'request',return_value=bad) as req:
            with self.assertRaises(e.ConnectError):self.publish('LinkedIn',[self.vid],account=self.li)
            self.assertEqual(req.call_count,1)
    def test_pinterest_local_image_secret_board(self):
        board={'id':'987','owner':{'username':'creator'},'privacy':'SECRET'}
        with patch.object(e,'request',side_effect=[board,{'id':'444'}]) as req:
            self.assertEqual(self.publish('Pinterest',[self.img],'private',account=self.pin),'https://www.pinterest.com/pin/444/')
            self.assertEqual(req.call_args.kwargs['json']['media_source']['data'],base64.b64encode(b'image fixture').decode())
            self.assertEqual(req.call_args.kwargs['json']['board_id'],'987')
    def test_pinterest_video_and_cover(self):
        board={'id':'987','owner':{'username':'creator'},'privacy':'PUBLIC'}
        signed='https://pinterest-media-upload.s3-accelerate.amazonaws.com/'
        def fake(method,url,token=None,**kw):
            if url.endswith('/boards/987'):return board
            if url.endswith('/media'):
                return {'media_id':'444','upload_url':signed,'upload_parameters':{'policy':'signed','key':'path'}}
            if url==signed:
                self.assertIsNone(token);self.assertEqual(kw['data']['policy'],'signed')
                self.assertEqual(kw['files']['file'][1].read(),b'video fixture')
                return Mock()
            if url.endswith('/media/444'):return {'status':'succeeded'}
            source=kw['json']['media_source'];self.assertEqual(source['media_id'],'444')
            self.assertEqual(source['cover_image_data'],base64.b64encode(b'image fixture').decode())
            return {'id':'555'}
        with patch.object(e,'request',side_effect=fake):
            self.assertEqual(self.publish('Pinterest',[self.vid],options={'cover_path':str(self.img)},account=self.pin),'https://www.pinterest.com/pin/555/')
    def test_pinterest_visibility_or_board_change_stops_write(self):
        for privacy,owner,visibility in [('PUBLIC','creator','private'),('SECRET','creator','public'),('PUBLIC','other','public'),('PUBLIC','creator','bogus')]:
            with self.subTest(privacy=privacy,owner=owner,visibility=visibility),patch.object(e,'request',return_value={'id':'987','owner':{'username':owner},'privacy':privacy}) as req:
                with self.assertRaises(e.ConnectError):self.publish('Pinterest',[self.img],visibility,account=self.pin)
                self.assertLessEqual(req.call_count,1)
                self.assertFalse(any(c.args[0]=='POST' for c in req.call_args_list))

if __name__=='__main__':unittest.main()
