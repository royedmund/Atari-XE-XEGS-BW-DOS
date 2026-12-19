#!/usr/bin/env python3
"""Build native BW-DOS binary import/export XEXs using OS CIO and private SIO."""
from pathlib import Path
import argparse
import sys
sys.path.append(str(Path(__file__).resolve().parents[3]/"tools"))
from asm6502 import ASM,seg
import pico_ui as ui
BASE=0x4000; CIO=0xe456; SIO=0xe459; I=0x350; D=0x300

def build(export=False,sync=False):
    assert not (export and sync)
    interactive_import=not export and not sync
    a=ASM(BASE); L=a.label; E=a.e; A=a.a; M=a.i; R=a.r
    def setb(p,v,off=0): M(0xa9,v);A(0x8d,p,off)
    def load(p,off=0): A(0xad,p,off)
    def store(p,off=0): A(0x8d,p,off)
    def jsr(p): A(0x20,p)
    def jmp(p): A(0x4c,p)
    def addr(p,label):
        a.lo(0xa9,label);store(p);a.lo(0xa9,label,True);store(p+1)
    def word(p,v):setb(p,v&255);setb(p+1,v>>8)
    def branch_if(op,label): # inverse short branch over absolute JMP
        E({0xf0:0xd0,0xd0:0xf0,0x90:0xb0,0xb0:0x90,0x30:0x10,0x10:0x30}[op],3);jmp(label)
    def eq(v,label):M(0xc9,v);branch_if(0xf0,label)
    def require(v=1):M(0xc9,v);branch_if(0xd0,'fail')
    strings={}
    def say(s):
        name='msg'+str(len(strings)); data=s.replace('\n','\x9b').encode('latin1');strings[name]=data
        addr(0x344,name);word(0x348,len(data));setb(0x342,11);M(0xa2,0);jsr(CIO);E(0xd8)
    def printbuf(label, length):
        addr(0x344,label);word(0x348,length);setb(0x342,11);M(0xa2,0);jsr(CIO);E(0xd8)
    # Without a directory size, show a cycling activity marker, not a
    # misleading percentage. The seven decimal digits count accepted bytes.
    full=ord(ui.console_text([ui.SOLID_SCREEN]))
    line_template=ui.console_progress()
    line_length=len(line_template)
    def get_line():
        addr(0x344,'line');word(0x348,32);setb(0x342,5);M(0xa2,0);jsr(CIO);E(0xd8,0x98);store('status');require()
    def xfer(cmd,n,buf,write=False,aux='zero'):
        setb(D+2,cmd);setb(D+3,0x80 if write else 0x40);addr(D+4,buf);word(D+8,n)
        load(aux);store(D+10);load(aux,1);store(D+11);jsr('sio')
    def open_file(mode):M(0xa9,mode);jsr('open')
    def close():jsr('close')
    def finish(commit):setb('finisharg',int(commit));xfer(0x65,8,'ident',aux='finisharg')
    L('start');E(0xd8)
    palette=((0x2c5,ui.INK),(0x2c6,0x82),(0x2c8,0x82))
    # Wrap all DOS returns so a failed or cancelled transfer restores DARK too.
    for i,(reg,value) in enumerate(palette):
        load(reg);store('palette',i);setb(reg,value)
    jsr('transfer')
    for i,(reg,_) in enumerate(palette):
        load('palette',i);store(reg)
    E(0x60)
    L('palette');E(*bytes(len(palette)))
    L('transfer')
    for p in ['opened','session','block','status','count','created','progress_active']:setb(p,0)
    setb('block',0,1);setb('marker',15)
    for i in range(7):setb('digits',ord('0'),i)
    jsr('reset_bar')
    for i,v in enumerate(b'COPY'):setb('progress_line',v,i)
    if interactive_import:
        # Shorten the title padding for the 38-column E: editor margins.
        title=ui.title('IMPORT2','0.5')
        say('\x7d'+ui.console_text(bytes(x|128 for x in title[:30]+title[34:]))+'\n\n'
            'SD /TRANSFER  ->  BW-DOS\n'
            'AUTO REBOOT AFTER SUCCESS\n\n')
    else:
        banner=ui.console_title('EXPORT2' if export else 'XFERSYNC', '0.2' if export else '0.3')
        say('\n'+ui.console_text(bytes(x|128 for x in ui.codes(banner)))+'\n'+('BW-DOS -> SD /TRANSFER' if export else 'SD /TRANSFER -> BW-DOS')+'\n')
    load(I);eq(255,'channel_ok');say('IOCB 1 busy. Return to DOS.\n');E(0x60)
    L('channel_ok');xfer(0x60,8,'ident');require()
    for j,v in enumerate(b'XFER\x01\x80'):load('ident',j);M(0xc9,v);branch_if(0xd0,'protocol')
    load('ident',6);eq(0,'ready');say('Transfer busy. Restart Pico first.\n');E(0x60)
    L('ready')
    if sync:
        say('XFERSYNC V0.1: new files only.\nD4:>TRANSFER> must exist.\n')
        setb('listing',0);setb('listing',0,1)
        L('sync_next');xfer(0x67,18,'entry',aux='listing');require()
        load('entry');eq(1,'sync_done');M(0xc9,0);branch_if(0xd0,'protocol')
        M(0xa2,0);L('sync_name');A(0xbd,'entry',1);A(0x9d,'name');E(0xe8);M(0xe0,13);R(0xd0,'sync_name')
        jmp('make_spec')
    say('FILE NAME  /  8.3   E.G. TEST.COM\n' if interactive_import else 'Filename (8.3, e.g. TEST.XEX):\n');get_line()
    M(0xa2,0);M(0xa9,0);L('clearname');A(0x9d,'name');E(0xe8);M(0xe0,13);R(0xd0,'clearname')
    # Same name on both sides. Validate before DOS or FAT can interpret it.
    setb('basecount',0);setb('extcount',0);setb('dot',0);M(0xa2,0)
    L('name_loop');A(0xbd,'line');eq(0x9b,'name_end');M(0xe0,12);branch_if(0xb0,'badname')
    M(0xc9,ord('a'));R(0x90,'upper');M(0xc9,ord('z')+1);R(0xb0,'upper');M(0x29,0xdf)
    L('upper');store('char');M(0xc9,ord('.'));R(0xf0,'dotchar')
    M(0xc9,ord('A'));R(0x90,'digit');M(0xc9,ord('Z')+1);R(0x90,'alnum')
    L('digit');M(0xc9,ord('0'));branch_if(0x90,'badname');M(0xc9,ord('9')+1);branch_if(0xb0,'badname');M(0xe0,0);branch_if(0xf0,'badname')
    L('alnum');load('dot');R(0xd0,'ext');A(0xee,'basecount');load('basecount');M(0xc9,9);branch_if(0xb0,'badname');jmp('savechar')
    L('ext');A(0xee,'extcount');load('extcount');M(0xc9,4);branch_if(0xb0,'badname');jmp('savechar')
    L('dotchar');M(0xe0,0);branch_if(0xf0,'badname');load('dot');branch_if(0xd0,'badname');setb('dot',1)
    L('savechar');load('char');A(0x9d,'name');E(0xe8);jmp('name_loop')
    L('name_end');M(0xe0,0);branch_if(0xf0,'badname');load('dot');R(0xf0,'askdrive');load('extcount');branch_if(0xf0,'badname')
    L('askdrive');say('Source drive 1-4 or 8?\n' if export else 'DESTINATION  /  D2 D3 D4 D8  (DIGIT)\n' if interactive_import else 'Destination drive 2-4 or 8?\n');get_line();load('line',1);M(0xc9,0x9b);branch_if(0xd0,'badname');load('line');M(0xc9,ord('1' if export else '2'));branch_if(0x90,'badname');M(0xc9,ord('8'));R(0xf0,'drive_ok');M(0xc9,ord('5'));branch_if(0xb0,'badname');L('drive_ok');store('spec',1)
    L('make_spec');prefix=13 if sync else 3
    M(0xa2,0);L('spec_loop');A(0xbd,'name');R(0xf0,'spec_end');A(0x9d,'spec',prefix);E(0xe8);jmp('spec_loop');L('spec_end');M(0xa9,0x9b);A(0x9d,'spec',prefix)
    if export:
        open_file(4);require();setb('opened',1)
        setb('session',1);xfer(0x63,13,'name',True);require();jsr('progress_start')
        L('copy');setb(I+2,7);addr(I+4,'packet_data');word(I+8,128);jsr('cio');M(0xc9,136);R(0xf0,'eof');require();setb('eof_flag',0);jmp('got')
        L('eof');setb('eof_flag',1)
        L('got');load(I+9);branch_if(0xd0,'protocol');load(I+8);M(0xc9,129);branch_if(0xb0,'protocol');store('packet');load('packet');branch_if(0xf0,'zero_read')
        # Clear unused bytes to make SIO retries deterministic.
        E(0xaa);M(0xa9,0);L('pad');M(0xe0,128);R(0xf0,'send');A(0x9d,'packet_data');E(0xe8);jmp('pad')
        L('send');xfer(0x64,130,'packet',True,'block');require();jsr('progress_block');jsr('next');require();load('eof_flag');branch_if(0xf0,'copy');jmp('done')
        L('zero_read');load('eof_flag');branch_if(0xf0,'protocol');jmp('done')
    else:
        # Probe first. A missing file can be created; an existing file needs explicit consent.
        open_file(4);eq(1,'exists');M(0xc9,170);branch_if(0xd0,'fail');close() # clean IOCB after failed OPEN
        L('start_import')
        if interactive_import:jsr('find_size')
        setb('session',1);xfer(0x61,13,'name',True);require()
        open_file(8);require();setb('opened',1);setb('created',1);jsr('progress_start')
        L('copy');xfer(0x62,130,'packet',aux='block');require();load('packet',1);branch_if(0xd0,'protocol');load('packet');M(0xc9,129);branch_if(0xb0,'protocol');eq(0,'done')
        store(I+8);setb(I+9,0);setb(I+2,11);addr(I+4,'packet_data');jsr('cio');require();load(I+8);A(0xcd,'packet');branch_if(0xd0,'protocol');load(I+9);branch_if(0xd0,'protocol');jsr('progress_block');jsr('next');require();jmp('copy')
        L('exists');close();require()
        if sync:
            say('Existing file retained.\n');jmp('sync_advance')
        L('confirm')
        if interactive_import:
            say('FILE EXISTS  /  OVERWRITE?\n'+ui.console_text(ui.options('Y YES   N NO   RETURN CANCEL'))+'\n')
        else:
            say('Destination exists. Overwrite Y/[N]?\n')
        get_line()
        load('line');eq(0x9b,'declined') # RETURN alone is No
        load('line',1);M(0xc9,0x9b);branch_if(0xd0,'confirm')
        load('line');M(0x29,0xdf);eq(ord('Y'),'start_import');eq(ord('N'),'declined');jmp('confirm')
        L('declined');say('Cancelled. Original file retained.\n');E(0x60)
    L('done');close();require();setb('opened',0);finish(True);require();setb('session',0);jsr('progress_done')
    if interactive_import:
        say('TRANSFER COMPLETE  /  REBOOTING...\n')
        # Allow the completed bar to be seen for 60 frames, including clock wrap.
        M(0xa2,60);L('frame');load(0x14);L('wait');A(0xcd,0x14);R(0xf0,'wait')
        E(0xca);R(0xd0,'frame');jmp(0xe477)  # OS COLDSV, same as REBOOT
    else:
        say('Transfer complete.\n')
    if sync:
        setb('created',0);setb('progress_active',0)
        L('sync_advance');A(0xee,'listing');R(0xd0,'sync_again');A(0xee,'listing',1);L('sync_again');jmp('sync_next')
        L('sync_done');say('Synchronisation complete.\n')
    E(0x60)
    L('badname');say('Invalid name/drive, or cancelled.\n');E(0x60)
    L('protocol');setb('status',255);jmp('fail')
    L('fail');load('status');store('errorcode');load('opened');R(0xf0,'no_close');close();L('no_close');load('session');R(0xf0,'no_abort');finish(False);L('no_abort');load('progress_active');R(0xf0,'fail_text');say('\n');L('fail_text')
    say('Transfer failed. Status (hex): ');load('errorcode');E(0x4a,0x4a,0x4a,0x4a);jsr('hex');load('errorcode');M(0x29,15);jsr('hex');say('\n')
    if not export:
        load('created');R(0xf0,'quit');say('Destination may be incomplete.\nRestore backup before retrying.\n')
    else:say('Check TRANSFER for destination or TMP.\n')
    L('quit');E(0x60)
    L('reset_bar');M(0xa2,0);M(0xa9,ord(ui.EMPTY));L('reset_cell');A(0x9d,'bar');E(0xe8);M(0xe0,ui.BAR_WIDTH);R(0xd0,'reset_cell');E(0x60)
    L('progress_start');setb('progress_active',1)
    if sync:
        setb('block',0);setb('block',0,1);setb('marker',15)
        for i in range(7):setb('digits',ord('0'),i)
        jsr('reset_bar')
        for i,v in enumerate(b'COPY'):setb('progress_line',v,i)
    printbuf('progress_line',line_length);E(0x60)
    L('progress_block');load('packet');store('count')
    # Decimal counter: at most 128 increments per accepted block; no BCD mode.
    L('count_byte');M(0xa2,6)
    L('carry_digit');A(0xbd,'digits');M(0xc9,ord('9'));R(0xd0,'increment_digit')
    M(0xa9,ord('0'));A(0x9d,'digits');E(0xca);R(0x10,'carry_digit');jmp('count_next')
    L('increment_digit');A(0xfe,'digits')
    L('count_next');A(0xce,'count');R(0xd0,'count_byte')
    if interactive_import:
        load('known');R(0xf0,'activity');jsr('scaled_progress');jmp('progress_redraw')
        L('activity')
    load('marker');E(0xaa);M(0xa9,ord(ui.EMPTY));A(0x9d,'bar')
    A(0xee,'marker');load('marker');M(0x29,15);store('marker');E(0xaa);M(0xa9,full);A(0x9d,'bar')
    jmp('progress_redraw')
    L('progress_done');M(0xa2,0);M(0xa9,full);L('fill_bar');A(0x9d,'bar');E(0xe8);M(0xe0,16);R(0xd0,'fill_bar')
    for i,v in enumerate(b'DONE'):setb('progress_line',v,i)
    jsr('progress_redraw');say('\n');setb('progress_active',0);E(0x60)
    L('progress_redraw');printbuf('cursor_left',line_length);printbuf('progress_line',line_length);E(0x60)
    if interactive_import:
        # Existing $67 list entries include a little-endian 32-bit file size.
        # Query before opening the source. Older firmware / directory errors
        # fall back to the original indeterminate marker and byte counter.
        L('find_size');setb('known',0);setb('filled',0)
        for i in range(3):setb('remainder',0,i)
        setb('lookup',0);setb('lookup',0,1)
        L('lookup_next');xfer(0x67,18,'dir_entry',aux='lookup')
        M(0xc9,1);branch_if(0xd0,'size_unknown')
        load('dir_entry');branch_if(0xd0,'size_unknown')
        M(0xa2,0);L('match_name');A(0xbd,'dir_entry',1);A(0xdd,'name');R(0xd0,'lookup_advance')
        E(0xe8);M(0xe0,13);R(0xd0,'match_name')
        load('dir_entry',17);branch_if(0xd0,'size_unknown')
        for i in range(3):load('dir_entry',14+i);store('total',i)
        load('total');A(0x0d,'total',1);A(0x0d,'total',2);R(0xf0,'size_unknown')
        setb('known',1);E(0x60)
        L('lookup_advance');A(0xee,'lookup');R(0xd0,'lookup_next_jump')
        A(0xee,'lookup',1);load('lookup',1);M(0xc9,4);R(0xb0,'size_unknown')
        L('lookup_next_jump');jmp('lookup_next')
        L('size_unknown');E(0x60)
        # Accumulate 16 * accepted bytes, subtract total once per filled cell.
        # 24-bit math is safe for the protocol's maximum 8,388,480 bytes.
        # Keep the final cell empty until close and FINISH succeed.
        L('scaled_progress');load('filled');M(0xc9,15);branch_if(0xb0,'scaled_done')
        load('packet');E(0x4a,0x4a,0x4a,0x4a);store('scaled_hi')
        load('packet');E(0x0a,0x0a,0x0a,0x0a,0x18);A(0x6d,'remainder');store('remainder')
        load('scaled_hi');A(0x6d,'remainder',1);store('remainder',1)
        load('remainder',2);M(0x69,0);store('remainder',2)
        L('scaled_compare')
        for i in (2,1,0):
            load('remainder',i);A(0xcd,'total',i);R(0x90,'scaled_done')
            if i: R(0xd0,'scaled_fill')
        L('scaled_fill');E(0x38)
        for i in range(3):
            load('remainder',i);A(0xed,'total',i);store('remainder',i)
        load('filled');E(0xaa);M(0xa9,full);A(0x9d,'bar')
        A(0xee,'filled');load('filled');M(0xc9,15);R(0x90,'scaled_compare')
        L('scaled_done');E(0x60)
    L('next');A(0xee,'block');R(0xd0,'next_ok');A(0xee,'block',1);R(0xd0,'next_ok');M(0xa9,255);store('status');E(0x60);L('next_ok');M(0xa9,1);E(0x60)
    L('open');store(I+10);setb(I+11,0);setb(I+2,3);addr(I+4,'spec');word(I+8,0);jmp('cio')
    L('close');setb(I+2,12);jmp('cio')
    L('cio');M(0xa2,0x10);jsr(CIO);E(0xd8,0x98);store('status');E(0x60)
    L('sio');setb(D,0x6d);setb(D+1,1);setb(D+6,5);setb(D+7,0);jsr(SIO);E(0xd8);load(D+3);store('status');E(0x60)
    L('hex');E(0xaa);A(0xbd,'hextab');store('char');addr(0x344,'char');word(0x348,1);setb(0x342,11);M(0xa2,0);jsr(CIO);E(0xd8,0x60)
    L('hextab');E(*b'0123456789ABCDEF')
    for n,size in [('opened',1),('session',1),('block',2),('zero',2),('finisharg',2),('status',1),('count',1),('created',1),('marker',1),('progress_active',1),('errorcode',1),('basecount',1),('extcount',1),('dot',1),('char',1),('eof_flag',1),('ident',8),('name',13),('line',32)]:L(n);E(*bytes(size))
    if interactive_import:
        for n,size in [('known',1),('filled',1),('lookup',2),('dir_entry',18),('total',3),('remainder',3),('scaled_hi',1)]:L(n);E(*bytes(size))
    L('cursor_left');E(*([0x1e]*line_length))
    L('progress_line');E(*b'COPY [');L('bar');E(*line_template[6:-9]);L('digits');E(*b'0000000 B')
    if sync:
        L('listing');E(0,0);L('entry');E(*bytes(18))
    L('spec');E(*(b'D4:>TRANSFER>' if sync else b'D2:'),*bytes(13));L('packet');E(0,0);L('packet_data');E(*bytes(128))
    for name,data in strings.items():L(name);E(*data)
    code=a.finish();assert BASE+len(code)<0x8000
    return b'\xff\xff'+seg(BASE,code)+seg(0x2e0,bytes([BASE&255,BASE>>8])),a.labels

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('output',type=Path,nargs='?',default=Path('.'));args=p.parse_args();args.output.mkdir(parents=True,exist_ok=True)
    for exp,name in [(False,'IMPORT2.XEX'),(True,'EXPORT2.XEX')]:
        data,_=build(exp);(args.output/name).write_bytes(data);print(name,len(data))
    (args.output/'IMPNEW.XEX').write_bytes((args.output/'IMPORT2.XEX').read_bytes())
    for stem in ('IMPORT2','IMPNEW'):
        (args.output/(stem+'.COM')).write_bytes((args.output/(stem+'.XEX')).read_bytes())
    data,_=build(sync=True);(args.output/'XFERSYNC.XEX').write_bytes(data);print('XFERSYNC.XEX',len(data))
