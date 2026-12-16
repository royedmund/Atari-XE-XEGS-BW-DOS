"""Exercise offline image operations using temporary files only."""
import tempfile
import unittest
from pathlib import Path
from test_rebuild_picohd import fixture, FAKE, pack, split
from picohd_manager import Image


def sample(path):
    path.write_bytes(pack([fixture(0,('DOS',)),fixture(1,('MUSIC','TOOLS','COMMS')),
                           fixture(2),fixture(3,('TEMP',))]))


class FileTests(unittest.TestCase):
    def test_large_file(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'PICOHD.IMG'
            sample(p)
            img=Image(p)
            payload=bytes(range(256))*32768
            img.change(2,(),'put',{'LARGE.BIN':payload,'EMPTY.TXT':b''})
            self.assertEqual(img.read(2,(),'LARGE.BIN'),payload)
            self.assertEqual(img.read(2,(),'EMPTY.TXT'),b'')
            with self.assertRaisesRegex(ValueError,'Disk full'):
                img.change(2,(),'put',{'OTHER.BIN':payload})
            self.assertEqual(len(img.files(2,())),2)

    def test_cycle(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'PICOHD.IMG'
            sample(p)
            self.cycle(p)

    def cycle(self,p):
        original=p.read_bytes()
        img=Image(p)
        with self.assertRaises(PermissionError):
            img.change(0,(),'put',{'BAD.COM':FAKE})
        img.change(3,('TEMP',),'mkdir',{'DEMO':None})
        folder=('TEMP','DEMO')
        img.change(3,folder,'put',{'DEMO.COM':FAKE,'NOTES.TXT':bytes(range(256))*200})
        with self.assertRaises(FileExistsError):
            img.change(3,folder,'put',{'FIRST.TXT':b'x','DEMO.COM':FAKE})
        self.assertEqual(len(img.files(3,folder)),2)
        img.change(3,folder,'rename',{'DEMO.COM':'PLAY.COM'})
        img.export(3,folder,['PLAY.COM'],p.parent)
        self.assertEqual((p.parent/'PLAY.COM').read_bytes(),FAKE)
        with self.assertRaises(FileExistsError):
            img.export(3,folder,['PLAY.COM'],p.parent)
        img.change(3,folder,'delete',{'PLAY.COM':None})
        self.assertEqual(img.undo(),3)
        self.assertEqual(img.read(3,folder,'PLAY.COM'),FAKE)
        img.change(3,folder,'delete',{'NOTES.TXT':None})
        new=p.with_name('NEW.IMG')
        img.save(new)
        self.assertEqual(p.read_bytes(),original)
        self.assertEqual(split(original)[:3],img.parts[:3])
        img=Image(new)
        self.assertEqual(img.read(3,folder,'PLAY.COM'),FAKE)
        self.assertEqual(len(img.files(3,folder)),1)
        old=new.read_bytes()
        img.change(3,folder,'put',{'PLAY.COM':b'new'},True)
        backup=img.save()
        self.assertEqual(backup.read_bytes(),old)
        self.assertEqual(Image(new).read(3,folder,'PLAY.COM'),b'new')
        img.change(3,folder,'delete',{'PLAY.COM':None})
        new.write_bytes(old)
        with self.assertRaises(RuntimeError):
            img.save()
        self.assertEqual(new.read_bytes(),old)


if __name__=='__main__':
    unittest.main()
