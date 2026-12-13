"""Minimal two-pass 6502 byte emitter for the native SD driver."""
import struct
class ASM:
 def __init__(self,base): self.base=base;self.b=bytearray();self.labels={};self.fix=[]
 def label(self,s): self.labels[s]=self.base+len(self.b)
 def e(self,*v): self.b.extend(v)
 def a(self,op,v,add=0):
  self.e(op)
  if isinstance(v,str):self.fix.append((len(self.b),v,add,'w'));self.e(0,0)
  else:self.b.extend(struct.pack('<H',v+add))
 def i(self,op,v):self.e(op,v&255)
 def lo(self,op,v,hi=False):self.e(op);self.fix.append((len(self.b),v,0,'h' if hi else 'l'));self.e(0)
 def r(self,op,v):self.e(op);self.fix.append((len(self.b),v,0,'r'));self.e(0)
 def finish(self):
  for p,n,d,t in self.fix:
   v=self.labels[n]+d
   if t=='w':self.b[p:p+2]=struct.pack('<H',v)
   elif t=='r':
    v-=self.base+p+1;assert -128<=v<128;self.b[p]=v&255
   else:self.b[p]=(v>>8 if t=='h' else v)&255
  return bytes(self.b)
def seg(a,b):return struct.pack('<HH',a,a+len(b)-1)+b
