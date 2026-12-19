from pathlib import Path
import sys,struct,unittest,socket
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from py65.devices.mpu6502 import MPU
from build_wifi import APPS,build,CH,BUF,SCREEN,SHFLOK
from wifi_port import WifiPort
from package_wifi import package
from pc_upload import check_package

class Tests(unittest.TestCase):
    def test_apps(self):
        for app,op in APPS.items():
            # Managed sessions include D2 reads and a separate diagnostic exit screen.
            if app in ('WIFI','IPCONFIG','WIFICHK','SDCHECK'):continue
            cpu=MPU()
            m=cpu.memory
            data=build(app)[2:]
            while data:
                start,end=struct.unpack('<HH',data[:4])
                m[start:end+1]=data[4:5+end-start]
                data=data[5+end-start:]
            m[SHFLOK]=64
            m[0x350]=255;m[0xd01f]=7;m[0x22f]=34
            m[0x1000:0x1003]=[32,0,64];cpu.pc=0x1000
            calls=[]
            for i in range(50000):
                if i%16==0:m[20]=(m[20]+1)&255
                if cpu.pc==0xe456:
                    m[0x353]=1;m[0xe456]=96
                    if m[0x352]==7:
                        self.assertEqual(m[SHFLOK],0 if op==4 else 64)
                        cpu.a={4:155,5:70,6:83,8:71,10:155}[op];m[CH]=255
                if cpu.pc==0xe459:
                    self.assertEqual((m[0x302],m[0x308]),(0x71,48))
                    calls.append((m[0x30a],m[0x30b]))
                    m[0x303]=1;m[0xe459]=96
                    m[BUF:BUF+48]=list(b'WF1')+[1,0,6,0,0]+[17]*40
                    if len(calls)==2 and op!=4:
                        m[BUF:BUF+48]=list(b'WF1')+[1,0,13,0,0]+[18]*38+[19,20]
                    if len(calls)==1:m[CH]=1
                    if len(calls)==3:m[0xd01f]=5
                if app=="WIFIDIAG" and len(calls)==4 and i%100==0:m[CH]=28
                cpu.step()
                if cpu.pc==0x1003:break
            self.assertEqual(cpu.pc,0x1003)
            action=0 if app=='IPCONFIG' else {4:155,5:0,6:3,8:9,10:155}[op]
            self.assertEqual(calls,[(op,88),(action,91 if op in (4,10) else 89),(0,88),(2,88)])
            if app=="WIFIDIAG":
                self.assertEqual(m[SCREEN+521:SCREEN+526],list(b"PRESS"[i]-32 for i in range(5)))
            elif op!=4:
                self.assertEqual(m[SCREEN+520:SCREEN+563],[64]+[18]*38+[65,64,19,20])
            self.assertEqual(m[SCREEN+240:SCREEN+280],[17]*40 if op==4 else [64]+[17]*38+[65])
            self.assertEqual(m[0x22f],34)
            self.assertEqual(m[SHFLOK],64)

    def test_telnet_login(self):
        for app in ('TELNET','WIFITERM'):
            cpu=MPU()
            m=cpu.memory
            data=build(app)[2:]
            while data:
                start,end=struct.unpack('<HH',data[:4])
                m[start:end+1]=data[4:5+end-start]
                data=data[5+end-start:]
            m[0x350]=255;m[0xd01f]=7;m[SHFLOK]=64
            m[0x1000:0x1003]=[32,0,64];cpu.pc=0x1000
            keys=b'royedAz!9'+bytes([3,155])
            sent=[]
            for i in range(90000):
                if i%16==0:m[20]=(m[20]+1)&255
                if cpu.pc==0xe456:
                    m[0x353]=1;m[0xe456]=96
                    if m[0x352]==7:
                        self.assertEqual(m[SHFLOK],0)
                        cpu.a=keys[len(sent)];m[CH]=255
                if cpu.pc==0xe459:
                    m[0x303]=1;m[0xe459]=96
                    if m[0x30b]&2:sent.append(m[0x30a])
                    if sent:
                        self.assertFalse(any(m[SCREEN:SCREEN+40]))
                        self.assertFalse(any(m[SCREEN+440:SCREEN+480]))
                    m[BUF:BUF+48]=list(b'WF1')+[1,1,3,0,0]+[42]*40
                    if len(sent)<len(keys):m[CH]=1
                    else:m[0xd01f]=5
                cpu.step()
                if cpu.pc==0x1003:break
            self.assertEqual(cpu.pc,0x1003)
            self.assertEqual(bytes(sent),keys)
            self.assertEqual(m[SHFLOK],64)
            self.assertEqual(m[SCREEN+120:SCREEN+160],[42]*40)

    def test_caps_on_connect_and_reconnect(self):
        for app in ('TELNET','WIFITERM'):
            cpu=MPU()
            m=cpu.memory
            data=build(app)[2:]
            while data:
                start,end=struct.unpack('<HH',data[:4])
                m[start:end+1]=data[4:5+end-start]
                data=data[5+end-start:]
            m[0x350]=255;m[0xd01f]=7;m[SHFLOK]=128
            m[0x1000:0x1003]=[32,0,64];cpu.pc=0x1000
            # (expected lock before reply, simulated keyboard lock, connected)
            steps=[(0,64,0),(64,64,1),(0,64,1),(64,64,0),
                   (64,64,1),(0,0,1),(0,0,0)]
            for i in range(90000):
                if i%16==0:m[20]=(m[20]+1)&255
                if cpu.pc==0xe456:
                    m[0x353]=1;m[0xe456]=96
                if cpu.pc==0xe459:
                    expected,lock,live=steps.pop(0)
                    self.assertEqual(m[SHFLOK],expected)
                    m[SHFLOK]=lock
                    m[0x303]=1;m[0xe459]=96
                    m[BUF:BUF+48]=list(b'WF1')+[1,live,255,0,0]+[0]*40
                    if len(steps)==1:m[0xd01f]=5
                cpu.step()
                if cpu.pc==0x1003:break
            self.assertEqual(cpu.pc,0x1003)
            self.assertFalse(steps)
            self.assertEqual(m[SHFLOK],128)

    def test_package(self):
        blob=package(b'ATARISIO-W235'+bytes([0,7,1])+bytes(450000))
        self.assertEqual(check_package(blob,(0,7,0)),(0,7,1))
        for bad in [blob[:-1],blob[:-1]+b'X']:
            with self.assertRaises(ValueError):check_package(bad,(0,7,0))
        # Reject a valid digest if the board identifier is wrong.
        import hashlib
        wrong=blob[48:].replace(b'ATARISIO-W235',b'ATARISIO-RP23')
        with self.assertRaises(ValueError):check_package(blob[:16]+hashlib.sha256(wrong).digest()+wrong,(0,7,0))
        with self.assertRaises(ValueError):check_package(blob,(0,7,1))

    def test_lan(self):
        for address in ('8.8.8.8','127.0.0.1','0.0.0.0','169.254.1.10','172.32.0.1'):
            with self.assertRaises(ValueError):WifiPort(address)
        a,b=socket.socketpair()
        b.settimeout(2);a.settimeout(2)
        with b,patch('socket.create_connection',return_value=a),patch.object(socket.socket,'setsockopt'):
            b.sendall(b'WF2 LAN\n')
            with WifiPort('192.168.1.2') as port:
                port.write(b'PING\n')
                self.assertEqual(b.recv(100),b'WF2 PING\n')
                b.sendall(b'WF2 PICO-PC 2\nBAD DATA\n')
                self.assertEqual(port.readline(),b'PICO-PC 2\n')
                with self.assertRaises(OSError):port.readline()

if __name__=='__main__':unittest.main()
