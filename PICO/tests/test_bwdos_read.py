import pathlib,sys,unittest,struct
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"tools"))
from bwdos_read import Volume
def entry(flags,ptr,size,name):
    base,_,ext=name.partition(".")
    return bytes([flags])+struct.pack("<H",ptr)+size.to_bytes(3,"little")+base.encode().ljust(8,b" ")+ext.encode().ljust(3,b" ")+bytes(6)
class Tests(unittest.TestCase):
    def test_synthetic(self):
        for ss in (128,256):
            boot=bytearray(128);struct.pack_into("<HHH",boot,9,4,20,10);boot[31]=ss&255;boot[32]=0x20
            def sm(*nums):return (bytes(4)+struct.pack("<"+"H"*len(nums),*nums)).ljust(ss,b"\0")
            root=(entry(0,0,69,"MAIN")+entry(40,6,23,"TOOLS")+entry(8,8,ss+1,"TEST.XEX")).ljust(ss,b"\0")
            sub=(entry(0,4,46,"TOOLS")+entry(8,10,1,"ONE.BIN")).ljust(ss,b"\0")
            sectors={1:bytes(boot),4:sm(5),5:root,6:sm(7),7:sub,8:sm(9,11),9:b"A"*ss,11:b"B"*ss,10:sm(12),12:b"C"*ss}
            v=Volume(sectors.__getitem__,20,ss)
            self.assertEqual([e.name for e in v.resolve([])],["TOOLS","TEST.XEX"])
            self.assertEqual(b"".join(v.file(v.resolve([])[1])),b"A"*ss+b"B")
            self.assertEqual(b"".join(v.file(v.resolve(["TOOLS"])[0])),b"C")
            sectors[8]=sm(9,9);v=Volume(sectors.__getitem__,20,ss)
            with self.assertRaises(ValueError):b"".join(v.file(v.resolve([])[1]))
    def test_upstream(self):
        # Real tracked BW-DOS distribution, not just fabricated fixtures.
        root=pathlib.Path(__file__).resolve().parents[2]/"DISKS"/"upstream"
        for p in (root/"BW-DOS 1.5 Single Density A.atr",root/"BW-DOS 1.5 Single Density B.atr"):
            b=p.read_bytes();self.assertEqual(b[:2],b"\x96\x02")
            v=Volume(lambda n:b[16+(n-1)*128:16+n*128],(len(b)-16)//128,128)
            entries=v.resolve([]);self.assertTrue(entries)
            for e in entries:
                if not e.directory:self.assertEqual(len(b"".join(v.file(e))),e.size)
if __name__=="__main__":unittest.main()
