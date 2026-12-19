import base64
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock
import sys

import png_library as png
from desktop import Api


class PngTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)/'repo'
        (self.root/'assets').mkdir(parents=True)
        self.db = self.root.parent/'png-visibility.sqlite3'
        self.paths = ['assets/테스트.png','assets/a.PNG']
        self.raw = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=')
        for path in self.paths:
            (self.root/path).write_bytes(self.raw)

    def test_local_visibility(self):
        png.visibility(self.db,'me/foo',self.root,self.paths)
        self.assertEqual(png.visibility(self.db,'me/bar',self.root),[])
        self.assertEqual(png.visibility(self.db,'ME/FOO',self.root),sorted(self.paths))
        result = png.visibility(self.db,'me/foo',self.root,self.paths[:1],False)
        self.assertEqual(result,self.paths[1:])
        self.assertFalse((self.root/self.db.name).exists())
        for path in self.paths:
            self.assertEqual((self.root/path).read_bytes(), self.raw)

    def test_copy_and_preview(self):
        path = self.paths[0]
        info = png.preview(self.root,path)
        self.assertEqual(base64.b64decode(info['url'].split(',')[1]), self.raw)
        self.assertEqual(info['size'],len(self.raw))
        dest = self.root.parent/'copy.png'
        png.export(self.root,path,None)
        self.assertFalse(dest.exists())
        png.export(self.root,path,[str(dest.with_suffix(''))])
        self.assertEqual(dest.read_bytes(),self.raw)
        for target in [dest,self.root/path,self.root/'new.png']:
            with self.assertRaises(ValueError):
                png.export(self.root,path,str(target))
        for invalid in ['assets/../outside.png','other.png','assets/file.txt']:
            with self.assertRaises(ValueError):
                png.source(self.root,invalid)

    def test_dialog(self):
        web = Mock()
        target = self.root.parent/'export.png'
        window = Mock()
        web.windows = [window]
        window.create_file_dialog.return_value = str(target)
        with patch.dict(sys.modules,{'webview':web}), patch('desktop.repo',return_value=self.root), patch('desktop.CONFIG',self.root.parent/'settings.json'):
            api = Api()
            self.assertIn('data',api.run('png_save','test/repo',{'path':self.paths[1]}))
            self.assertEqual(target.read_bytes(),self.raw)
            self.assertEqual(api.run('png_visibility','test/repo',{'paths':self.paths,'hide':True})['data'],sorted(self.paths))
