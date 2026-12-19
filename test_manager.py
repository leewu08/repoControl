import json
import tempfile
import unittest
from pathlib import Path
from urllib.request import urlopen
from urllib.error import HTTPError
from manager import git, publish, catalog, plan, safe
from preview import start


class RepoTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        p = self.root = Path(temp.name) / 'work'
        p.mkdir()
        git(p, 'init', '-b', 'main')
        git(p, 'config', 'user.email', 'test@example.org')
        git(p, 'config', 'user.name', 'Test')
        git(p, 'init', '--bare', '../origin.git')
        git(p, 'remote', 'add', 'origin', '../origin.git')
        (p/'labs/archive').mkdir(parents=True)
        (p/'assets').mkdir()
        (p/'assets/a.png').write_bytes(b'image')
        entries = [{'id': 'now', 'path': 'current.html'}, {'id': 'old', 'path': 'archive/old.html'}]
        for e in entries:
            (p/'labs'/e['path']).write_text(e['id'])
        (p/'labs/versions.json').write_text(json.dumps(dict(defaultId='now',entries=entries)))
        git(p,'add','.')
        git(p,'commit','-m','test')
        git(p,'push','-u','origin','main')
        self.head = git(p,'rev-parse','HEAD')

    def test_round_trip(self):
        p = self.root
        publish(p,self.head,{'old':True})
        self.assertEqual(catalog(p)['trash'][0]['id'],'old')
        self.assertFalse((p/'labs/archive/old.html').exists())
        self.assertEqual((p/'labs/trash/archive/old.html').read_text(),'old')
        self.assertEqual(git(p,'rev-parse','HEAD'),git(p,'rev-parse','origin/main'))
        url, stop = start(p,'old')
        try:
            with urlopen(url) as r:
                self.assertEqual(r.read(),b'old')
            with self.assertRaises(HTTPError):
                urlopen(url.replace('labs/archive/old.html','.git/config'))
        finally:
            stop()
        publish(p,git(p,'rev-parse','HEAD'),{'old':False})
        self.assertEqual((p/'labs/archive/old.html').read_text(),'old')
        self.assertEqual((p/'assets/a.png').read_bytes(), b'image')
        self.assertEqual(git(p,'status','--porcelain'),'')

    def test_reject(self):
        p = self.root
        for path in ['../top','labs/.git/config','C:/x','x\\y']:
            with self.assertRaises(ValueError):
                safe(p,path)
        for changes in [{'now':True},{'missing':True},{'old':False}]:
            with self.assertRaises(ValueError):
                plan(p,catalog(p),changes)
        with self.assertRaises(RuntimeError):
            publish(p,'stale',{'old':True})
        (p/'other').write_text('unrelated')
        with self.assertRaises(RuntimeError):
            publish(p,self.head,{'old':True})
        self.assertEqual((p/'other').read_text(),'unrelated')

    def test_commit_failure(self):
        p = self.root
        git(p,'config','user.email','')
        git(p,'config','user.name','')
        with self.assertRaises(RuntimeError):
            publish(p,self.head,{'old':True})
        self.assertEqual(git(p,'status','--porcelain'),'')
        self.assertEqual((p/'labs/archive/old.html').read_text(),'old')

    def test_update_from_old_checkout(self):
        from unittest.mock import patch
        import sys
        from desktop import Api
        old = self.root.parent/'older'
        git(self.root,'clone','-b','main','../origin.git','../older')
        git(old,'config','user.email','test@example.org')
        git(old,'config','user.name','Test')
        git(old,'rm','-r','assets','labs')
        (old/'README').write_text('no simulator yet')
        git(old,'add','README')
        git(old,'commit','-m','old layout')
        git(old,'push','origin','main')
        git(self.root,'pull','--ff-only')
        git(self.root,'revert','--no-edit','HEAD')
        git(self.root,'push','origin','main')
        api = Api()
        with patch.dict(sys.modules, {'webview':object()}), patch('desktop.repo',return_value=old):
            original = api.run('inspect')['data']
            self.assertIsNone(original['manifest'])
            self.assertEqual(original['images'],[])
            (old/'local').write_text('keep')
            self.assertIn('error',api.run('pull','',original))
            (old/'local').unlink()
            self.assertIn('data',api.run('pull','',original))
            updated = api.run('inspect')['data']
            self.assertEqual(len(updated['manifest']['entries']),2)
            self.assertEqual(updated['images'],['assets/a.png'])

    def test_programs_and_hub(self):
        from preview import programs
        from urllib.parse import urljoin
        p = self.root
        (p/'index.html').write_text('main')
        (p/'labs/simulator.html').write_text('hub')
        (p/'src').mkdir()
        (p/'src/template.html').write_text('template')
        self.assertEqual([a['id'] for a in programs(p,None)], ['main'])
        self.assertEqual([a['id'] for a in programs(p,catalog(p))], ['main','hub'])
        for ident in ['main','hub']:
            url, stop = start(p,ident,program=True)
            try:
                with urlopen(url) as r:
                    self.assertEqual(r.read().decode(), ident)
                if ident=='hub':
                    with urlopen(urljoin(url,'versions.json')) as r:
                        self.assertEqual(json.load(r)['defaultId'],'now')
                    with urlopen(urljoin(url,'current.html')) as r:
                        self.assertEqual(r.read(), b'now')
                        self.assertIn("frame-ancestors 'self'",r.headers['Content-Security-Policy'])
                    with self.assertRaises(HTTPError):
                        urlopen(urljoin(url,'../src/template.html'))
            finally:
                stop()
