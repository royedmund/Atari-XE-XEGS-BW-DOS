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
    def test_foreground_client(self):
        try:from py65.devices.mpu6502 import MPU
        except ImportError:self.skipTest("Install py65 to exercise Atari client")
        for wireless in (False,True):
            cpu=MPU(pc=0x4000)
            m=cpu.memory
            code=build()[6:-6]
            m[0x4000:0x4000+len(code)]=code
            m[0xd01f]=7
            state=0
            ops=[]
            m[0xe456]=m[0xe459]=0x60
            cpu.stPushWord(0x1fff)
            for step in range(50000):
                if cpu.pc==0x2000:break
                if step%10==0:m[20]=(m[20]+1)&255
                if cpu.pc==0xe459:
                    cmd,op=m[0x302],m[0x30a]
                    buf=m[0x304]+256*m[0x305]
                    ops.append((cmd,op))
                    if cmd==0x68:
                        if op==1:state=1
                        if op==2:state=0
                        m[buf:buf+6]=b"SYN!"+bytes([1,state])
                        if len(ops)==3:
                            if wireless:m[0x2fc]=0x2e
                            else:m[0xd01f]=5
                    else:
                        self.assertEqual(cmd,0x71)
                        self.assertIn(m[0x30b],(0x58,0x59))
                        m[buf:buf+3]=b"WF1"
                        if op==5:self.assertEqual(state,0)
                        if op==7:self.assertEqual(state,1)
                        if op==0:m[0xd01f]=5
                    m[0x303]=1
                cpu.step()
            self.assertEqual(cpu.pc,0x2000)
            self.assertEqual(state,0)
            self.assertEqual([op for cmd,op in ops if cmd==0x71],[5,1,7,0,2] if wireless else [])
            self.assertEqual([op for cmd,op in ops if cmd==0x68],[0,1,0,2,1,0,2] if wireless else [0,1,0,2])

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
