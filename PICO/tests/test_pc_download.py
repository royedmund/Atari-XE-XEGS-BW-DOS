import pathlib,sys,tempfile,unittest,zlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"tools"))
from pc_download import listing,download,sd_area,require_sd_area
class Port:
    def __init__(self,data=b"",bad=False):self.data=data;self.bad=bad;self.cmd="";self.commands=[]
    def write(self,d):self.cmd=d.decode().strip();self.commands.append(self.cmd)
    def readline(self):
        c=self.cmd
        if c=="SDCAPS":return b"SD TRANSFER MIDI\n"
        if c=="LIST MIDI 0":return b"FILE PTDEMO.MID 186\n"
        if c=="LIST MIDI 1":return b"EOF\n"
        if c=="LIST 0":return b"FILE TEST.XEX 129\n"
        if c=="LIST 1":return b"EOF\n"
        if c.startswith("GET "):return f"SIZE {len(self.data)}\n".encode()
        if c.startswith("READ "):
            i=int(c.split()[1]);return b"DATA "+self.data[i:i+128].hex().encode()+b"\n"
        if c=="CLOSE":return f"CRC {(zlib.crc32(self.data)^int(self.bad)):08X}\n".encode()
        return b"OK\n"
class Tests(unittest.TestCase):
    def test_list(self):self.assertEqual(listing(Port()),[("TEST.XEX",129)])
    def test_midi_area(self):
        self.assertEqual(sd_area("SD MIDI"),"MIDI")
        self.assertEqual(sd_area("SD TRANSFER"),"TRANSFER")
        self.assertIsNone(sd_area("D2"))
        p=Port(b"MThd"+bytes(182));require_sd_area(p,"MIDI")
        self.assertEqual(listing(p,"MIDI"),[("PTDEMO.MID",186)])
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(download(p,"PTDEMO.MID",d,area="MIDI").read_bytes(),p.data)
            self.assertIn("GET MIDI PTDEMO.MID",p.commands)
            with self.assertRaises(ValueError):download(p,"TEST.XEX",d,area="MIDI")
            with self.assertRaises(ValueError):listing(p,"../UPDATE")
            self.assertNotIn("GET PTDEMO.MID",p.commands)
        class OldPort(Port):
            def readline(self):return b"ERR CMD\n" if self.cmd=="SDCAPS" else super().readline()
        q=OldPort()
        with self.assertRaisesRegex(RuntimeError,"0.5.10"):require_sd_area(q,"MIDI")
        self.assertEqual(q.commands,["SDCAPS"])
        require_sd_area(q,"TRANSFER")
        self.assertEqual(listing(q),[("TEST.XEX",129)])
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
