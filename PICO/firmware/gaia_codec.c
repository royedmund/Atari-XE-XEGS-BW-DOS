#include "gaia_codec.h"
#include <string.h>
uint8_t gaia_checksum(const uint8_t *p,size_t n){unsigned s=0;while(n--)s+=*p++;return (uint8_t)((0u-s)&127u);}
static bool device_valid(uint8_t d){return d>=0x10&&d<=0x1f;}
static bool data7(const uint8_t *p,size_t n){while(n--)if(*p++>127)return false;return true;}
bool gaia_block(unsigned block,uint8_t a[4],uint8_t s[4]){if(block>3)return false; a[0]=0x10;a[1]=0;a[2]=(uint8_t)block;a[3]=0;s[0]=s[1]=s[2]=0;s[3]=block?0x3e:0x3d;return true;}
size_t gaia_identity_request(uint8_t out[6]){const uint8_t p[]={0xf0,0x7e,0x7f,6,1,0xf7};memcpy(out,p,sizeof p);return sizeof p;}
bool gaia_identity_reply(const uint8_t *p,size_t n,uint8_t *d){const uint8_t family[]={6,2,0x41,0x41,2,0,0};if(n!=15||p[0]!=0xf0||p[1]!=0x7e||!device_valid(p[2])||memcmp(p+3,family,sizeof family)||!data7(p+10,4)||p[14]!=0xf7)return false;*d=p[2];return true;}
static void header(uint8_t *p,uint8_t d,uint8_t cmd){const uint8_t h[]={0xf0,0x41,0,0,0,0x41,0};memcpy(p,h,7);p[2]=d;p[6]=cmd;}
size_t gaia_read_block(uint8_t d,unsigned block,uint8_t out[17]){uint8_t a[4],s[4];if(!device_valid(d)||!gaia_block(block,a,s))return 0;header(out,d,0x11);memcpy(out+7,a,4);memcpy(out+11,s,4);out[15]=gaia_checksum(out+7,8);out[16]=0xf7;return 17;}
bool gaia_decode_range(const uint8_t *p,size_t n,uint8_t d,unsigned offset,unsigned size,uint8_t *out){
    uint8_t h[7];header(h,d,0x12);
    if(!device_valid(d)||!size||offset>=GAIA_DUMP_SPAN||size>GAIA_DUMP_SPAN-offset||n!=(size_t)size+13||
       memcmp(p,h,7)||p[7]!=0x10||p[8]!=0||p[9]!=offset/128||p[10]!=offset%128||
       !data7(p+7,n-8)||p[n-1]!=0xf7||gaia_checksum(p+7,n-9)!=p[n-2])return false;
    memcpy(out,p+11,size);return true;
}
bool gaia_decode_block(const uint8_t *p,size_t n,uint8_t d,unsigned block,uint8_t *out,size_t cap){uint8_t a[4],s[4],h[7];if(!device_valid(d)||!gaia_block(block,a,s)||cap<s[3]||n!=(size_t)s[3]+13)return false;header(h,d,0x12);if(memcmp(p,h,7)||memcmp(p+7,a,4)||!data7(p+7,n-8)||p[n-1]!=0xf7||gaia_checksum(p+7,n-9)!=p[n-2])return false;memcpy(out,p+11,s[3]);return true;}
size_t gaia_set_tone(uint8_t d,unsigned tone,unsigned offset,unsigned value,uint8_t out[14]){
 if(!device_valid(d)||tone<1||tone>3)return 0;
 unsigned lo=0,hi=127;switch(offset){case 0:hi=6;break;case 1:hi=2;break;case 3:lo=40;hi=88;break;case 4:lo=14;hi=114;break;case 5:case 6:case 7:case 8:case 0x0c:case 0x0f:case 0x10:case 0x11:case 0x12:case 0x13:case 0x15:case 0x17:case 0x18:case 0x19:case 0x1a:case 0x1b:case 0x1d:case 0x20:break;case 0x0a:hi=4;break;case 0x0b:hi=1;break;case 0x1c:hi=5;break;default:return 0;}if(value<lo||value>hi)return 0;
 header(out,d,0x12);out[7]=0x10;out[8]=0;out[9]=(uint8_t)tone;out[10]=(uint8_t)offset;out[11]=(uint8_t)value;out[12]=gaia_checksum(out+7,5);out[13]=0xf7;return 14;
}
size_t gaia_usb_encode(const uint8_t *p,size_t n,unsigned cable,uint8_t *out,size_t cap){if(cable>15||n<2||n>GAIA_MSG_MAX||p[0]!=0xf0||p[n-1]!=0xf7||!data7(p+1,n-2)||cap<4*((n+2)/3))return 0;size_t count=0;while(n){size_t k=n>3?3:n;uint8_t *q=out+4*count++;q[0]=(uint8_t)((cable<<4)|(n>3?4:4+k));q[1]=q[2]=q[3]=0;memcpy(q+1,p,k);p+=k;n-=k;}return count;}
int gaia_usb_feed(gaia_rx *rx,const uint8_t p[4],unsigned cable){
    if(cable>15||(p[0]>>4)!=cable)return 0;
    unsigned cin=p[0]&15;
    if(cin<4||cin>7)return 0;
    bool abandoned=false;
    /* A fresh F0 is a synchronization boundary, even after a lost EOX. */
    if(p[1]==0xf0){abandoned=rx->active;rx->active=false;rx->len=0;}
    else if(!rx->active)return 0;
    unsigned count=cin==4?3:cin-4;bool end=cin!=4;
    for(unsigned i=1;i<=count;i++){
        uint8_t b=p[i];
        if(b==0xf0&&!rx->active){rx->active=true;rx->len=0;}
        else if(!rx->active||b==0xf0||(b>=128&&!(b==0xf7&&end&&i==count)))goto bad;
        if(rx->len==sizeof rx->bytes)goto bad;
        rx->bytes[rx->len++]=b;
    }
    if(end){if(p[count]!=0xf7)goto bad;rx->active=false;return 1;}
    return abandoned?-1:0;
bad:rx->active=false;rx->len=0;return -1;
}

/* Full temporary patch RQ1, independently verified against Roland's example
 * and Grauw's documented broadcast request. No DT1 is transmitted. */
size_t gaia_dump_request(uint8_t out[17]){
    header(out,0x7f,0x11);
    const uint8_t as[]={0x10,0,0,0,0,0,0x1d,0};
    memcpy(out+7,as,sizeof as);out[15]=gaia_checksum(as,sizeof as);out[16]=0xf7;
    return 17;
}
bool gaia_dump_layout(unsigned index,unsigned *offset,unsigned *size){
    static const uint8_t pages[]={0,1,2,3,4,6,8,10,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28};
    static const uint8_t sizes[]={61,62,62,62,129,81,81,81,8,66,66,66,66,66,66,66,66,66,66,66,66,66,66,66,66};
    if(index>=GAIA_DUMP_BLOCKS)return false;
    *offset=pages[index]*128u;*size=sizes[index];return true;
}
static bool marked(const gaia_dump *d,unsigned i){return (d->seen[i/8]&(1u<<(i%8)))!=0;}
static void sat(uint8_t *p){if(*p<255)++*p;}
bool gaia_dump_accept(gaia_dump *d,const uint8_t *p,size_t n,uint8_t device){
    uint8_t h[7];header(h,device,0x12);
    if(!device_valid(device)||n<14||n>269||memcmp(p,h,7)||p[7]!=0x10||p[8]!=0||
       !data7(p+7,n-8)||p[n-1]!=0xf7||gaia_checksum(p+7,n-9)!=p[n-2])goto invalid;
    unsigned start=p[9]*128u+p[10],len=(unsigned)n-13;
    for(unsigned b=0;b<GAIA_DUMP_BLOCKS;b++){
        unsigned off,size;gaia_dump_layout(b,&off,&size);
        if(start<off||start>=off+size||len>off+size-start)continue;
        /* Reject conflicting duplicate bytes atomically; accept identical repeats. */
        for(unsigned i=0;i<len;i++)if(marked(d,start+i)&&d->data[start+i]!=p[11+i])goto invalid;
        unsigned old=d->coverage[b];
        for(unsigned i=0;i<len;i++){
            unsigned pos=start+i;if(marked(d,pos))continue;
            d->seen[pos/8]|=(uint8_t)(1u<<(pos%8));d->data[pos]=p[11+i];d->coverage[b]++;d->bytes++;
        }
        if(old<size&&d->coverage[b]==size)d->complete++;
        d->checksum[b]=p[n-2];sat(&d->valid);return true;
    }
invalid:
    sat(&d->rejected);return false;
}
void gaia_dump_summary(const gaia_dump *d,uint8_t reason,uint8_t out[GAIA_DUMP_SUMMARY]){
    out[0]=d->complete;out[1]=d->valid;out[2]=d->rejected;out[3]=reason;
    out[4]=(uint8_t)d->bytes;out[5]=(uint8_t)(d->bytes>>8);
    memcpy(out+6,d->coverage,GAIA_DUMP_BLOCKS);
    memcpy(out+31,d->checksum,GAIA_DUMP_BLOCKS);
}

/* Small RQ1 reads stay within the documented sparse patch layout. */
bool gaia_dump_missing(const gaia_dump *d,unsigned from,unsigned *offset,unsigned *size){
    for(unsigned b=0;b<GAIA_DUMP_BLOCKS;b++){
        unsigned off,n;gaia_dump_layout(b,&off,&n);
        unsigned end=off+n;
        if(from>off)off=from;
        while(off<end&&marked(d,off))off++;
        if(off>=end)continue;
        *offset=off;unsigned k=0;
        while(off+k<end&&k<16&&!marked(d,off+k))k++;
        *size=k;return true;
    }
    return false;
}
bool gaia_dump_covered(const gaia_dump *d,unsigned off,unsigned size){
    if(off>=GAIA_DUMP_SPAN||size>GAIA_DUMP_SPAN-off)return false;
    for(unsigned i=0;i<size;i++)if(!marked(d,off+i))return false;
    return true;
}
size_t gaia_dump_range(unsigned off,unsigned size,uint8_t out[17]){
    if(!size||size>16)return 0;
    for(unsigned b=0;b<GAIA_DUMP_BLOCKS;b++){
        unsigned start,n;gaia_dump_layout(b,&start,&n);
        if(off<start||off>=start+n||size>start+n-off)continue;
        header(out,0x7f,0x11);
        const uint8_t as[]={0x10,0,(uint8_t)(off/128),(uint8_t)(off%128),0,0,0,(uint8_t)size};
        memcpy(out+7,as,sizeof as);out[15]=gaia_checksum(as,sizeof as);out[16]=0xf7;
        return 17;
    }
    return 0;
}
