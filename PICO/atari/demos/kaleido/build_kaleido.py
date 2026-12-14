"""KALEIDO V1.0, original 6502 homage to Li-Chen Wang's 1976 Dazzler demo.
Build: python build_kaleido.py KALEIDO.XEX (Python 3, no dependencies).
"""
import struct, sys
from pathlib import Path

class ASM:
    def __init__(self,base): self.base=base; self.b=bytearray(); self.labels={}; self.fix=[]
    def label(self,s): self.labels[s]=self.base+len(self.b)
    def e(self,*v): self.b.extend(v)
    def i(self,op,v): self.e(op,v&255)
    def a(self,op,v,add=0):
        self.e(op)
        if isinstance(v,str): self.fix.append((len(self.b),v,add,'w')); self.e(0,0)
        else: self.b.extend(struct.pack('<H',v+add))
    def r(self,op,v): self.e(op); self.fix.append((len(self.b),v,0,'r')); self.e(0)
    def finish(self):
        for p,n,d,t in self.fix:
            v=self.labels[n]+d
            if t=='w': self.b[p:p+2]=struct.pack('<H',v)
            else:
                v-=self.base+p+1; assert -128<=v<128,(n,v); self.b[p]=v&255
        return bytes(self.b)

def seg(addr,data): return struct.pack('<HH',addr,addr+len(data)-1)+data
BASE=0x4000; DL=0x5000; SCREEN=0x6000; TX=0x6a00; TY=0x6b00

def build():
    a=ASM(BASE); e=a.e; i=a.i; m=a.a; r=a.r; L=a.label
    def setb(addr,v): i(0xa9,v);m(0x8d,addr)
    def load(addr): m(0xad,addr)
    def store(addr): m(0x8d,addr)
    def call(s): m(0x20,s)
    def jump(s): m(0x4c,s)
    def far(op,s): e(op^0x20,3);jump(s)
    e(0xd8)
    for p in (559,560,561,623,77,764): load(p);store('save'+str(p))
    i(0xa2,8);L('savepal');m(0xbd,704);m(0x9d,'savedpal');e(0xca);r(0x10,'savepal')
    setb(559,0);setb(0xd400,0);call('clear');setb(560,DL&255);setb(561,DL>>8);setb(623,0x80)
    i(0xa2,8);L('pal');m(0xbd,'palette');m(0x9d,704);e(0xca);r(0x10,'pal')
    setb(559,0x22);setb(764,255);setb('lastcon',7);setb('paused',0)
    L('loop');call('vwait');setb(77,0)
    load(764);i(0xc9,28);far(0xf0,'exit')
    load(0xd01f);i(0x29,7);store('con');i(0x29,1);far(0xf0,'exit')
    load('con');m(0xcd,'lastcon');r(0xf0,'controls_done');store('lastcon')
    i(0x29,2);r(0xd0,'notselect');load('paused');i(0x49,1);store('paused')
    L('notselect');load('con');i(0x29,4);r(0xd0,'controls_done');call('clear')
    L('controls_done');load('paused');r(0xd0,'loop');call('step');call('step');jump('loop')
    L('exit');setb(559,0);setb(0xd400,0)
    for p in (560,561,623,77):load('save'+str(p));store(p)
    i(0xa2,8);L('restorepal');m(0xbd,'savedpal');m(0x9d,704);e(0xca);r(0x10,'restorepal')
    load('save559');store(559);setb(764,255);call('vwait');e(0x60)
    L('vwait');load(20);L('wait');m(0xcd,20);r(0xf0,'wait');e(0x60)
    L('clear');i(0xa2,0);L('clearloop');i(0xa9,0)
    for p in range(SCREEN,SCREEN+2560,256):m(0x9d,p)
    i(0xa9,255);m(0x9d,TX);m(0x9d,TY);e(0xe8);r(0xd0,'clearloop')
    for k in ('pos','duration'):setb(k,0)
    for k in ('wx','wy'):load(0xd20a);i(0x29,63);store(k)
    e(0x60)
    L('step');m(0xae,'pos');m(0xbd,TX);i(0xc9,255);r(0xf0,'newpoint');store('px');m(0xbd,TY);store('py');setb('color',0);call('draw')
    L('newpoint');load('duration');r(0xd0,'keepdir');load(0xd20a);i(0x29,7);e(0xaa);m(0xbd,'dxs');store('dx');m(0xbd,'dys');store('dy');load(0xd20a);i(0x29,15);e(0x18);i(0x69,4);store('duration')
    L('keepdir');m(0xce,'duration');load('wx');e(0x18);m(0x6d,'dx');i(0x29,63);store('wx');i(0xc9,32);r(0x90,'foldx');i(0x49,63);L('foldx');store('px')
    load('wy');e(0x18);m(0x6d,'dy');i(0x29,63);store('wy');i(0xc9,32);r(0x90,'foldy');i(0x49,63);L('foldy');store('py')
    m(0xae,'pos');load('px');m(0x9d,TX);load('py');m(0x9d,TY)
    load('pos');e(0x4a,0x4a,0x4a);i(0x29,7);e(0x18);i(0x69,1);store('color');call('draw');m(0xee,'pos');e(0x60)
    L('draw');load('color');e(0x0a,0x0a,0x0a,0x0a);store('colorhi');call('quad');call('swap');call('quad');call('swap');e(0x60)
    L('swap');load('px');e(0xaa);load('py');store('px');e(0x8a);store('py');e(0x60)
    L('quad');m(0xae,'px');m(0xac,'py');call('plot');load('px');i(0x49,63);e(0xaa);m(0xac,'py');call('plot');m(0xae,'px');load('py');i(0x49,63);e(0xa8);call('plot');load('px');i(0x49,63);e(0xaa);load('py');i(0x49,63);e(0xa8);call('plot');e(0x60)
    L('plot');m(0xb9,'rowlo');m(0x8d,'readpix',1);m(0x8d,'writepix',1);m(0xb9,'rowhi');m(0x8d,'readpix',2);m(0x8d,'writepix',2);e(0x8a,0x4a,0xa8)
    L('readpix');m(0xb9,0xffff);r(0xb0,'odd');i(0x29,15);m(0x0d,'colorhi');jump('writepix');L('odd');i(0x29,240);m(0x0d,'color');L('writepix');m(0x99,0xffff);e(0x60)
    for p in (559,560,561,623,77,764):L('save'+str(p));e(0)
    L('savedpal');e(*bytes(9));L('palette');e(0x00,0x36,0x48,0x1e,0xc8,0x96,0xb8,0x6a,0x0e)
    L('dxs');e(1,1,0,255,255,255,0,1);L('dys');e(0,1,1,1,0,255,255,255)
    for k in ('con','lastcon','paused','pos','duration','wx','wy','dx','dy','px','py','color','colorhi'):L(k);e(0)
    for k,shift in [('rowlo',0),('rowhi',8)]:L(k);e(*[((SCREEN+y*40+4)>>shift)&255 for y in range(64)])
    code=a.finish();assert BASE+len(code)<=DL
    dl=bytearray([0x70,0x70,0x70])
    for y in range(64):
        p=SCREEN+40*y
        for _ in range(3):dl.extend([0x4f,p&255,p>>8])
    dl.extend([0x41,DL&255,DL>>8]);assert len(dl)<1024
    return b'\xff\xff'+seg(BASE,code)+seg(DL,dl)+seg(0x2e0,struct.pack('<H',BASE)),a.labels

if __name__=='__main__':
    path=Path(sys.argv[1] if len(sys.argv)>1 else 'KALEIDO.XEX');data,_=build();path.write_bytes(data);print(path,len(data),'bytes')
