"""Mock transport regression; physical timeout/cancellation tested separately."""
import pathlib,sys,unittest
from unittest.mock import patch
from contextlib import contextmanager
from types import SimpleNamespace
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"tools"))
import pc_recovery_test as r
class Tests(unittest.TestCase):
    def test_partial_never_end(self):
        with patch.object(r,"exchange") as x:
            r.partial(None,b"a"*672)
        self.assertEqual(len(x.call_args_list),2)
        self.assertTrue(x.call_args_list[0].args[1].startswith("PUT HDPATCH HDWRITE.PND 672 "))
        self.assertEqual(x.call_args_list[1].args[1],"DATA 0 "+"61"*128)
    def test_pending_rejected(self):
        with patch.object(r,"exchange",return_value=b"HD PENDING") as x,patch.object(r,"sync_status") as s:
            with self.assertRaises(RuntimeError):r.ready(None)
            x.assert_called_once_with(None,"HDSTATUS",None)
            s.assert_not_called()
    def test_requires_resident(self):
        with patch.object(r,"exchange",return_value=b"HD IDLE"),patch.object(r,"sync_status",return_value=b"SYNC OFF"):
            with self.assertRaises(RuntimeError):r.ready(None)
    def test_trials(self):
        class Vol:
            ss=256;sectors=64
            def sector(self,n):return bytes(128 if n==1 else 256)
            def resolve(self,p):return []
        class Writer:
            def __init__(self,v):self.v=v
            def add(self,*a):pass
            def delta(self):
                old=self.v.sector(1);new=bytearray(old);new[38]=1
                return {1:(old,bytes(new))}
        @contextmanager
        def volume(*a,**kw):yield Vol()
        commands=[]
        def ex(port,cmd,expected=b"OK"):
            commands.append(cmd)
            return b"HD APPLIED" if cmd=="HDSTATUS" else expected
        with patch.object(r,"volume",volume),patch.object(r,"Writer",Writer),patch.object(r,"exchange",ex),patch.object(r,"sync_status",return_value=b"SYNC READY"):
            r.run(None,lambda x:None,lambda n:self.assertEqual(n,12))
        self.assertEqual(sum(x.startswith("PUT ") for x in commands),3)
        self.assertEqual(commands.count("ABORT"),2)
        self.assertNotIn("END",commands)
        self.assertNotIn("HDINSTALL",commands)
    def test_sector_change_fails(self):
        class Vol:
            ss=256;sectors=64
            def __init__(self,changed):self.changed=changed
            def resolve(self,p):return []
            def sector(self,n):
                b=bytearray(128 if n==1 else 256);b[38]=int(self.changed);return bytes(b)
        class Writer:
            def __init__(self,v):self.v=v
            def add(self,*a):pass
            def delta(self):
                old=self.v.sector(1);new=bytearray(old);new[38]=1
                return {1:(old,bytes(new))}
        @contextmanager
        def volume(*a,**kw):yield Vol(not kw.get("handoff"))
        with patch.object(r,"volume",volume),patch.object(r,"Writer",Writer),patch.object(r,"ready"),patch.object(r,"exchange"):
            with self.assertRaisesRegex(RuntimeError,"changed unexpectedly"):
                r.trial(None,"abort",b"HD APPLIED",lambda x:None)
if __name__=="__main__":unittest.main()
