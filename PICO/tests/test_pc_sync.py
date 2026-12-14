import pathlib,sys,unittest,struct
from unittest.mock import patch
root=pathlib.Path(__file__).resolve().parents[1]
sys.path[:0]=[str(root/"tools"),str(root/"atari/bwtools/pcserial")]
from pc_sync import install
from build_pcsync import build
class Port:
    timeout=5
class Tests(unittest.TestCase):
    def test_xex(self):
        data=build()
        self.assertEqual(data[:4],b"\xff\xff\x00\x40")
        self.assertEqual(data[-6:],b"\xe0\x02\xe1\x02\x00\x40")
        self.assertIn(b"\x4c\x77\xe4",data)
        self.assertEqual(len(data),struct.unpack_from("<H",data,4)[0]-0x4000+13)
    def test_install(self):
        p=Port()
        with patch("pc_sync.status",side_effect=[b"SYNC READY",b"SYNC REQUESTED",b"SYNC INSTALLED",b"SYNC REBOOT_ACK"]),patch("pc_sync.exchange") as ex,patch("pc_sync.time.sleep"):
            self.assertTrue(install(p))
            ex.assert_called_once_with(p,"HDINSTALL")
        self.assertEqual(p.timeout,5)
    def test_not_ready(self):
        with patch("pc_sync.status",return_value=b"SYNC OFF"),patch("pc_sync.exchange") as ex:
            with self.assertRaises(RuntimeError):install(Port())
            ex.assert_not_called()
    def test_failure(self):
        with patch("pc_sync.status",side_effect=[b"SYNC READY",b"SYNC RECOVERY"]),patch("pc_sync.exchange"):
            with self.assertRaises(RuntimeError):install(Port())
if __name__=="__main__":unittest.main()
