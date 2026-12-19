"""Instruction-level editor test with a mocked Pico; not a live SH-01."""
import struct
from test_gaia_view import CPU as ViewCPU
from build_gaia_view import build,BASE,CH,EDIT_REPLY as REPLY,BITMAP,EDIT_OFFSETS
from test_gaia_view import expected_graph

class CPU(ViewCPU):
    def __init__(self,library=False,studio=False):
        super().__init__()
        self.m=bytearray(65536);self.pc=0x3000 if library or studio else BASE
        data,self.labels=build(True,library,studio);p=2
        while p<len(data):
            s,e=struct.unpack_from('<HH',data,p);p+=4;n=e-s+1
            assert e<0xa000
            self.m[s:e+1]=data[p:p+n];p+=n
        self.m[CH]=255
        for p,v in zip(self.regs,self.saved):self.m[p]=v
        self.tones=[bytearray(62) for _ in range(3)]
        for i,t in enumerate(self.tones):
            t[0]=i;t[12]=64;t[15]=56;t[21]=116;t[29]=46
            t[0x10:0x14]=bytes([32,64,96,80]);t[0x17:0x1b]=bytes([(i+1)*32,48,72,96])
        self.original=[t[:] for t in self.tones];self.undo=None
        self.panel_redraws=[];self.edits=[];self.fail_edit=False;self.old_fw=False;self.reject_edit=False;self.nak_edit=False;self.nak_poll=False
    def line(self,row):
        from build_gaia_view import SCREEN
        return ''.join(chr((x&127)+32) for x in self.m[SCREEN+row*40:SCREEN+(row+1)*40])
    def step(self):
        if self.pc==self.labels['reset_panel']:self.panel_redraws.append(self.m[self.labels['panel']])
        op=self.m[self.pc]
        if op in (0x09,0xdd,0xcc):
            self.pc+=1
            if op==0x09:self.a=self.f(self.a|self.byte());return
            v=self.rd(self.word()+(self.x if op==0xdd else 0));a=self.a if op==0xdd else self.y
            self.c=a>=v;self.f(a-v);return
        super().step()
    def sio(self):
        m=self.m;op=m[0x30a];aux=m[0x30b];self.commands.append(op)
        assert m[0x300:0x304]==b'\x6d\x01\x6c\x40'
        assert m[0x308:0x30a]==bytes([76,0])
        m[0x303]=1
        if op==14:
            assert aux==0
            if self.old_fw:m[0x303]=139;return
            r=bytearray(76);r[:5]=b'GSH!\x01';r[5]=3;r[7]=14;r[8]=4;r[10:14]=bytes([0,6,getattr(self,'patch',5),1])
            m[REPLY:REPLY+76]=r;return
        if 0x20<=op<0x47 and self.nak_edit:m[0x303]=139;return
        if 0x20<=op<0x47 and self.reject_edit:
            r=bytearray(76);r[:5]=b'GSH!\x01';r[5]=4;r[7]=op;r[8]=7;r[10:17]=bytes([19,255,op,aux,0,0,2])
            m[REPLY:REPLY+76]=r;return
        if op==0 and self.op>=0x20 and self.nak_poll:m[0x303]=139;return
        if op:
            self.op=op;self.polled=0
            if op==1:self.original=[t[:] for t in self.tones];self.undo=None
            if 0x20<=op<0x47:
                t,f=divmod(op-0x20,13);off=EDIT_OFFSETS[f]
                assert aux<=(6 if f==0 else 127)
                self.edits.append((t,off,aux))
                if not self.fail_edit:
                    self.undo=(t,off,self.tones[t][off]);self.tones[t][off]=aux
            elif op==12:
                assert aux==0
                if self.undo:
                    t,o,v=self.undo;self.tones[t][o]=v;self.undo=None
            elif op==13:
                assert aux==0;self.tones=[t[:] for t in self.original];self.undo=None
            else:assert aux==0
        else:assert aux==0;self.polled+=1
        r=bytearray(76);r[:5]=b'GSH!\x01';r[5]=2 if op else 3;r[6]=0x10;r[7]=self.op
        if self.op==6:r[8]=56;r[10]=25;r[14:16]=b'\x93\x06'
        elif self.op==7:r[8]=61;r[10:22]=b'TEST GAIA   '
        elif 8<=self.op<=10:r[8]=62;r[10:72]=self.tones[self.op-8]
        elif self.op>=0x20 and self.fail_edit:
            r[5]=4 if not op else 2;r[8]=7;r[10:17]=bytes([6,5,2,12,65,64,1])
        m[REPLY:REPLY+76]=r
    def key(self,k):
        self.m[CH]=k;self.step();self.at_key()

if __name__=='__main__':
    c=CPU();c.at_key()
    before=bytes(c.m[BITMAP:BITMAP+3840]);commands=list(c.commands)
    c.key(5);assert c.m[0x230:0x232]==bytes([128,132])
    c.key(5);assert c.m[0x230:0x232]==bytes([0,132])
    assert c.commands==commands and bytes(c.m[BITMAP:BITMAP+3840])==before
    assert 'GAIA EDIT' in c.line(0) and '0.5' in c.line(0) and 'CUTOFF' in c.line(4) and '064' in c.line(4),c.line(4)
    from build_gaia_view import SCREEN
    assert c.panel_redraws==[0,20]
    assert all(x&128 for x in c.m[SCREEN+125:SCREEN+128])
    assert not any(x&128 for x in c.m[SCREEN+135:SCREEN+138])
    assert not c.edits and [x for x in c.commands if x]==[14,1,6,7,8]
    c.key(55);assert c.edits==[(0,12,65)] and '065' in c.line(4),c.line(4)
    assert c.panel_redraws==[0,20], 'cutoff must not redraw ADSR'
    c.key(54);assert c.edits[-1]==(0,12,64)
    c.key(0x0b);assert c.tones[0][12]==65
    c.key(30);assert 'TONE 2' in c.line(2)
    c.key(55);assert c.edits[-1]==(1,12,65)
    c.key(0x28);assert c.tones==c.original and '064' in c.line(4)
    c.key(14);assert 'WAVE' in c.line(4)
    assert all(x&128 for x in c.m[SCREEN+95:SCREEN+103])
    assert not any(x&128 for x in c.m[SCREEN+125:SCREEN+128])
    for _ in range(8):c.key(55)
    assert c.tones[1][0]==6 and c.edits[-1]==(1,0,6)
    c.key(0x28);assert c.tones==c.original
    # Filter attack is field 5. A changed attack must redraw the graph.
    for _ in range(5):c.key(15)
    assert 'FILTER ATTACK' in c.line(4)
    c.panel_redraws.clear()
    for _ in range(4):c.key(55)
    assert c.panel_redraws==[0,0,0,0],c.panel_redraws
    assert c.edits[-1]==(1,0x10,36)
    assert '036' in c.line(4) and c.m[BITMAP:BITMAP+3840]!=expected_graph(2)
    c.key(0x28);assert c.m[BITMAP:BITMAP+3840]==expected_graph(2)
    c.fail_edit=True;c.key(55)
    assert 'EDIT UNCERTAIN' in c.line(8) and not c.m[c.labels['cache']]
    assert 'REASON 006 STAGE 005' in c.line(1),c.line(1)
    assert 'BLOCK 002 OFFSET 012' in c.line(2),c.line(2)
    assert 'EXPECTED 065 ACTUAL 064' in c.line(3),c.line(3)
    assert 'DT1 MAY HAVE REACHED GAIA' in c.line(4),c.line(4)
    prior=c.edits[:];c.key(55);assert c.edits==prior
    c.fail_edit=False;c.key(12);assert 'CUTOFF' in c.line(4)
    c.m[CH]=28;c.run_to();assert c.exited and c.cio==[12,3,11]
    c=CPU();c.old_fw=True;c.at_key()
    assert 'FW 0.6.5 TO 0.6.8 REQUIRED' in c.line(8) and c.commands==[14]
    c.key(55);assert not c.edits
    c.old_fw=False;c.key(12);assert 'CUTOFF' in c.line(4)
    c.reject_edit=True;c.key(55)
    assert 'REASON 019 STAGE 255' in c.line(1),c.line(1)
    assert 'REQUEST OP 033 VALUE 065' in c.line(2),c.line(2)
    assert 'REQUEST REJECTED' in c.line(4) and not c.edits
    c=CPU();c.at_key();c.nak_edit=True;c.key(55)
    assert 'SIO 139 STATE 255' in c.line(1),c.line(1)
    assert 'OP 033 VALUE 065 PHASE 000' in c.line(2),c.line(2)
    assert not c.edits
    c=CPU();c.at_key();c.nak_poll=True;c.key(55)
    assert 'OP 033 VALUE 065 PHASE 001' in c.line(2),c.line(2)
    assert len(c.edits)==1
    c=CPU();c.patch=6;c.at_key();assert c.m[c.labels['cache']]
    c=CPU();c.patch=7;c.at_key();assert c.m[c.labels["cache"]]
    c=CPU();c.patch=8;c.at_key();assert c.m[c.labels["cache"]]
    c=CPU();c.patch=9;c.at_key();assert not c.m[c.labels['cache']]
    print('PASS GAIAEDIT: keys, value bounds, 3-tone cache, undo, restore, graph redraw, uncertain edit lockout, refresh, exit')
