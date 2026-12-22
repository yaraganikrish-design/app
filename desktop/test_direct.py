import pathlib,tempfile,unittest
from unittest.mock import patch
import direct_publish as d
class DirectTests(unittest.TestCase):
    def test_hosts(self):
        for u in ('https://bsky.social/xrpc/a','https://test.us-east.host.bsky.network/xrpc/abc','https://mastodon.social/api/v1/statuses'):
            self.assertTrue(d._url_ok(u))
        for u in ('https://mastodon.social.example.org/a','https://bsky.social@example.org','http://bsky.social','https://evil.org'):
            self.assertFalse(d._url_ok(u))
    def test_preflight(self):
        self.assertEqual(d.preflight('Bluesky','title','hello',[]),([],[]))
        with self.assertRaises(d.ConnectError):d.preflight('Bluesky','title','x'*301,[])
        with self.assertRaises(d.ConnectError):d.preflight('Mastodon','','',[])
        with self.assertRaises(d.ConnectError):d.preflight('YouTube','title','body',[])
        with tempfile.TemporaryDirectory() as tmp:
            p=pathlib.Path(tmp)/'video.mp4';p.write_bytes(b'sample')
            self.assertEqual(d.preflight('YouTube','title','body',[str(p)])[1],['video/mp4'])
            with self.assertRaises(d.ConnectError):d.preflight('Bluesky','title','body',[str(p)])
            with self.assertRaises(d.ConnectError):d.publish('YouTube',{},'title','body',[str(p)],'private','key')
    def test_bsky_tags(self):
        t=d._facet_tags('é #Creator')
        self.assertEqual(t[0]['index'],{'byteStart':3,'byteEnd':11})
        self.assertEqual(t[0]['features'][0]['tag'],'Creator')
    def test_bsky_receipt(self):
        acc={'did':'did:plc:test','pds':'https://bsky.social','access':'fake'}
        with patch.object(d,'bluesky_refresh',return_value=acc),patch.object(d,'req',return_value={'uri':'at://did:plc:test/app.bsky.feed.post/test','cid':'test'}) as req:
            self.assertEqual(d.bluesky_publish(acc,'hello #tag',[],[]),'https://bsky.app/profile/did:plc:test/post/test')
            self.assertEqual(req.call_args.kwargs['json']['record']['text'],'hello #tag')
            self.assertEqual(req.call_args.kwargs['json']['repo'],'did:plc:test')
        with patch.object(d,'bluesky_refresh',return_value=acc),patch.object(d,'req',return_value={'uri':'at://did:plc:other/app.bsky.feed.post/test','cid':'test'}):
            with self.assertRaises(d.ConnectError):d.bluesky_publish(acc,'hello',[],[])
    def test_masto_receipt_and_media(self):
        acc={'id':'1','access':'fake'}
        with tempfile.TemporaryDirectory() as tmp:
            p=pathlib.Path(tmp)/'a.png';p.write_bytes(b'test')
            def fake(method,url,token,**kwargs):
                if url.endswith('/media'):
                    self.assertEqual(kwargs['files']['file'][1].read(),b'test')
                    return {'id':'123','url':'https://files.mastodon.social/x'}
                self.assertEqual(kwargs['headers']['Idempotency-Key'],'key');self.assertEqual(kwargs['json']['media_ids'],['123'])
                return {'id':'456','account':{'id':'1'},'url':'https://mastodon.social/@test/456'}
            with patch.object(d,'req',side_effect=fake):
                self.assertEqual(d.mastodon_publish(acc,'hello',[p],['image/png'],'unlisted','key'),'https://mastodon.social/@test/456')
        with patch.object(d,'req',return_value={'id':'456','account':{'id':'other'},'url':'https://mastodon.social/@test/456'}):
            with self.assertRaises(d.ConnectError):d.mastodon_publish(acc,'hello',[],[],'public','key')
if __name__=='__main__':unittest.main()
