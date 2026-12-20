"""Host-side CLI unit tests; no hardware required."""
import importlib.util
import pathlib
import tempfile
import unittest
import zlib
import hashlib
import struct
from unittest.mock import patch
spec=importlib.util.spec_from_file_location("pc_upload",pathlib.Path(__file__).resolve().parents[1]/"tools"/"pc_upload.py")
pc=importlib.util.module_from_spec(spec)
spec.loader.exec_module(pc)

class Port:
    def __init__(self,fail=None):
        self.commands=[]
        self.fail=fail
    def write(self,data):
        self.commands.append(data.decode().strip())
    def readline(self):
        cmd=self.commands[-1]
        if cmd==self.fail:return b"ERR TEST\n"
        if cmd=="PING":return b"PICO-PC 2\n"
        if cmd=="SYNCSTATUS":return b"SYNC READY"
        if cmd=="INFO":return b"FW 0.4.8\n"
        return b"OK\n"

def package(v=(0,4,9)):
    body=(b"ATARISIO-W235"+bytes(v)).ljust(4096,b"\xff")
    return b"ATUP2350"+bytes(v)+b"\x01"+struct.pack("<I",len(body))+hashlib.sha256(body).digest()+body

class TestUpload(unittest.TestCase):
    def test_ping_frame_recovery(self):
        port=Port()
        with patch.object(port,"readline",side_effect=[b"ERR FRAME\n",b"PICO-PC 2\n"]),patch.object(pc.time,"sleep") as sleep:
            self.assertEqual(pc.exchange(port,"PING",b"PICO-PC 2"),b"PICO-PC 2")
            self.assertEqual(port.commands,["PING","PING"])
            sleep.assert_called_once_with(0.05)
    def test_ping_frame_retry_bounded(self):
        port=Port()
        with patch.object(port,"readline",return_value=b"ERR FRAME\n"),patch.object(pc.time,"sleep"):
            with self.assertRaisesRegex(RuntimeError,"PING: ERR FRAME"):
                pc.exchange(port,"PING",b"PICO-PC 2")
            self.assertEqual(port.commands,["PING"]*3)
    def test_no_retry_for_other_errors_or_commands(self):
        for command,expected,reply in (
            ("PING",b"PICO-PC 2",b""),("PING",b"PICO-PC 2",b"ERR BUSY\n"),
            ("PUT TRANSFER TEST.XEX 0 00000000",b"OK",b"ERR FRAME\n"),
            ("DATA 0 00",b"OK",b"ERR FRAME\n"),("END",b"OK",b"ERR FRAME\n"),
            ("HDINSTALL",b"OK",b"ERR FRAME\n")):
            port=Port()
            with patch.object(port,"readline",return_value=reply),patch.object(pc.time,"sleep") as sleep:
                with self.assertRaises(RuntimeError):pc.exchange(port,command,expected)
                self.assertEqual(port.commands,[command])
                sleep.assert_not_called()
    def test_boundaries(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=pathlib.Path(tmp)/"TEST.XEX"
            for n in [0,1,127,128,129,257]:
                d=bytes(i%256 for i in range(n))
                p.write_bytes(d);port=Port()
                pc.upload(port,p,p.name,overwrite=True)
                self.assertEqual(port.commands[1],f"PUTR TRANSFER TEST.XEX {n} {zlib.crc32(d):08X}")
                self.assertEqual(b"".join(bytes.fromhex(c.split()[2]) for c in port.commands if c.startswith("DATA ")),d)
                self.assertEqual(port.commands[-1],"END")
    def test_package(self):
        self.assertEqual(pc.check_package(package(),(0,4,8)),(0,4,9))
        for data in [package((0,4,8)),package()[:-1],package()[:-1]+b"X",b"bad"]:
            with self.assertRaises(ValueError):pc.check_package(data,(0,4,8))
    def test_update_and_abort(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=pathlib.Path(tmp)/"ATARISIO.UPD";p.write_bytes(package())
            port=Port("END")
            with self.assertRaises(RuntimeError):pc.upload(port,p,p.name,"UPDATE",True)
            self.assertTrue(port.commands[3].startswith("PUTR UPDATE ATARISIO.UPD "))
            self.assertEqual(port.commands[-1],"ABORT")
    def test_update_requires_live_atari(self):
        class LeasePort(Port):
            def readline(self):
                if self.commands[-1]=="SYNCSTATUS":return next(self.states)
                return super().readline()
        with tempfile.TemporaryDirectory() as tmp:
            p=pathlib.Path(tmp)/"ATARISIO.UPD";p.write_bytes(package())
            for reply in (b"",b"ERR CMD",b"SYNC OFF",b"SYNC STALE",b"SYNC REQUESTED"):
                port=LeasePort();port.states=iter([reply])
                with self.assertRaisesRegex(RuntimeError,"PCSYNC"):pc.upload(port,p,p.name,"UPDATE")
                self.assertEqual(port.commands,["PING","INFO","SYNCSTATUS"])
            for clock in (0,2):
                port=LeasePort();port.states=iter([b"SYNC READY",b"SYNC STALE"])
                with patch.object(pc.time,"monotonic",side_effect=[0]+[clock]*40):
                    with self.assertRaisesRegex(RuntimeError,"PCSYNC"):pc.upload(port,p,p.name,"UPDATE",True)
                self.assertEqual(port.commands[-2:],["SYNCSTATUS","ABORT"])
                self.assertNotIn("END",port.commands)
                self.assertEqual(any(c.startswith("DATA ") for c in port.commands),clock==0)
    def test_stage_errors(self):
        for prefix in ("PUT","PUTR"):
            for reply,hint in [(b"ERR STAGE","SERPART.TMP"),(b"ERR STAGE FATFS 7 0:/UPDATE/SERPART.TMP","free space"),
                               (b"ERR STAGE FATFS 8 0:/UPDATE/UPD00003.TMP","occupied")]:
                port=Port()
                with patch.object(port,"readline",return_value=reply):
                    with self.assertRaisesRegex(RuntimeError,hint):
                        pc.exchange(port,prefix+" UPDATE ATARISIO.UPD 4144 00000000")
                self.assertEqual(len(port.commands),1)
        for area in ("HDPATCH","MIDI","TRANSFER"):
            with patch.object(Port,"readline",return_value=b"ERR STAGE"):
                with self.assertRaisesRegex(RuntimeError,"^PUT: ERR STAGE$"):
                    pc.exchange(Port(),"PUT "+area+" TEST.COM 1 00000000")
    def test_bad_name(self):
        with self.assertRaises(ValueError):pc.upload(Port(),"missing","../BAD")
if __name__=="__main__":unittest.main()
