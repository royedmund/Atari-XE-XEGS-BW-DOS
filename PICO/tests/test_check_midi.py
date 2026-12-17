import pathlib,sys,unittest,struct
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"tools"))
from check_midi import check
def smf(track=b"\0\xff\x2f\0",fmt=0,n=1,div=96):
    return b"MThd"+struct.pack(">IHHH",6,fmt,n,div)+b"MTrk"+struct.pack(">I",len(track))+track
class Test(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(check(smf())[0],0)
        self.assertEqual(check(smf(bytes([0,0x90,60,90,96,0x80,60,0,0,0xff,0x2f,0])))[0],0)
    def test_sysex(self):
        gm=bytes([0,0xf0,5,0x7e,0x7f,9,1,0xf7])
        yam=bytes([0,0xf0,5,0x43,0x73,0x11,0x50,0xf7])
        eot=b"\0\xff\x2f\0"
        data=smf(gm+yam+eot)
        self.assertEqual(check(data)[0],0)
        self.assertIn("1 forwarded, 1 skipped",check(data)[1])
        self.assertEqual(check(data,True)[0],3)
        split=bytes([0,0xf0,2,0x7e,0x7f,96,0xf7,3,9,1,0xf7])+eot
        self.assertIn("0 forwarded, 2 skipped",check(smf(split))[1])
        self.assertEqual(check(smf(gm[:-1]+eot))[0],3)
    def test_axiom(self):
        gm=bytes([0,0xf0,5,0x7e,0x7f,9,1,0xf7])
        unknown=bytes([48,0xf0,5,0,0x21,0x55,1,0xf7])
        voice=bytes([0,0x90,60,90])
        eot=b"\0\xff\x2f\0"
        data=smf(voice+gm+unknown+eot)
        self.assertIn("0 forwarded, 2 skipped",check(data,axiom=True)[1])
        self.assertEqual(check(data,axiom=True)[0],0)
        self.assertIn("at least one",check(smf(gm+eot),axiom=True)[1])
        self.assertEqual(check(smf(voice*4096+eot),axiom=True)[0],0)
        self.assertIn("4096",check(smf(voice*4097+eot),axiom=True)[1])
        long=smf(voice+bytes([0x88,0x9a,0,0xff,0x2f,0]))
        self.assertEqual(check(long)[0],0)
        self.assertIn("10-minute",check(long,axiom=True)[1])
    def test_reasons(self):
        for data,reason in [
            (smf(fmt=3),"format 3"),(smf(div=0x8001),"SMPTE"),
            (smf(n=129),"track count"),(smf(b"\0\xf0\x02\x90\xf7\0\xff\x2f\0"),"SysEx"),
            (smf()+b"X","Trailing"),(smf()[:-1],"length"),(smf(b"\0\x01"),"running status"),
            (smf(b"\0\xff\x2f\0\0"),"end-of-track"),

        ]:
            code,msg=check(data);self.assertEqual(code,3,msg);self.assertIn(reason,msg)
        self.assertEqual(check(b"")[0],2)
        self.assertEqual(check(bytes(65537))[0],3)
        self.assertEqual(check(bytes(65537),axiom=True)[0],2)
    def test_stream(self):
        eot=b"\0\xff\x2f\0"
        self.assertEqual(check(smf(b"\0\x90\x3c\x40"*20000+eot))[0],0)
        self.assertEqual(check(smf(fmt=1,n=128)+smf()[14:]*127)[0],0)
        self.assertIn("1.0 s",check(smf(b"\x60\xff\x2f\0",fmt=2,n=2)+smf(b"\x60\xff\x2f\0")[14:])[1])
        self.assertIn("1.0 s",check(smf(b"\x19\xff\x2f\0",div=0xe701))[1])
        self.assertEqual(check(smf(b"\xff\xff\x7f\xff\x2f\0"))[0],0)
if __name__=="__main__":unittest.main()
