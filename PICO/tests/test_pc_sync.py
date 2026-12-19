import pathlib,sys,unittest,struct
from unittest.mock import patch
root=pathlib.Path(__file__).resolve().parents[1]
sys.path[:0]=[str(root/"tools")]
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
        from build_atari_suite import xex
        xex(data)
    def test_foreground_client(self):
        try:from py65.devices.mpu6502 import MPU
        except ImportError:self.skipTest("Install py65 to exercise Atari client")
        for wireless in (False,True):
            cpu=MPU(pc=0x4000)
            m=cpu.memory
            from pico_ui import codes
            data=build()[2:]
            while data:
                start,end=struct.unpack('<HH',data[:4])
                m[start:end+1]=data[4:5+end-start]
                data=data[5+end-start:]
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
                        if op==1:
                            self.assertIn(codes('192.168.1.42'),bytes(m[0x8000:0x83c0]))
                            if wireless:m[0x2fc]=0x2e
                            else:m[0xd01f]=5
                    else:
                        self.assertEqual(cmd,0x71)
                        self.assertIn(m[0x30b],(0x58,0x59))
                        m[buf:buf+48]=b'WF1'+bytes([1,1,6,0,0])+codes('IP      192.168.1.42'.ljust(40))
                        if op==5:self.assertEqual(state,0)
                        if op==7:self.assertEqual(state,1)
                        if op==0:m[0xd01f]=5
                    m[0x303]=1
                cpu.step()
            self.assertEqual(cpu.pc,0x2000)
            self.assertEqual(state,0)
            self.assertEqual([op for cmd,op in ops if cmd==0x71],[5,1,7,0,2] if wireless else [5,1,2])
            self.assertEqual([op for cmd,op in ops if cmd==0x68],[1,0,0,0,2] if wireless else [1,0,2])

    def test_escape(self):
        from py65.devices.mpu6502 import MPU
        for case in ('missing','dhcp','lost_wifi','arm_refused','lost_arm','lost_cancel',
                     'ready','lost_poll','busy','install','recovery','dhcp_then_online'):
            with self.subTest(case=case):
                cpu=MPU(pc=0x4000)
                m=cpu.memory
                data=build()[2:]
                while data:
                    start,end=struct.unpack('<HH',data[:4])
                    m[start:end+1]=data[4:5+end-start]
                    data=data[5+end-start:]
                m[0x230:0x232]=[64,156]
                m[0x22f]=34
                m[0xd01f]=7
                m[0xe459]=0x60
                cpu.stPushWord(0x1fff)
                state=0
                ops=[]
                for step in range(60000):
                    if cpu.pc in (0x2000,0xe477):break
                    if step%10==0:m[20]=(m[20]+1)&255
                    if cpu.pc==0xe459:
                        cmd,op=m[0x302],m[0x30a]
                        buf=m[0x304]+256*m[0x305]
                        ops.append((cmd,op))
                        m[0x303]=1
                        if cmd==0x71:
                            online=case not in ('dhcp','lost_wifi','dhcp_then_online') or (case=='dhcp_then_online' and op==0)
                            m[buf:buf+48]=b'WF1'+bytes([online,0,6,0,0])+bytes(40)
                            if case=='missing' or (case=='lost_wifi' and op==0):
                                m[0x303]=138
                                m[0x2fc]=28
                            if case=='dhcp' and op==0:m[0x2fc]=28
                        else:
                            self.assertEqual(cmd,0x68)
                            if op==1:
                                if case=='dhcp_then_online':self.assertIn((113,0),ops)
                                if case!='arm_refused':state=1
                                if case in ('arm_refused','lost_arm'):m[0x303]=138
                            if op==0:
                                m[0x2fc]=28
                                if case=='lost_poll':m[0x303]=138
                                if case=='install':state=3
                                if case=='recovery':state=6
                            if op==2:
                                self.assertEqual(state,1)
                                if case=='busy':m[0x303]=139
                                else:state=0
                                if case=='lost_cancel':m[0x303]=138
                            m[buf:buf+6]=b'SYN!'+bytes([1,state])
                    cpu.step()
                if case in ('busy','install','recovery'):
                    self.assertNotIn(cpu.pc,(0x2000,0xe477))
                    if case!='busy':self.assertNotIn((104,2),ops)
                else:
                    self.assertEqual((cpu.pc,state),(0x2000,0))
                    self.assertEqual(m[0x230:0x232],[64,156])
                    self.assertEqual((m[0x22f],m[0x2fc]),(34,255))
                    self.assertEqual(ops[-1],(113,2))
                if case in ('missing','dhcp','lost_wifi'):
                    self.assertFalse(any(cmd==104 for cmd,_ in ops))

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
