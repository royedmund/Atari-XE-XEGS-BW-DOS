"""PICOUPD 0.3. All flash, restart and drive checks execute from Atari RAM."""
from pathlib import Path
import sys
from asm6502 import ASM, seg
import pico_bus as bus
import pico_ui as ui
import pico_panel as style

BASE, BUF, SCREEN, DL = 0x4000, 0x6000, 0x8000, 0x8400
CH, RTC, SIOV, COLDSV = 0x2fc, 0x14, 0xe459, 0xe477
ATTEMPTS = 12


def build():
    a = ASM(BASE)
    L,E,I,A,R = a.label,a.e,a.i,a.a,a.r
    panel = style.Panel(a,SCREEN,((2,4,5),(8,9),(13,15,17),(21,)))
    text = panel.text
    def put(addr,value):
        I(0xa9,value); A(0x8d,addr)
    def call(target): A(0x20,target)
    def jump(target): A(0x4c,target)
    def far(op,target):
        E(op^0x20,3); jump(target)
    def require(addr,value,fault):
        A(0xad,addr); I(0xc9,value); far(0xd0,fault)
    def query(action,fault):
        call(action); I(0xc9,1); far(0xd0,fault)
    def message(value):
        text(13,2,value.ljust(36))
    def footer(value):
        text(21,2,ui.options(value.ljust(36)))
    def version(addr,row):
        for i in range(3):
            A(0xad,addr+i); I(0xa0,40*row+17+4*i-160)
            call('number')
    def diag(addr,col):
        A(0xad,addr); call('hexbyte'); A(0x8d,SCREEN+17*40+col+1)
        E(0x8a); A(0x8d,SCREEN+17*40+col)

    regs=(0x22f,0x230,0x231,0x2f3,0x2f4,0x2c5,0x2c6,0x2c8,0x26f)
    E(0xd8)
    for i,p in enumerate(regs):
        A(0xad,p); A(0x8d,'saved',i)
    put(0x22f,0); call('frame')
    I(0xa2,0); I(0xa9,0); L('blank')
    for offset in range(0,1024,256): A(0x9d,SCREEN+offset)
    E(0xe8); R(0xd0,'blank')
    text(0,0,ui.title('FIRMWARE UPDATE','0.3'))
    text(2,2,'SD  /  UPDATE  /  ATARISIO.UPD')
    text(4,2,'INSTALLED      ---.---.---')
    text(5,2,'CANDIDATE      ---.---.---')
    text(8,2,'VERIFIED')
    text(9,31,'000%')
    message('CHECKING PACKAGE')
    put('percent',0); call('paint')
    for p,v in [(0x230,DL&255),(0x231,DL>>8),(0x2f3,2),(0x2f4,style.FONT>>8),
                *style.PALETTE,(0x26f,0),(0x22f,0x22)]:
        put(p,v)
    put(CH,255)
    query('check','pre_error')
    require(BUF+5,1,'pre_error')
    # F replies CHECKING before the Pico actually performs preflight.
    put('tries',ATTEMPTS)
    L('preflight'); call('delay'); call('status')
    I(0xc9,1); R(0xd0,'pre_again')
    A(0xad,BUF+5); I(0xc9,1); R(0xd0,'inspect')
    L('pre_again'); A(0xce,'tries'); R(0xd0,'preflight'); jump('pre_error')
    L('inspect')
    version(BUF+8,4); version(BUF+11,5)
    for off,val in [(5,2),(6,0),(7,0),(14,1)]: require(BUF+off,val,'pre_error')
    # Independently check strict version ordering before allowing confirmation.
    for i in range(6):
        A(0xad,BUF+8+i); A(0x8d,'versions',i)
    for i in range(3):
        A(0xad,BUF+11+i); A(0xcd,BUF+8+i)
        far(0x90,'pre_error'); far(0xd0,'prompt')
    jump('pre_error')
    L('prompt')
    message('FLASH INACTIVE SLOT AND RESTART?')
    text(15,2,'PICO AND ATARI WILL RESTART')
    footer('Y INSTALL       ANY OTHER KEY CANCEL')
    put(CH,255)
    L('confirm'); A(0xad,CH); I(0xc9,255); R(0xf0,'confirm')
    I(0x29,0xbf); I(0xc9,0x2b); far(0xd0,'restore')
    put(CH,255); footer('KEEP BOTH DEVICES POWERED ON')
    message('WRITING AND VERIFYING')
    query('write','write_error')
    require(BUF+5,4,'write_error')
    put('budget',3); put('low',0)  # 768 steps, max image has 256 sectors
    L('progress')
    require(BUF+6,0,'write_error')
    I(0xa2,5); L('same_package')
    A(0xbd,BUF+8); A(0xdd,'versions'); far(0xd0,'write_error')
    E(0xca); R(0x10,'same_package')
    A(0xad,BUF+7); I(0xc9,101); far(0xb0,'write_error')
    A(0xcd,'percent'); far(0x90,'write_error')
    R(0xf0,'check_state'); A(0x8d,'percent'); call('paint')
    L('check_state')
    A(0xad,BUF+5); I(0xc9,5); R(0xf0,'staged')
    I(0xc9,4); far(0xd0,'write_error')
    A(0xee,'low'); R(0xd0,'next'); A(0xce,'budget'); far(0xf0,'write_error')
    L('next'); call('frame'); query('status','write_error'); jump('progress')
    L('staged'); require(BUF+7,100,'write_error')
    message('RESTARTING PICO')
    # J's acknowledgement may be lost during reboot. Never resend J or G.
    # Prove success independently using the new ID, FWUP and a D1 read.
    call('restart')
    L('reconnect')
    put('tries',ATTEMPTS)
    message('WAITING FOR NEW FIRMWARE AND D1')
    footer('KEEP BOTH DEVICES POWERED ON')
    L('probe'); call('delay')
    query('identify','again')
    for i,off in enumerate((4,5,7)):
        A(0xad,BUF+off); A(0xcd,'versions',3+i); far(0xd0,'again')
    query('status','again')
    for off in (5,6,7): require(BUF+off,0,'again')
    for i in range(3):
        A(0xad,BUF+8+i); A(0xcd,'versions',3+i); far(0xd0,'again')
    call('read_boot'); require(0x303,1,'again')
    message('D1 READY / COLD STARTING ATARI')
    put(CH,255); call('delay'); jump(COLDSV)
    L('again'); A(0xce,'tries'); far(0xd0,'probe')
    message('NEW VERSION OR D1 NOT CONFIRMED')
    footer('R RECHECK ONLY / NO REFLASH')
    put(CH,255)
    L('retry'); A(0xad,CH); I(0xc9,40); far(0xf0,'reconnect')
    I(0xc9,255); R(0xf0,'retry'); put(CH,255); jump('retry')
    L('pre_error'); message('PREFLIGHT FAILED / NO FLASH')
    footer('ESC EXIT'); call('diagnose')
    put(CH,255)
    L('wait_esc'); A(0xad,CH); I(0xc9,28); R(0xd0,'wait_esc')
    L('restore'); put(0x22f,0); call('frame')
    for i,p in enumerate(regs[1:],1):
        A(0xad,'saved',i); A(0x8d,p)
    A(0xad,'saved'); A(0x8d,0x22f); put(CH,255); call('frame'); E(0x60)
    L('write_error'); message('UPDATE STOPPED / CHECK STATUS')
    footer('NO AUTO RESTART / DO NOT REFLASH')
    call('diagnose')
    L('halt'); jump('halt')
    L('diagnose'); text(17,2,'SIO --   STATE --   ERROR --  HEX')
    diag(0x303,6); diag(BUF+5,17); diag(BUF+6,28); E(0x60)
    L('read_boot')
    for off,v in enumerate((0x31,1,0x52,0x40,BUF&255,BUF>>8,2,0,128,0,1,0)):
        put(0x300+off,v)
    call(SIOV); E(0xd8,0x60)
    L('paint'); panel.progress(9,2,'percent',100,width=24)
    A(0xad,'percent'); I(0xa0,9*40+31-160); call('number'); E(0x60)
    # Three decimal digits. Y indexes screen bytes relative to row four.
    L('number')
    for size in (100,10):
        I(0xa2,16); L('digit'+str(size)); I(0xc9,size); R(0x90,'done'+str(size))
        E(0x38); I(0xe9,size); E(0xe8); jump('digit'+str(size))
        L('done'+str(size)); E(0x48,0x8a); A(0x99,SCREEN+160); E(0xc8,0x68)
    E(0x18); I(0x69,16); A(0x99,SCREEN+160); E(0x60)
    L('delay'); A(0xad,RTC); A(0x8d,'tick')
    L('wait'); A(0xad,RTC); E(0x38); A(0xed,'tick'); I(0xc9,30); R(0x90,'wait'); E(0x60)
    panel.frame(RTC); panel.hexbyte()
    for name,wire,aux in [('check','fw_check',0),('write','fw_write',0xa55a),
                          ('status','fw_status',0),('restart','fw_restart',0xa55a),
                          ('identify','id',0)]:
        bus.emit(a,name,wire,BUF,low=aux&255,high=aux>>8)
    for name,size in [('versions',6),('saved',len(regs)),('percent',1),('tick',1),
                      ('low',1),('budget',1),('tries',1)]:
        L(name); E(*bytes(size))
    code=panel.finish()
    assert BASE+len(code)<BUF
    return (b'\xff\xff'+seg(BASE,code)+seg(BUF,bytes(128))+seg(SCREEN,bytes(1024))
            +panel.segments(DL)+seg(0x2e0,bytes([0,BASE>>8]))),a.labels


if __name__=='__main__':
    out=Path(sys.argv[1]) if len(sys.argv)>1 else Path('PICOUPD.COM')
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_bytes(build()[0])
    print(out,out.stat().st_size,'bytes')
