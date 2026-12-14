"""Conservative BW-DOS 2.0 image writer: changes are an in-memory sector overlay.
No media writes. See BW-DOS 1.5 manual, Disk Format pp.121-126.
"""
from datetime import datetime
from bwdos_read import Volume,le
from pc_download import safe_name

LIMIT=8*1024*1024
def putle(b,o,v,n=2):b[o:o+n]=v.to_bytes(n,"little")

class Writer:
    def __init__(self,vol):
        self.base=vol;self.ss=vol.ss;self.total=vol.sectors;self.root=vol.root
        self.changes={};self.boot=bytearray(vol.sector(1))
        if self.boot[7]!=0x80 or self.boot[32]!=0x20:raise ValueError("Writer supports BW-DOS format $20 only")
        self.bstart=le(self.boot,16);self.bn=self.boot[15]
        if self.bstart<4 or self.bn!=(self.total+1+8*self.ss-1)//(8*self.ss) or self.bstart+self.bn-1>self.total:
            raise ValueError("Unexpected bitmap geometry")
        self.bitmap=bytearray(b"".join(vol.sector(i) for i in range(self.bstart,self.bstart+self.bn)))
        self.validate()
    def sector(self,n):
        return self.changes[n] if n in self.changes else self.base.sector(n)
    def set(self,n,b):
        if not 1<=n<=self.total or len(b)!=(128 if n<=3 else self.ss):raise ValueError("Sector boundary")
        if n in (2,3):raise ValueError("Boot code protected")
        self.changes[n]=bytes(b)
    def free(self,n):return bool(self.bitmap[n//8]&(128>>(n%8)))
    def mark(self,n,free):
        m=128>>(n%8)
        if free:self.bitmap[n//8]|=m
        else:self.bitmap[n//8]&=255^m
    def alloc(self):
        for n in range(4,self.total+1):
            if self.free(n):
                self.mark(n,False);return n
        raise ValueError("Disk full; original file preserved")
    def chain(self,first,size,holes=False):
        maps=[];data=[];seen=set();count=(size+self.ss-1)//self.ss;prev=0;cur=first
        # Empty files may still own an empty map.
        if not count and not cur:return maps,data
        while cur:
            if not 4<=cur<=self.total or cur in seen:raise ValueError("Invalid sector map")
            seen.add(cur);maps.append(cur);b=self.sector(cur)
            if le(b,2)!=prev:raise ValueError("Map backlink")
            for off in range(4,self.ss,2):
                n=le(b,off)
                if len(data)>=count:
                    if n:raise ValueError("Nonempty map tail")
                    continue
                if n==0:
                    if not holes:raise ValueError("Sparse directory")
                elif not 4<=n<=self.total or n in seen:raise ValueError("Repeated/out-of-range sector")
                else:seen.add(n)
                data.append(n)
            prev,cur=cur,le(b,0)
            if len(data)>=count and cur:raise ValueError("Extra map sectors")
        if len(data)!=count:raise ValueError("Truncated map")
        return maps,data
    def directory(self,m):
        if not 4<=m<=self.total:raise ValueError("Directory map")
        first=le(self.sector(m),4)
        if not 4<=first<=self.total:raise ValueError("Directory data")
        size=le(self.sector(first),3,3)
        if not 23<=size<=32768 or size%23:raise ValueError("Unsupported directory size")
        maps,ds=self.chain(m,size)
        buf=bytearray(b"".join(self.sector(n) for n in ds)[:size])
        if buf[0]&40!=40:raise ValueError("Invalid directory header")
        return maps,ds,buf
    def validate(self):
        owned={0,1,2,3,*range(self.bstart,self.bstart+self.bn)}
        def claim(nums):
            for n in nums:
                if not n:continue
                if n in owned or self.free(n):raise ValueError("Cross-linked or free allocated sector")
                owned.add(n)
        def walk(m,parent,depth=0):
            if depth>32:raise ValueError("Directory nesting limit")
            maps,ds,b=self.directory(m);claim(maps+ds)
            if le(b,1)!=parent:raise ValueError("Directory parent mismatch")
            names=set()
            for o in range(23,len(b),23):
                e=b[o:o+23];f=e[0]
                if not f:break
                if f&16 or not f&8:continue
                name=bytes(e[6:17])
                if name in names:raise ValueError("Duplicate filename")
                names.add(name);ptr=le(e,1)
                if f&32:walk(ptr,m,depth+1)
                else:
                    if le(e,3,3)>LIMIT:raise ValueError("Unsupported file length")
                    a,d=self.chain(ptr,le(e,3,3),True);claim(a+d)
        walk(self.root,0)
        for n in owned:
            if self.free(n):raise ValueError("Reserved sector marked free")
        free=sum(self.free(n) for n in range(1,self.total+1))
        if free!=le(self.boot,13):raise ValueError("Free count mismatch")
        # Reject orphan allocations rather than silently repair an unknown layout.
        if any(not self.free(n) and n not in owned for n in range(1,self.total)):
            # Original BW-DOS A/B reserve the final sector; never reclaim it.
            raise ValueError("Unreferenced allocated sectors; run CHKDSK first")
        return free
    def find(self,b,name):
        packed=self.pack(name)
        for o in range(23,len(b),23):
            f=b[o]
            if not f:break
            if f&8 and not f&16 and b[o+6:o+17]==packed:return o
        return None
    @staticmethod
    def pack(name):
        name=safe_name(name);base,_,ext=name.partition(".")
        return base.encode().ljust(8,b" ")+ext.encode().ljust(3,b" ")
    def path(self,parts):
        m=self.root
        for name in parts:
            _,_,b=self.directory(m);o=self.find(b,name)
            if o is None or not b[o]&32:raise ValueError("Directory not found")
            if b[o]&1:raise PermissionError("Protected directory")
            m=le(b,o+1)
        return m
    def maps(self,maps,data):
        slots=(self.ss-4)//2
        needed=max(1,(len(data)+slots-1)//slots)
        while len(maps)<needed:maps.append(self.alloc())
        if len(maps)!=needed:raise ValueError("Unexpected map length")
        for i,n in enumerate(maps):
            b=bytearray(self.ss);putle(b,0,maps[i+1] if i+1<len(maps) else 0);putle(b,2,maps[i-1] if i else 0)
            for j,v in enumerate(data[i*slots:(i+1)*slots]):putle(b,4+2*j,v)
            self.set(n,b)
    def directory_save(self,maps,ds,b):
        putle(b,3,len(b),3)
        while len(ds)<(len(b)+self.ss-1)//self.ss:ds.append(self.alloc())
        self.maps(maps,ds)
        for i,n in enumerate(ds):self.set(n,bytes(b[i*self.ss:(i+1)*self.ss]).ljust(self.ss,b"\0"))
    def finish(self):
        putle(self.boot,13,sum(self.free(n) for n in range(1,self.total+1)))
        # Restart allocation searches conservatively; increment media sequence.
        putle(self.boot,18,2);putle(self.boot,20,2);self.boot[38]=(self.boot[38]+1)&255
        self.set(1,self.boot)
        for i in range(self.bn):self.set(self.bstart+i,self.bitmap[i*self.ss:(i+1)*self.ss])
        self.validate()
    def add(self,parts,name,data,overwrite=False):
        """Create/replace one file. On exception discard this Writer instance."""
        if len(data)>LIMIT:raise ValueError("File exceeds BW-DOS limit")
        name=safe_name(name);m=self.path(parts);maps,ds,b=self.directory(m);o=self.find(b,name)
        old=[]
        if o is not None:
            if not overwrite:raise FileExistsError(name)
            if b[o]&33:raise PermissionError("Protected file or directory")
            if le(b,o+1)==le(self.boot,40):raise PermissionError("Boot file protected")
            a,d=self.chain(le(b,o+1),le(b,o+3,3),True);old=a+[n for n in d if n]
        else:
            o=next((i for i in range(23,len(b),23) if not b[i] or b[i]&16),len(b))
            if o==len(b):b.extend(bytes(23))
            elif not b[o]:b[o:]=bytes(len(b)-o)
        blocks=[]
        for i in range(0,len(data),self.ss):
            n=self.alloc();blocks.append(n);self.set(n,data[i:i+self.ss].ljust(self.ss,b"\0"))
        newmaps=[];self.maps(newmaps,blocks)
        e=bytearray(23);e[0]=8;putle(e,1,newmaps[0]);putle(e,3,len(data),3);e[6:17]=self.pack(name)
        now=datetime.now();e[17:23]=bytes((now.day,now.month,now.year%100,now.hour,now.minute,now.second))
        b[o:o+23]=e;self.directory_save(maps,ds,b)
        for n in old:self.mark(n,True)
        self.finish()
        check=Volume(self.sector,self.total,self.ss)
        entry=next(e for e in check.resolve(parts) if e.name==name)
        if b"".join(check.file(entry))!=data:raise ValueError("File verification failed")
    def delta(self):
        return {n:(self.base.sector(n),v) for n,v in self.changes.items() if self.base.sector(n)!=v}
