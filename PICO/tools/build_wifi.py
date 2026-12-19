"""Native PICO UI Wi-Fi clients, using one 40-column ANTIC 2 screen."""
from pathlib import Path
import sys
import pico_bus as bus
import pico_ui as ui
import pico_panel as style
from asm6502 import ASM,seg

BASE,BUF,SCREEN,DL,CH=0x4000,0x6000,0x8000,0x8400,0x2fc
SHFLOK=0x02be  # OS keyboard shift lock, saved across Telnet sessions
APPS={'WIFIDIAG':5,'WIFI':5,'WIFITERM':4,'NETTIME':6,'FTP':8,'TELNET':4,'IPCONFIG':5,'PING':10,'WIFICHK':5,'SDCHECK':5}

def build(name):
    diagnostic=name=='WIFIDIAG'
    probe=name=='SDCHECK'
    check=probe or name=='WIFICHK'
    managed=name in ('WIFI','IPCONFIG','WIFICHK','SDCHECK')
    wide=name=='TELNET80'
    if wide:import telnet80
    op=4 if wide else 5 if check else APPS[name]
    term=op==4
    # Keep the hardware-tested terminal palette and version tab.
    terminal_palette=((0x2c5,ui.INK),(0x2c6,0x94),(0x2c8,0x94))
    ping=op==10
    ipconfig=name=='IPCONFIG'
    a=ASM(BASE)
    E,L,I,R,A=a.e,a.label,a.i,a.r,a.a
    panel=ui.UI(a,SCREEN) if term else style.Panel(a,SCREEN,((4,6,8), (11,13,14,16,17) if ping else (13,14,16,17), (20,22) if ping else (19,22)))
    def put(p,v):
        I(0xa9,v);A(0x8d,p)
    def js(s):A(0x20,s)
    def j(s):A(0x4c,s)
    def far(branch,s):
        E(branch^0x20,3);j(s)
    def cio(command):
        put(0x352,command);I(0xa2,16);js(0xe456)
    regs=(0x22f,0x230,0x231,0x2f3,0x2f4,0x2c5,0x2c6,0x2c8,0x26f)
    if term:regs+=(SHFLOK,)
    E(0xd8)
    A(0xad,0x350);I(0xc9,255);R(0xf0,'open');E(0x60)
    L('open')
    for i in range(2):
        a.lo(0xa9,'keyboard',bool(i));A(0x8d,0x354+i)
    put(0x35a,4);put(0x35b,0);cio(3)
    A(0xad,0x353);I(0xc9,1);R(0xf0,'start');E(0x60)
    L('start')
    for i,p in enumerate(regs):
        A(0xad,p);A(0x8d,'saved',i)
    if term:
        put(SHFLOK,0)  # K: handles Shift, Caps and Ctrl normally
        put('live',0)
    put(0x22f,0);js('frame');js('menu')
    for p,v in [(0x230,DL&255),(0x231,DL>>8),(0x2f3,2),(0x2f4,0xe0 if term else style.FONT>>8),*(terminal_palette if term else style.PALETTE),(0x26f,0),(0x22f,0x22)]:
        put(p,v)
    put(CH,255);put('action',11 if wide else op);put('tag',0x58)
    if check:
        js('read_d2');A(0x8d,'before');I(0xc9,1);far(0xd0,'pre_failed')
    L('loop')
    if wide:
        A(0xad,'live');R(0xd0,'poll')
        js('frame');L('poll')
        A(0xad,'action');R(0xd0,'send')
    else:js('frame')
    A(0xad,0xd01f);I(0x29,2);far(0xf0,'exit')
    A(0xad,CH);I(0xc9,255);R(0xf0,'send')
    put(0x358,0);put(0x359,0);cio(7)
    A(0x8d,'key');A(0xad,0x353);I(0xc9,1);far(0xd0,'exit')
    A(0xad,'key')
    if term or ping:
        A(0x8d,'action');A(0xad,'tag');I(9,2);A(0x8d,'tag')
    else:
        I(0xc9,27);far(0xf0,'exit')
        I(0x29,223);I(0xc9,ord('R'));R(0xd0,'other')
        put('action',1);j('send')
        L('other')
        if not ipconfig and op!=5:
            I(0xc9,ord('G' if op==8 else 'S'));R(0xd0,'send')
            put('action',9 if op==8 else 3)
    L('send')
    A(0xad,'action')
    if wide:
        # AUX1=12 opts in to packed updates. Old firmware treats it as a poll.
        R(0xd0,'invoke');A(0xad,'tag');I(0x29,2);R(0xf0,'batch')
        I(0xa9,0);j('invoke')  # preserve a literal NUL keystroke
        L('batch');I(0xa9,12);L('invoke')
    js('transfer');far(0xf0,'error')
    put('action',0)
    A(0xad,'tag');I(0x29,0xfd);I(0x49,1);A(0x8d,'tag')
    if wide:
        A(0xad,BUF+7);I(0xc9,80);far(0xd0,'error')
    if term:
        A(0xad,BUF+4);A(0xcd,'live');R(0xf0,'row')
        A(0x8d,'live');I(0xc9,0);R(0xf0,'disconnected')
        put(SHFLOK,0)  # New connection only. Honour later Caps changes.
        if wide:
            js('bitmap')
            put(0x2c5,12);put(0x2c6,0);put(0x2c8,0)
            put(0x231,telnet80.LIST>>8)
        else:js('clear')
        j('row')
        L('disconnected');js('menu')
    L('row')
    if wide:
        A(0xad,'live');R(0xf0,'status')
        js('update80');j('loop')
        L('status')
    if not term:
        # Only the path/host and result fields can use all 40 columns.
        # Wrap their last two characters, preserving mixed case and rails.
        A(0xad,BUF+5)
        for row in (13,16):
            I(0xc9,row);R(0xd0,'other'+str(row))
            for i in range(2):
                A(0xad,BUF+46+i);A(0x8d,SCREEN+40*(row+1)+1+i)
            j('copy_status')
            L('other'+str(row))
        for row in (4,6,8):
            I(0xc9,row);R(0xf0,'copy_status')
        j('loop')
        L('copy_status')
    A(0xae,BUF+5);I(0xe0,24);far(0xb0,'loop')
    for i,label in enumerate(('low','high')):
        A(0xbd,label);A(0x8d,'store',1+i)
    I(0xa2,39 if term else 37);L('copy');A(0xbd,BUF+8)
    L('store');A(0x9d,SCREEN if term else SCREEN+1);E(0xca);R(0x10,'copy');j('loop')
    L('error')
    if managed:
        # A poll timeout can leave a live session. Close before returning to BW-DOS.
        A(0xad,0x303);A(0x8d,'failed');j('exit')
    else:
        if wide:js('normal')
        js('clear')
        if term:
            panel.text(9,3,'CHECK WI-FI / NEED 2 W FW 0.7.4+' if wide else 'NO WI-FI RESPONSE / PICO 2 W')
            panel.text(12,3,'PRESS ANY KEY TO EXIT')
        else:
            panel.text(0,0,ui.title('WI-FI','0.7.2'))
            panel.text(6,1,'PING NEEDS PICO 2 W FW 0.7.2+' if ping else 'NO WI-FI RESPONSE / PICO 2 W')
            panel.text(13,1,'R RETRY / ESC OR SELECT EXIT' if op==5 else 'PRESS ANY KEY TO EXIT')
        if op==5:
            put(CH,255);L('retry_wait')
            A(0xad,0xd01f);I(0x29,2);far(0xf0,'restore')
            A(0xad,CH);I(0xc9,255);R(0xf0,'retry_wait')
            I(0x29,63);I(0xc9,40);R(0xd0,'retry_other')
            put(CH,255);js('menu');put('action',op);put('tag',0x58);j('loop')
            L('retry_other');I(0xc9,28);far(0xf0,'restore');put(CH,255);j('retry_wait')
    if not managed:L('wait');A(0xad,CH);I(0xc9,255);R(0xf0,'wait');j('restore')
    L('exit');put('tag',0x58);I(0xa9,2);js('transfer')
    if diagnostic:
        far(0xf0,'diag_no_reply');js('clear')
        panel.text(0,0,ui.title('WI-FI DISK DIAG','0.7.15'))
        I(0xa2,37);L('diag_copy');A(0xbd,BUF+8);A(0x9d,SCREEN+40*6+1);E(0xca);R(0x10,'diag_copy')
        panel.text(8,1,'00 OK / FF NOT SAMPLED / FD UNMOUNTED')
        panel.text(13,1,'PRESS ANY KEY TO RETURN TO DOS')
        put(CH,255);j('wait')
        L('diag_no_reply');js('clear');panel.text(6,1,'NO EXIT RESPONSE / CHECK PICO');panel.text(13,1,'PRESS ANY KEY TO RETURN TO DOS');put(CH,255);j('wait')
    if managed:
        far(0xf0,'close_failed')
        if not check:
            A(0xad,'failed');far(0xf0,'restore')
        js('report')
        if probe:
            A(0xad,BUF+7);I(0xc9,16);far(0xd0,'unknown')
            panel.text(6,1,'STAGE RC   KHZ     IO    DMA MASK'.ljust(38))
            for query,row in enumerate((8,13,14,16,17,19,22),14):
                I(0xa9,query);js('transfer');far(0xf0,'unknown')
                for index,value in [(6,query),(7,16)]:
                    A(0xad,BUF+index);I(0xc9,value);far(0xd0,'unknown')
                label='line'+str(query)
                I(0xa2,37);L(label);A(0xbd,BUF+8);A(0x9d,SCREEN+40*row+1);E(0xca);R(0x10,label)
            j('wait_esc')
            L('unknown');panel.text(8,1,'REPORT LOST / REQUIRE FW 0.7.16'.ljust(38));j('stop')
            L('pre_failed');js('report');panel.text(8,1,'D2 READ FAILED / WI-FI NOT STARTED');j('stop')
        elif check:
            # Require the 0715 close diagnostic before issuing a physical read.
            template='D1 PRE 00 ON 00 END 00 LAST 00'
            for i,c in enumerate(template):
                if c!='0':
                    A(0xad,BUF+8+i);I(0xc9,ord(c)-32);far(0xd0,'unknown')
            I(0xa2,37);L('details');A(0xbd,BUF+8);A(0x9d,SCREEN+40*8+1);E(0xca);R(0x10,'details')
            for i,c in enumerate(template):
                if c=='0':
                    A(0xad,BUF+8+i);I(0xc9,16);far(0xd0,'stop')
            A(0xad,'failed');far(0xd0,'stop')
            js('read_d2');js('hex_after');I(0xc9,1);far(0xd0,'stop')
            panel.text(16,1,'D2 READ OK BEFORE AND AFTER WI-FI')
            j('done')
            L('unknown');panel.text(8,1,'NO 0.7.15 REPORT / D2 TEST SKIPPED');j('stop')
            L('pre_failed');js('report');panel.text(8,1,'D2 READ FAILED / WI-FI NOT STARTED');j('stop')
        else:
            panel.text(8,1,'WI-FI REQUEST FAILED / CLOSE OK')
            j('done')
        L('close_failed');js('report')
        panel.text(8,1,'WI-FI CLOSE UNCONFIRMED')
        L('stop');panel.text(16,1,'STOP TEST / AVOID DISK WRITES')
        L('done');panel.text(22,1,ui.options('ESC EXIT TO BW-DOS' if check else 'ESC EXIT TO BW-DOS   R RETRY'))
        if not check:
            put(CH,255);L('retry_key');A(0xad,0xd01f);I(0x29,2);far(0xf0,'restore')
            A(0xad,CH);I(0x29,63);I(0xc9,28);far(0xf0,'restore')
            I(0xc9,40);R(0xd0,'retry_key')
            put(CH,255);put('failed',0);js('menu');put('action',5);j('loop')
        else:
            L('wait_esc');put(CH,255);L('leave');A(0xad,CH);I(0xc9,28);R(0xd0,'leave');j('restore')
        L('report');js('clear')
        panel.text(0,0,ui.title('SD PROBE / ESC EXIT','0.7.16') if probe else ui.title('WI-FI SIO CHECK' if check else 'WI-FI STATUS','1.0'))
        panel.text(4,1,'SIO HEX   FAIL --    CLOSE --')
        panel.text(13,1,'SIO 01 OK / 8A TIMEOUT 138' if probe else '01 OK   8A TIMEOUT 138   -- NO DATA')
        panel.text(14,1,'CHECK PICO / NO DISK WRITES' if probe else '01 WITH FAIL = INVALID WI-FI REPLY')
        if check:
            panel.text(6,1,'D2 READ   PRE  --    AFTER --')
            A(0xad,'before');js('hex_before');I(0xc9,1);R(0xd0,'reported')
        A(0xad,0x303);js('hex_close')
        A(0xad,'failed');R(0xf0,'reported');js('hex_fail')
        L('reported');E(0x60)
        for field,row,col in [('fail',4,16),('close',4,28)]+([('before',6,16),('after',6,28)] if check else []):
            L('hex_'+field);E(0x48,0x4a,0x4a,0x4a,0x4a,0xaa);A(0xbd,'digits');A(0x8d,SCREEN+40*row+col)
            E(0x68,0x48);I(0x29,15);E(0xaa);A(0xbd,'digits');A(0x8d,SCREEN+40*row+col+1);E(0x68,0x60)
        L('digits');E(*ui.codes('0123456789ABCDEF'))
        L('failed');E(0)
        if check:
            L('before');E(0)
            L('read_d2')
            # PICOHD sector 4, 256 bytes. Keep WF1 status at $6000 intact.
            for i,v in enumerate((0x31,2,0x52,0x40,0,0x61,3,0,0,1,4,0)):put(0x300+i,v)
            js(0xe459);E(0xd8);A(0xad,0x303);E(0x60)
    L('restore');cio(12);put(0x22f,0);js('frame')
    for i,p in enumerate(regs[1:],1):
        A(0xad,'saved',i);A(0x8d,p)
    A(0xad,'saved');A(0x8d,0x22f);put(CH,255);js('frame');E(0x60)
    L('clear');I(0xa2,0);I(0xa9,0);L('blank')
    for i in range(4):A(0x9d,SCREEN+256*i)
    E(0xe8);R(0xd0,'blank');E(0x60)
    L('menu')
    if wide:js('normal')
    js('clear')
    title={4:'TELNET  /  40 X 24',5:'WI-FI DISK DIAG' if diagnostic else 'IP CONFIG' if ipconfig else 'WI-FI',6:'NETWORK TIME',8:'FTP GET',10:'PING  /  IPV4'}
    if check:title[5]='SD PROBE / ESC EXIT' if probe else 'WI-FI SIO CHECK'
    if wide:title[4]='TELNET  /  80 X 25'
    version='0.7.16' if probe else '1.0' if check else '0.7.15' if diagnostic else '0.7.11' if wide else '0.7.4' if term else '0.7.15D' if managed else '0.7.2'
    heading=ui.title(title[op],version)
    if term:
        heading=heading[:-len(version)-2]+ui.codes(' '+version+' ')
    panel.text(0,0,heading)
    if term:
        panel.text(11,0,'BBS HOST:PORT    OR RETURN FOR DEFAULT')
        panel.text(20,0,'ESC CLEAR     SELECT DISCONNECT / EXIT')
        panel.text(22,0,'TELNET IS PLAIN TEXT')
    elif ping:
        panel.text(11,1,'HOST OR IPV4   /   BLANK FOR GATEWAY')
        panel.text(20,1,ui.options('RETURN   SEND ONE ECHO'))
        panel.text(22,1,ui.options('ESC CLEAR     SELECT EXIT'))
    elif ipconfig:
        panel.text(19,1,'IP ADDRESS ASSIGNED BY DHCP')
        panel.text(22,1,ui.options('R RETRY     ESC EXIT'))
    else:
        panel.text(19,1,'WAIT FOR CONNECTED THEN ESC TO TEST' if check else 'G DOWNLOADS TO SD TRANSFER' if op==8 else 'RUN WIFISYNC FOR FILE TRANSFERS' if op==5 else 'SELECT CLOSES THIS SESSION')
        panel.text(22,1,ui.options('R RETRY   '+('' if op==5 else 'G GET FILE' if op==8 else 'S SYNC NOW')+'   ESC EXIT'))
    E(0x60);panel.frame(0x14)
    bus.emit(a,'transfer','wifi',BUF,high='tag')
    for shift,label in ((0,'low'),(8,'high')):
        L(label);E(*[((SCREEN+40*i+(0 if term else 1))>>shift)&255 for i in range(24)])
    L('keyboard');E(75,58,155)
    L('saved');E(*bytes(len(regs)))
    for label in ('tag','action','live','key'):L(label);E(0)
    if wide:
        L('normal');put(0x231,DL>>8)
        for p,v in terminal_palette:put(p,v)
        E(0x60)
        telnet80.emit(a,BUF)
    code=panel.finish()
    assert BASE+len(code)<(0x5000 if wide else BUF)
    extra=telnet80.segments() if wide else b''
    return b'\xff\xff'+seg(BASE,code)+(seg(DL,ui.display(SCREEN,DL)) if term else panel.segments(DL))+extra+seg(0x2e0,bytes([0,BASE>>8]))

if __name__=='__main__':
    for app in (*APPS,'TELNET80'):
        (Path(sys.argv[1])/(app+'.COM')).write_bytes(build(app))
