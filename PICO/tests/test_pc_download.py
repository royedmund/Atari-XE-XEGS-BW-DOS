import pathlib,sys,tempfile,unittest,zlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"tools"))
from pc_download import listing,download
class Port:
    def __init__(self,data=b"",bad=False):self.data=data;self.bad=bad;self.cmd=""
    def write(self,d):self.cmd=d.decode().strip()
    def readline(self):
        c=self.cmd
        if c=="LIST 0":return b"FILE TEST.XEX 129\n"
        if c=="LIST 1":return b"EOF\n"
        if c.startswith("GET "):return f"SIZE {len(self.data)}\n".encode()
        if c.startswith("READ "):
            i=int(c.split()[1]);return b"DATA "+self.data[i:i+128].hex().encode()+b"\n"
        if c=="CLOSE":return f"CRC {(zlib.crc32(self.data)^int(self.bad)):08X}\n".encode()
        return b"OK\n"
class Tests(unittest.TestCase):
    def test_list(self):self.assertEqual(listing(Port()),[("TEST.XEX",129)])
    def test_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            for n in (0,1,127,128,129,257):
                data=bytes(i%256 for i in range(n))
                self.assertEqual(download(Port(data),"TEST.XEX",d,True).read_bytes(),data)
            with self.assertRaises(FileExistsError):download(Port(),"TEST.XEX",d)
            with self.assertRaises(RuntimeError):download(Port(b"bad",True),"TEST.XEX",d,True)
            self.assertEqual((pathlib.Path(d)/"TEST.XEX").stat().st_size,257)
            self.assertEqual(len(list(pathlib.Path(d).iterdir())),1)
if __name__=="__main__":unittest.main()
