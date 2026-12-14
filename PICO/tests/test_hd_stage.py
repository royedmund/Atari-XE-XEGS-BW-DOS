"""Host-side verification and staging acknowledgement tests, no hardware."""
import pathlib,sys,tempfile,unittest
from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"tools"))
from pc_hd_write import verify_files,stage_files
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
        for d in (1,2,3,8):
            with self.assertRaises(PermissionError):stage_files(None,d,[],[])
    def test_capability_guard(self):
        with patch("pc_hd_write.request",return_value=b"HD READONLY"):
            with self.assertRaises(PermissionError):stage_files(None,4,[],[])
if __name__=="__main__":unittest.main()
