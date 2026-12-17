"""Exercise the resident 6502 program and the authenticated install handshake."""
import hmac
from pathlib import Path
import socket
import struct
import sys
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from py65.devices.mpu6502 import MPU
from build_wifisync import build,SCREEN
from pico_ui import codes
from wifi_install import apply_image
from wifi_port import WifiPort

class Sync(unittest.TestCase):
    def test_resident(self):
        for outcome in ('cancel','install','recovery','lost_release'):
            cpu=MPU(pc=0x4000);m=cpu.memory
            data=build()[2:]
            while data:
                start,end=struct.unpack('<HH',data[:4])
                m[start:end+1]=data[4:5+end-start]
                data=data[5+end-start:]
            m[0x230:0x232]=[64,156];m[0x22f]=34
            m[0xe459]=96;m[0xd01f]=7
            cpu.stPushWord(0x1fff)
            state=0;ops=[];polls=0
            for step in range(100000):
                if cpu.pc in (0x2000,0xe477):break
                if step%10==0:m[20]=(m[20]+1)&255
                if cpu.pc==0xe459:
                    command,op=m[0x302],m[0x30a]
                    addr=m[0x304]+256*m[0x305]
                    m[0x303]=1
                    ops.append((command,op))
                    if command==0x68:
                        if op==1:state=1
                        if op==2:
                            self.assertEqual(state,1);state=0
                        if op==3:
                            self.assertIn(state,(4,5));state=5
                            if outcome=='lost_release' and ops.count((command,3))==1:m[0x303]=138
                        if op==0 and polls>=2 and outcome!='cancel':
                            state={1:3,3:6 if outcome=='recovery' else 4}.get(state,state)
                        m[addr:addr+6]=b'SYN!'+bytes((1,state))
                    else:
                        self.assertEqual(command,0x71)
                        if op==7:self.assertEqual(state,1)
                        row=6 if polls==0 else 13
                        if op==0:
                            self.assertEqual(m[0x30b],89-polls%2)
                            polls+=1
                            if polls==2 and outcome=='cancel':m[0xd01f]=5
                        line='IP      192.168.1.10' if row==6 else 'FILE MANAGER   ACTIVE'
                        m[addr:addr+48]=b'WF1'+bytes([1,0,row,0,0])+codes(line.ljust(40))
                cpu.step()
            self.assertIn(codes('192.168.1.10'),bytes(m[SCREEN:SCREEN+960]))
            self.assertEqual(ops[:4],[(113,5),(113,1),(104,1),(113,7)])
            self.assertEqual(ops[-1],(113,2))
            if outcome=='cancel':
                self.assertEqual((cpu.pc,state),(0x2000,0))
                self.assertEqual(m[0x230:0x232],[64,156])
            elif outcome=='recovery':
                self.assertNotIn(cpu.pc,(0xe477,0x2000));self.assertEqual(state,6)
            else:self.assertEqual((cpu.pc,state),(0xe477,5))

    def test_authenticated_install(self):
        nonce=b'0123456789abcdef'*2;key='ac'*32
        for change in (False,True):
            commands=[('SYNCSTATUS','SYNC READY')]
            if change:
                commands += [('SYNCSTATUS','SYNC READY'),('HDINSTALL','OK'),
                             ('SYNCSTATUS','SYNC INSTALLED'),('SYNCSTATUS','SYNC REBOOT_ACK')]
            a,b=socket.socketpair();a.settimeout(2);b.settimeout(2)
            with b,b.makefile('rb') as stream,patch('socket.create_connection',return_value=a),patch.object(socket.socket,'setsockopt'):
                b.sendall(b'WF1 '+nonce+b'\n')
                def line(i,side,data):
                    body=data.encode()
                    mac=hmac.digest(key.encode(),nonce+b':'+side+b':%08x:'%i+body,'sha256').hex().encode()
                    return mac+b' '+body+b'\n'
                for i,(_,r) in enumerate(commands):b.sendall(line(i,b'R',r))
                with WifiPort('192.168.1.10',key) as port,patch('wifi_install.stage_files',return_value=change),patch('pc_sync.time.sleep'):
                    self.assertEqual(apply_image(port,2,[],[],False,None,print),change)
                    self.assertEqual(port.timeout,2)
                for i,(q,_) in enumerate(commands):self.assertEqual(stream.readline(),line(i,b'Q',q))
                self.assertEqual(stream.readline(),b'')

    def test_guard(self):
        with patch('wifi_install.status',return_value=b'SYNC STALE'),patch('wifi_install.stage_files') as stage:
            for d in (1,2,8):
                with self.assertRaises(PermissionError if d!=2 else RuntimeError):
                    apply_image(None,d,[],[],False,None,print)
            stage.assert_not_called()

if __name__=='__main__':unittest.main()
