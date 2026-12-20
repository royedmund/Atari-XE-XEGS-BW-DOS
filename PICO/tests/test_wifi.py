from pathlib import Path
import sys,struct,unittest,socket,tempfile,tkinter as tk
from tkinter import ttk
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from py65.devices.mpu6502 import MPU
from build_wifi import APPS,build,CH,BUF,SCREEN,SHFLOK
from wifi_port import WifiPort
from package_wifi import package
from pc_upload import check_package
from file_manager_ui import LOCAL_FILTERS, scan_local_files, filter_local_files, local_collisions, require_sync_ready, main as file_manager_main

class LocalBrowserTests(unittest.TestCase):
    def test_filters_refresh_and_hidden_collisions(self):
        with tempfile.TemporaryDirectory() as temp:
            folder=Path(temp)
            for name in ("ONE.COM","two.xex","Song.MiD","other.txt","extensionless",".picosio-part"):
                (folder/name).write_bytes(b"abc")
            (folder/"folder.COM").mkdir()
            rows=scan_local_files(folder)
            self.assertEqual(LOCAL_FILTERS,("All files","*.com","*.xex","*.mid"))
            self.assertEqual({n for n,_ in rows},{"ONE.COM","two.xex","Song.MiD","other.txt","extensionless"})
            for pattern,expected in zip(LOCAL_FILTERS[1:],["ONE.COM","two.xex","Song.MiD"]):
                self.assertEqual(filter_local_files(rows,pattern),[(expected,3)])
            self.assertEqual(filter_local_files(rows,"All files"),rows)
            self.assertEqual(local_collisions(folder,["song.mid","OTHER.TXT","new.com"]),["OTHER.TXT","SONG.MID"])
            (folder/"NEW.COM").write_bytes(b"new download")
            (folder/"ONE.COM").unlink()
            self.assertEqual(filter_local_files(scan_local_files(folder),"*.com"),[("NEW.COM",12)])
            (folder/"NEW.COM").write_bytes(b"longer download")
            self.assertEqual(filter_local_files(scan_local_files(folder),"*.com"),[("NEW.COM",15)])

    def test_unavailable_directory(self):
        with tempfile.TemporaryDirectory() as temp:
            missing=Path(temp)/"missing"
            with self.assertRaises(OSError):scan_local_files(missing)
            self.assertFalse(missing.exists())
            with self.assertRaises(OSError):local_collisions(missing,["ONE.COM"])

    def test_require_sync_ready(self):
        for state in (b"SYNC OFF",b"SYNC BUSY",b"SYNC READY "):
            with patch("file_manager_ui.sync_status",return_value=state):
                with self.assertRaises(RuntimeError):require_sync_ready(None)
        with patch("file_manager_ui.sync_status",return_value=b"SYNC READY") as status:
            require_sync_ready(None)
            status.assert_called_once_with(None)

    def test_gui_startup_filter_and_auto_refresh(self):
        try:
            root=tk.Tk()
        except tk.TclError as exc:
            if sys.platform=="win32":raise
            self.skipTest(f"Tk display unavailable: {exc}")
        with tempfile.TemporaryDirectory() as temp:
            folder=Path(temp)
            (folder/"START.COM").write_bytes(b"x")
            (folder/"SONG.MID").write_bytes(b"y")
            failures=[]
            def children(widget):
                for child in widget.winfo_children():
                    yield child
                    yield from children(child)
            def names(tree):
                return {tree.item(i,"text") for i in tree.get_children()}
            def fail(exc):
                failures.append(exc)
                root.destroy()
            def check_refresh(local):
                try:
                    self.assertEqual(names(local),{"START.COM","NEW.COM"})
                    self.assertEqual([local.item(i,"text") for i in local.selection()],["START.COM"])
                except Exception as exc:
                    fail(exc)
                else:
                    root.destroy()
            def check_startup():
                try:
                    widgets=list(children(root))
                    local=next(w for w in widgets if isinstance(w,ttk.Treeview))
                    combo=next(w for w in widgets if isinstance(w,ttk.Combobox) and tuple(w["values"])==LOCAL_FILTERS)
                    self.assertEqual(names(local),{"START.COM","SONG.MID"})
                    self.assertEqual(combo.get(),"All files")
                    for button in (w for w in widgets if isinstance(w,ttk.Button) and w["text"] in ("Upload →","← Download","Backup drive","Verify installed")):
                        self.assertTrue(button.instate(["disabled"]))
                    combo.set("*.com")
                    combo.event_generate("<<ComboboxSelected>>")
                    self.assertEqual(names(local),{"START.COM"})
                    local.selection_set(local.get_children()[0])
                    (folder/"NEW.COM").write_bytes(b"new")
                    root.after(2300,lambda:check_refresh(local))
                except Exception as exc:
                    fail(exc)
            root.after(100,check_startup)
            with patch("file_manager_ui.tk.Tk",return_value=root),patch("file_manager_ui.WifiPort") as connection:
                file_manager_main(local_home=folder)
                connection.assert_not_called()
            if failures:raise failures[0]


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
