#include <assert.h>
#include <stdio.h>
#include "../firmware/picohd.h"
static void put(uint8_t *p,uint32_t v){for(unsigned i=0;i<4;i++)p[i]=(uint8_t)(v>>(8*i));}
int main(void){
    uint8_t h[512]={0}; hd_partition p[4]; uint32_t end=512;
    memcpy(h,"PICOHD1",7);put(h+8,1);put(h+12,4);
    for(unsigned i=0;i<4;i++){uint8_t *e=h+16+i*16;uint32_t off=(end+511)&~511u;put(e,off);put(e+4,16776592);put(e+8,i==0);end=off+16776592;}
    assert(hd_parse(h,end,p));assert(p[0].offset==512&&p[3].offset+p[3].length==end);
    assert(!hd_parse(h,end-1,p));assert(!hd_parse(h,(uint64_t)end+1,p));
    h[32]^=1;assert(!hd_parse(h,end,p));h[32]^=1;
    h[40]=1;assert(!hd_parse(h,end,p));h[40]=0;
    h[511]=1;assert(!hd_parse(h,end,p));h[511]=0;
    assert(hd_parse(h,end,p));puts("PICOHD partition table checks passed");
}
