import pathlib,sys,unittest,struct
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"tools"))
from check_midi import check
def smf(track=b"\0\xff\x2f\0",fmt=0,n=1,div=96):
    return b"MThd"+struct.pack(">IHHH",6,fmt,n,div)+b"MTrk"+struct.pack(">I",len(track))+track
class Test(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(check(smf())[0],0)
        self.assertEqual(check(smf(bytes([0,0x90,60,90,96,0x80,60,0,0,0xff,0x2f,0])))[0],0)
    def test_reasons(self):
        for data,reason in [
            (smf(fmt=2),"format 2"),(smf(div=0x8001),"SMPTE"),
            (smf(n=33),"track count"),(smf(b"\0\xf0\x01\xf7\0\xff\x2f\0"),"SysEx"),
            (smf()+b"X","Trailing"),(smf()[:-1],"length"),(smf(b"\0\x01"),"running status"),
            (smf(b"\0\xff\x2f\0\0"),"end-of-track"),
            (smf(b"\xff\xff\x7f\xff\x2f\0"),"20-minute"),
        ]:
            code,msg=check(data);self.assertEqual(code,3,msg);self.assertIn(reason,msg)
        self.assertEqual(check(b"")[0],2)
        self.assertEqual(check(bytes(65537))[0],2)
if __name__=="__main__":unittest.main()
