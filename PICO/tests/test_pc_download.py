import pathlib,sys,tempfile,unittest,zlib,struct,hashlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"tools"))
from pc_download import listing,download,sd_area,require_sd_area,transfer_sd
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
    def test_update_gui_route(self):
        self.assertEqual(sd_area("SD UPDATE"),"UPDATE")
        self.assertIsNone(sd_area("D4"))
        class UpdatePort(Port):
            def readline(self):
                if self.cmd=="PING":return b"PICO-PC 2"
                if self.cmd=="SYNCSTATUS":return b"SYNC READY"
                if self.cmd=="INFO":return b"FW 0.6.0"
                return b"OK"
        def pkg(v,marker=b"ATARISIO-W235"):
            body=(marker+bytes(v)).ljust(4096,b"\xff")
            return b"ATUP2350"+bytes(v)+b"\x01"+struct.pack("<I",len(body))+hashlib.sha256(body).digest()+body
        with tempfile.TemporaryDirectory() as d:
            path=pathlib.Path(d)/"ATARISIO.UPD";path.write_bytes(pkg((0,6,1)))
            p=UpdatePort()
            self.assertEqual(transfer_sd(p,[],None,d,False,"UPDATE"),[])
            self.assertEqual(p.commands,[])
            for over in (False,True):
                p=UpdatePort()
                self.assertEqual(transfer_sd(p,[path.name],"up",d,over,"UPDATE"),[(path.name,"Uploaded")])
                self.assertTrue(p.commands[3].startswith(("PUTR" if over else "PUT")+" UPDATE ATARISIO.UPD "))
                self.assertEqual(p.commands[-1],"END")
                self.assertFalse(any(c.startswith(("LIST","GET","HDINSTALL","REBOOT")) for c in p.commands))
                self.assertEqual(b"".join(bytes.fromhex(c.split()[2]) for c in p.commands if c.startswith("DATA ")),path.read_bytes())
            for names,direction in ((["BAD.UPD"],"up"),([path.name,path.name],"up"),([path.name],"down")):
                p=UpdatePort()
                with self.assertRaises(ValueError):transfer_sd(p,names,direction,d,False,"UPDATE")
                self.assertEqual(p.commands,[])
            # A valid checksum must not let a non-W package reach PUT.
            path.write_bytes(pkg((0,6,1),b"ATARISIO-RP23"))
            p=UpdatePort()
            with self.assertRaisesRegex(ValueError,"project/version marker"):
                transfer_sd(p,[path.name],"up",d,True,"UPDATE")
            self.assertEqual(p.commands,["PING","INFO"])
            path.write_bytes(pkg((0,6,0)))
            p=UpdatePort()
            with self.assertRaisesRegex(ValueError,"version"):transfer_sd(p,[path.name],"up",d,True,"UPDATE")
            self.assertEqual(p.commands,["PING","INFO"])
            path.write_bytes(b"bad")
            p=UpdatePort()
            with self.assertRaises(ValueError):transfer_sd(p,[path.name],"up",d,True,"UPDATE")
            self.assertEqual(p.commands,["PING","INFO"])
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
