"""Host protocol and snapshot guards; no physical SD access."""
import pathlib,sys,tempfile,unittest,json,hashlib
from unittest.mock import patch
from contextlib import contextmanager
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"tools"))
import pc_rollback_test as r

class Tests(unittest.TestCase):
    def test_armed_requires_both_statuses(self):
        with patch.object(r,"sync_status",return_value=b"SYNC TEST_ARMED"),patch.object(r,"exchange") as x:
            r.wait_armed(None)
            x.assert_called_once_with(None,"HDSTATUS",b"HD TEST_ARMED")
    def test_unexpected_state_fails(self):
        with patch.object(r,"sync_status",return_value=b"SYNC INSTALLED"):
            with self.assertRaises(RuntimeError):r.wait_armed(None)
    def test_snapshot_exclusive(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)/"snap.json"
            r.exclusive_write(p,b"one")
            with self.assertRaises(FileExistsError):r.exclusive_write(p,b"two")
            self.assertEqual(p.read_bytes(),b"one")
    def test_marker_required(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)/"snap.json";p.write_bytes(b"{}")
            with patch.object(r,"probe") as x:
                with self.assertRaises(FileNotFoundError):r.verify(None,p)
                x.assert_not_called()
    def test_verify_restored_and_detect_changed(self):
        class Vol:
            ss=256;sectors=64
            changed=False
            def sector(self,n):return bytes([int(self.changed)])*(128 if n==1 else 256)
            def resolve(self,p):return []
        v=Vol()
        @contextmanager
        def volume(*a,**kw):yield v
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)/"snap.json"
            s={"format":"PCROLL055","drive":4,"ss":256,"sectors":64,"probe":r.NAME,
               "before":{"1":"00"*128,"4":"00"*256}}
            data=json.dumps(s).encode();p.write_bytes(data)
            r.marker(p).write_text(hashlib.sha256(data).hexdigest())
            with patch.object(r,"probe"),patch.object(r,"exchange") as x,patch.object(r,"volume",volume),patch.object(r,"Writer"):
                r.verify(None,p)
                self.assertIn((None,"HDSTATUS",b"HD ROLLEDBACK"),[c.args for c in x.call_args_list])
                v.changed=True
                with self.assertRaisesRegex(RuntimeError,"Rollback differs"):r.verify(None,p)
if __name__=="__main__":unittest.main()
