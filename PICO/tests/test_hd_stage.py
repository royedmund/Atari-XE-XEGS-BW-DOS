"""Host-side verification and staging acknowledgement tests, no hardware."""
import pathlib,sys,tempfile,unittest
from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"tools"))
from pc_hd_write import verify_files,stage_files,writable_drives
class Tests(unittest.TestCase):
    def test_verify(self):
        class Fake:
            def resolve(self,parts):return [SimpleNamespace(name="TEST.XEX",directory=False)]
            def file(self,e):return iter([b"ab",b"cd"])
        @contextmanager
        def v(port,drive):yield Fake()
        with tempfile.TemporaryDirectory() as d,patch("pc_hd_write.volume",v):
            p=pathlib.Path(d)/"TEST.XEX";p.write_bytes(b"abcd")
            self.assertEqual(verify_files(None,4,[],[p])[0][:2],("TEST.XEX",4))
            p.write_bytes(b"abce")
            with self.assertRaises(ValueError):verify_files(None,4,[],[p])
    def test_drive_guard(self):
        for d in (1,5,8):
            with self.assertRaises(PermissionError):stage_files(None,d,[],[])
    def test_capabilities(self):
        self.assertEqual(writable_drives(b'HD D4 STAGED'),{4})
        self.assertEqual(writable_drives(b'HD D2 D3 D4 STAGED'),{2,3,4})
        self.assertEqual(writable_drives(b'HD D2 D4 STAGED'),{2,4})
        for cap in (b'HD RECOVERY',b'HD REBOOT',b'HD D1 STAGED',b'HD READONLY'):
            self.assertEqual(writable_drives(cap),set())
        with patch('pc_hd_write.request',return_value=b'HD D4 STAGED'):
            for d in (2,3):
                with self.assertRaises(PermissionError):stage_files(None,d,[],[])
    def test_stage_targets(self):
        old=bytes(128);new=bytearray(old);new[38]=1
        class Fake:
            ss=256;sectors=64
            def resolve(self,parts):return []
            def sector(self,n):return old if n==1 else bytes(256)
        class FakeWriter:
            def __init__(self,v):pass
            def add(self,*args):pass
            def delta(self):return {1:(old,bytes(new))}
        for drive,tag in ((2,b'PHDJ0572'),(3,b'PHDJ0573'),(4,b'PHDJ051\0')):
            @contextmanager
            def vol(port,unit,*,handoff=False):
                self.assertEqual(unit,drive);self.assertTrue(handoff);yield Fake()
            def upload(port,path,*args):
                self.assertEqual(path.read_bytes()[:8],tag)
            with tempfile.TemporaryDirectory() as tmp,patch('pc_hd_write.request',side_effect=[b'HD D2 D3 D4 STAGED',b'HD LOCK HANDOFF',b'HD PENDING']),patch('pc_hd_write.volume',vol),patch('pc_hd_write.Writer',FakeWriter),patch('pc_hd_write.Volume',return_value=Fake()),patch('pc_hd_write.upload',side_effect=upload) as up:
                file=pathlib.Path(tmp)/'TEST.XEX';file.write_bytes(b'NEW')
                self.assertTrue(stage_files(SimpleNamespace(timeout=5),drive,[],[file]))
                up.assert_called_once()
    def test_capability_guard(self):
        with patch("pc_hd_write.request",return_value=b"HD READONLY"):
            with self.assertRaises(PermissionError):stage_files(None,4,[],[])
if __name__=="__main__":unittest.main()
