import unittest, tempfile, pathlib
from core import *
class Tests(unittest.TestCase):
    def test_tags(self): self.assertEqual(tags('AI, #Creator #ai #தமிழ் !bad'),['#AI','#Creator','#தமிழ்'])
    def test_caption(self):self.assertEqual(caption('Hi #ai','AI creator'),'Hi #ai\n\n#creator')
    def test_next(self):
        p=new_project();p['status']['YouTube']='handoff';self.assertEqual(next_destination(p),'Instagram');self.assertEqual(len(p['destinations']),9)
    def test_blue(self):
        def fetch(url):
            if 'getProfile' in url:return {'did':'did:plc:123abc'}
            return {'posts':[{'uri':'at://did:plc:123abc/app.bsky.feed.post/abc','likeCount':42,'replyCount':0,'repostCount':5}]}
        m=refresh_public('https://bsky.app/profile/test.bsky.social/post/abc',fetch);self.assertEqual((m['likes'],m['comments'],m['shares'],m['views']),(42,0,5,None))
    def test_masto(self):
        m=refresh_public('https://mastodon.social/@test/123',lambda u:{'id':'123','visibility':'public','favourites_count':4,'replies_count':0,'reblogs_count':2});self.assertEqual((m['likes'],m['shares'],m['views']),(4,2,None))
    def test_hosts(self):
        for v in ('http://mastodon.social/@x/2','https://localhost/@x/2','https://mastodon.social.evil/@x/2','https://bsky.app:8000/profile/a/post/b','https://user@bsky.app/profile/a/post/b'):
            with self.assertRaises(ValueError):parse_public_link(v)
    def test_private(self):
        with self.assertRaises(ValueError):refresh_public('https://mastodon.social/@test/123',lambda u:{'id':'123','visibility':'private','favourites_count':4})
    def test_storage(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)/'workspace.json';w=load_workspace(p);save_workspace(p,w);self.assertEqual(load_workspace(p),w)
if __name__=='__main__':unittest.main(verbosity=2)
