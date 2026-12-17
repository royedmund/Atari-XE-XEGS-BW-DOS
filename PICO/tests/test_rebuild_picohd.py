"""Full-size synthetic PICOHD1 fixture, not a redistributed DOS image."""
import pathlib,sys,tempfile,unittest,struct
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"tools"))
from rebuild_picohd import *
from bwdos_write import putle
FAKE=b"\xff\xff\x00\x40\x00\x40\x60\xe0\x02\xe1\x02\x00\x40"
def fixture(i,dirs=()):
    raw=bytearray(SIZE);raw[:2]=b"\x96\x02";paras=(SIZE-16)//16
    struct.pack_into("<HHH",raw,2,paras&65535,256,paras>>16);raw[15]=int(i==0)
    b=bytearray(128);b[7]=0x80;putle(b,9,36);putle(b,11,N);b[15]=32;putle(b,16,4)
    b[22:30]=LABELS[i].encode().ljust(8,b" ");b[32]=0x20
    bitmap=bytearray(b"\xff"*8192)
    owned=set(range(38))
    def write(n,data):raw[offset(n):offset(n)+len(data)]=data
    def directory(m,d,parent,name,children):
        mp=bytearray(256);putle(mp,4,d);write(m,mp)
        buf=bytearray(256);buf[0]=40;putle(buf,1,parent);putle(buf,3,23*(1+len(children)),3)
        buf[6:17]=Writer.pack(name)
        for k,(nm,ptr) in enumerate(children,1):
            o=k*23;buf[o]=40;putle(buf,o+1,ptr);buf[o+6:o+17]=Writer.pack(nm)
        write(d,buf)
    children=[]
    for j,name in enumerate(dirs):
        m=38+2*j;owned.update((m,m+1));children.append((name,m))
        directory(m,m+1,36,name,[])
    directory(36,37,0,"ROOT",children)
    for n in owned:bitmap[n//8]&=255^(128>>(n%8))
    putle(b,13,N-(len(owned)-1));write(1,b)
    raw[offset(4):offset(36)]=bitmap
    return bytes(raw)

class Tests(unittest.TestCase):
    def test_full_rebuild(self):
        original=[fixture(0,("DOS","MAN")),fixture(1,("TOOLS",)),fixture(2),fixture(3)]
        for i,folder,name,data in [(0,[],"STARTUP.BAT",b"MAN HELP\x9b"),
                                  (0,["DOS"],"DOSDRIVE.COM",FAKE),
                                  (1,[],"MIDIPICO.XEX",FAKE),
                                  (1,["TOOLS"],"EXTRA.XEX",FAKE),
                                  (1,["TOOLS"],"JUKEBOX.XEX",FAKE),
                                  (2,[],"KEEP.TXT",b"D3 original data"),
                                  (3,[],"WORK.BAS",b"D4 original data")]:
            w=Writer(volume(original[i],i));w.add(folder,name,data)
            original[i]=apply(original[i],w,i)
        before=pack(original)
        with tempfile.TemporaryDirectory() as td:
            tools=pathlib.Path(td)
            for name in REBUILT:(tools/name).write_bytes(FAKE[:-2]+b"\x01\x40")
            extra=tools/"extras";extra.mkdir()
            (extra/"EXTRA.XEX").write_bytes(FAKE[:-2]+b"\x02\x40")
            (extra/"Long-Filename.XEX").write_bytes(FAKE)
            (extra/"BAD.XEX").write_bytes(b"not an XEX")
            (extra/"JUKEBOX.XEX").write_bytes(b"stale invalid copy")
            output,parts,info=consolidate(before,tools,[extra])
            self.assertEqual({pathlib.Path(e["file"]).name for e in info["skipped_extra_tools"]},{"Long-Filename.XEX","BAD.XEX"})
            self.assertEqual(contents(volume(parts[1],1),["TOOLS"])["EXTRA.XEX"],(extra/"EXTRA.XEX").read_bytes())
            with self.assertRaisesRegex(ValueError,"Long-Filename.XEX"):consolidate(before,tools,[extra/"Long-Filename.XEX"])
            with self.assertRaisesRegex(ValueError,"BAD.XEX"):consolidate(before,tools,[extra/"BAD.XEX"])
            self.assertEqual(len(output),67107216)
            self.assertEqual(parts[2:],original[2:])
            self.assertEqual(split(before),original)
            self.assertEqual(split(output),parts)
            self.assertEqual(contents(volume(parts[0],0),[])["STARTUP.BAT"],b"MAN HELP\x9b"+MARK+STARTUP)
            self.assertEqual(startup(b"MAN HELP\x9b"+MARK+STARTUP),b"MAN HELP\x9b"+MARK+STARTUP)
            self.assertEqual(contents(volume(parts[1],1),["TOOLS"])["MIDIPICO.XEX"],FAKE)
            self.assertEqual(contents(volume(parts[1],1),["TOOLS"])["JUKEBOX.XEX"],(tools/"JUKEBOX.XEX").read_bytes())
            self.assertEqual(set(info["tools"]),set(REBUILT)|set(MANDATORY)|{"EXTRA.XEX"})
            self.assertTrue(parts[0][15]&1)
            self.assertEqual(parts[0][144:400],original[0][144:400])
        with self.assertRaises(ValueError):split(before[:-1])
        bad=bytearray(before);bad[24]=0
        with self.assertRaises(ValueError):split(bytes(bad))
    def test_bad_startup_and_xex(self):
        with self.assertRaises(ValueError):startup(b"MAN HELP\r\n")
        with self.assertRaises(ValueError):xex(b"not executable")
if __name__=="__main__":unittest.main()
