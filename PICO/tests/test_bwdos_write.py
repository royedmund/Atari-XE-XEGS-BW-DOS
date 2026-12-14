import pathlib,sys,unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"tools"))
from bwdos_check import load
from bwdos_read import Volume
from bwdos_write import Writer
class Tests(unittest.TestCase):
    def test_real_image(self):
        path=pathlib.Path(__file__).resolve().parents[2]/"DISKS/upstream/BW-DOS 1.5 Single Density B.atr"
        original,v,_=load(path)
        w=Writer(v);free=w.validate()
        w.add([],"TEST.XEX",bytes(range(256))*4)
        self.assertLess(w.validate(),free)
        v2=Volume(w.sector,v.sectors,v.ss)
        w2=Writer(v2)
        with self.assertRaises(FileExistsError):w2.add([],"TEST.XEX",b"x")
        w2=Writer(v2);w2.add([],"TEST.XEX",b"replacement",True)
        v3=Volume(w2.sector,v.sectors,v.ss)
        self.assertEqual(b"".join(v3.file(next(e for e in v3.resolve([]) if e.name=="TEST.XEX"))),b"replacement")
        self.assertEqual(path.read_bytes(),original)
    def test_no_space(self):
        path=pathlib.Path(__file__).resolve().parents[2]/"DISKS/upstream/BW-DOS 1.5 Single Density B.atr"
        original,v,_=load(path)
        with self.assertRaises(ValueError):Writer(v).add([],"BIG.BIN",bytes(65536))
        self.assertEqual(path.read_bytes(),original)
if __name__=="__main__":unittest.main()
