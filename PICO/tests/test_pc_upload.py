"""Host-side CLI unit tests; no serial device required."""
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
        if cmd=="INFO":return b"FW 0.4.8\n"
        return b"OK\n"

def package(v=(0,4,9)):
    body=(b"ATARISIO-RP23"+bytes(v)).ljust(4096,b"\xff")
    return b"ATUP2350"+bytes(v)+b"\x01"+struct.pack("<I",len(body))+hashlib.sha256(body).digest()+body

class TestUpload(unittest.TestCase):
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
            self.assertTrue(port.commands[2].startswith("PUTR UPDATE ATARISIO.UPD "))
            self.assertEqual(port.commands[-1],"ABORT")
    def test_bad_name(self):
        with self.assertRaises(ValueError):pc.upload(Port(),"missing","../BAD")
if __name__=="__main__":unittest.main()
