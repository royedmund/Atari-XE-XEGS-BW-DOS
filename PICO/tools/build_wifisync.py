"""RAM-resident Wi-Fi maintenance client. No Atari disk calls while armed."""
from pathlib import Path
import sys
from asm6502 import ASM,seg
import pico_bus as bus
import pico_ui as ui
import pico_panel as style

BASE,BUF,SYNC,SCREEN,DL=0x4000,0x6000,0x6040,0x8000,0x8400

def build(manual=False):
    a=ASM(BASE)
    E,L,I,R,A=a.e,a.label,a.i,a.r,a.a
    panel=style.Panel(a,SCREEN,((2,),(4,6,8,10),(13,16),(18,20),(22,)))
    def put(addr,value):I(0xa9,value);A(0x8d,addr)
    def js(label):A(0x20,label)
    def jump(label):A(0x4c,label)
    def far(op,label):E(op^32,3);jump(label)
    def cmd(op):I(0xa9,op);js('sync')
    def wifi(op,tag):I(0xa2,tag);I(0xa9,op);js('wifi')
    def status(text):panel.text(16,1,text.ljust(38))
    regs=(0x22f,0x230,0x231,0x2c5,0x2c6,0x2c8,0x26f,0x2f3,0x2f4)
    E(0xd8)
    for i,p in enumerate(regs):A(0xad,p);A(0x8d,'saved',i)
    put(0x22f,0);js('frame')
    I(0xa2,0);I(0xa9,0);L('blank')
    for i in range(4):A(0x9d,SCREEN+i*256)
    E(0xe8);R(0xd0,'blank')
    panel.text(0,0,ui.title('PC SYNC' if manual else 'WI-FI SYNC','1.3' if manual else '1.1'))
    panel.text(2,1,'PICO 2 W   /   WINDOWS FILE MANAGER')
    panel.text(6,1,'IP      WAITING FOR DHCP')
    panel.text(10,1,'TCP     2350    /    LOCAL LAN ONLY')
    put(0x2fc,255)
    panel.text(18,1,'IMAGE CHANGE REBOOTS THE ATARI')
    panel.text(20,1,'KEEP POWER ON DURING INSTALL')
    panel.text(22,1,ui.options('ESC OR SELECT EXIT WHEN IDLE' if manual else 'SELECT EXIT WHEN IDLE'))
    status('STARTING WI-FI')
    for p,v in [(0x230,0),(0x231,DL>>8),*style.PALETTE,(0x26f,0),(0x2f3,2),(0x2f4,style.FONT>>8),(0x22f,34)]:put(p,v)
    # Start the radio before taking the maintenance lock. Enable sharing last.
    wifi(5,88);far(0xf0,'unavailable')
    js('ip')
    wifi(1,89);far(0xf0,'unavailable')
    if manual:
        # WF1 online flag is set after DHCP. No disk lock during discovery.
        put('tag',88)
        L('discover');js('exit_key');far(0xf0,'offline_exit')
        A(0xad,BUF+3);R(0xd0,'online')
        status('WAITING FOR WI-FI')
        js('delay');js('exit_key');far(0xf0,'offline_exit')
        A(0xae,'tag');I(0xa9,0);js('wifi');far(0xf0,'unavailable')
        A(0xad,'tag');I(0x49,1);A(0x8d,'tag')
        js('ip');jump('discover')
        L('online')
    cmd(1);far(0xf0,'arm_unknown' if manual else 'fault')
    A(0xad,SYNC+5);I(0xc9,1);far(0xd0,'fault')
    if manual:
        put('tag',88)
    else:
        wifi(7,88);far(0xf0,'cancel')
        put('tag',89)
    L('poll')
    cmd(0);far(0xf0,'retry')
    A(0xad,SYNC+5)
    for n,dest in [(4,'release'),(5,'release'),(1,'ready'),(2,'install'),(3,'install')]:
        I(0xc9,n);far(0xf0,dest)
    if manual:
        # A cancelled session can have a lost acknowledgement.
        A(0xad,SYNC+5);far(0xf0,'offline_exit')
    jump('fault')
    L('ready')
    if manual:
        js('exit_key');far(0xf0,'cancel')
    else:
        A(0xad,0xd01f);I(0x29,2);far(0xf0,'cancel')
    if manual:
        A(0xad,0x2fc);I(0x29,63);I(0xc9,0x2e);R(0xd0,'heartbeat')
        put(0x2fc,255);I(0xa9,7);jump('query')
        L('heartbeat')
    I(0xa9,0);L('query');A(0xae,'tag');js('wifi');far(0xf0,'retry')
    A(0xad,'tag');I(0x49,1);A(0x8d,'tag')
    # WF1 returns one status row at a time. Only accept known screen locations.
    js('ip')
    for row in (4,8,13):
        A(0xad,BUF+5);I(0xc9,row);R(0xd0,'skip'+str(row))
        I(0xa2,37);L('copy'+str(row));A(0xbd,BUF+8);A(0x9d,SCREEN+40*row+1)
        E(0xca);R(0x10,'copy'+str(row));L('skip'+str(row))
    A(0xad,BUF+3);far(0xf0,'waiting')
    A(0xad,SCREEN+13*40+16);far(0xf0,'pause')
    if manual:
        I(0xc9,ord('O')-32);R(0xd0,'active')
        panel.text(16,1,ui.options('READY / W TO OPEN WI-FI SHARING'.ljust(38)));jump('pause')
        L('active')
    A(0xad,SCREEN+13*40+16);I(0xc9,ord('A')-32);R(0xd0,'config')
    status('READY   /   CONNECT FROM WINDOWS');jump('pause')
    L('config');status('SET FILE_MANAGER=YES IN WIFI.CFG');jump('pause')
    L('waiting');status('WAITING FOR WI-FI');jump('pause')
    L('retry')
    if manual:
        js('exit_key');far(0xf0,'cancel')
        status('LINK LOST / ESC TO CANCEL');jump('pause')
    else:
        status('LINK LOST / SELECT TO CANCEL');A(0xad,0xd01f);I(0x29,2);far(0xf0,'cancel');jump('pause')
    L('install');status('INSTALLING IMAGE CHANGES');jump('pause')
    L('cancel')
    if manual:
        put(0x2fc,255)
        status('CHECKING DISK STATUS')
    cmd(2);far(0xf0,'pause')
    A(0xad,SYNC+5);far(0xd0,'pause')
    wifi(2,89);jump('restore')
    L('pause');js('delay');jump('poll')
    L('release')
    cmd(3);far(0xf0,'pause')
    A(0xad,SYNC+5);I(0xc9,5);far(0xd0,'pause')
    status('INSTALLED   /   REBOOTING ATARI')
    # Give Windows time to read REBOOT_ACK before closing the TCP listener.
    for _ in range(5):js('delay')
    wifi(2,89);jump(0xe477)
    if manual:
        # The arm command may have succeeded even if its reply was lost.
        L('arm_unknown');status('CHECKING SYNC STATUS')
        L('recheck');cmd(0);R(0xd0,'known')
        status('NO SYNC REPLY / ESC RETRY EXIT')
        js('exit_key');far(0xf0,'cancel')
        js('delay');jump('recheck')
        L('known');A(0xad,SYNC+5);far(0xf0,'not_armed')
        jump('poll')
        L('not_armed');status('SYNC UNAVAILABLE / ESC EXIT');jump('wait')
        L('exit_key');A(0xad,0x2fc);I(0xc9,28);R(0xf0,'key_done')
        A(0xad,0xd01f);I(0x29,2);L('key_done');E(0x60)
    L('fault');wifi(2,89);status('SYNC FAULT / DO NOT ACCESS DISKS')
    panel.text(22,1,'CHECK IMAGE AND RECOVERY STATUS'.ljust(38))
    L('stop');jump('stop')
    if manual:
        L('unavailable');status('WI-FI UNAVAILABLE / ESC EXIT')
        L('wait');js('exit_key');R(0xd0,'wait')
        L('offline_exit');wifi(2,89);jump('restore')
    else:
        L('unavailable');wifi(2,89);status('WI-FI UNAVAILABLE / SELECT TO EXIT')
        L('wait');A(0xad,0xd01f);I(0x29,2);R(0xd0,'wait')
    L('restore');put(0x22f,0);js('frame')
    for i in reversed(range(len(regs))):A(0xad,'saved',i);A(0x8d,regs[i])
    put(0x2fc,255);js('frame');E(0x60)
    L('delay');I(0xa2,18);L('tick');js('frame');E(0xca);R(0xd0,'tick');E(0x60)
    L('ip');A(0xad,BUF+5);I(0xc9,6);R(0xd0,'ip_done')
    A(0xad,BUF+3);R(0xf0,'dhcp')
    I(0xa2,37);L('ip_copy');A(0xbd,BUF+8);A(0x9d,SCREEN+241)
    E(0xca);R(0x10,'ip_copy');E(0x60)
    L('dhcp');panel.text(6,1,'IP      WAITING FOR DHCP'.ljust(38))
    L('ip_done');E(0x60)
    panel.frame(20)
    bus.emit(a,'wifi','wifi',BUF,high=None)
    bus.emit(a,'sync','sync',SYNC,high=0x53)
    L('saved');E(*bytes(len(regs)));L('tag');E(0)
    code=panel.finish()
    assert BASE+len(code)<BUF
    return b'\xff\xff'+seg(BASE,code)+panel.segments(DL)+seg(0x2e0,bytes([0,64]))

if __name__=='__main__':Path(sys.argv[1]).write_bytes(build())
