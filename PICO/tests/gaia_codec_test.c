#include "../firmware/gaia_codec.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
int main(void){uint8_t b[280],usb[376],data[62],dev=0;gaia_rx rx={0};
 const uint8_t id[]={0xf0,0x7e,0x10,6,2,0x41,0x41,2,0,0,0,3,0,0,0xf7};
 assert(gaia_identity_reply(id,sizeof id,&dev)&&dev==0x10);assert(!gaia_identity_reply(id,sizeof id-1,&dev));
 assert(gaia_identity_request(b)==6);assert(gaia_usb_encode(b,6,0,usb,sizeof usb)==2&&usb[0]==4&&usb[4]==7);
 assert(gaia_read_block(dev,1,b)==17&&b[15]==0x31);assert(!gaia_read_block(0x7f,1,b));
 assert(gaia_set_tone(dev,1,0,6,b)==14&&b[12]==0x69);assert(!gaia_set_tone(dev,1,0,7,b));assert(!gaia_set_tone(dev,1,2,0,b));assert(!gaia_set_tone(dev,4,0,0,b));
 for(unsigned block=0;block<4;block++){
  uint8_t a[4],s[4];assert(gaia_block(block,a,s));size_t n=s[3]+13;const uint8_t h[]={0xf0,0x41,0x10,0,0,0x41,0x12};memcpy(b,h,7);memcpy(b+7,a,4);for(unsigned i=0;i<s[3];i++)b[11+i]=i;b[n-2]=gaia_checksum(b+7,n-9);b[n-1]=0xf7;
  size_t count=gaia_usb_encode(b,n,1,usb,sizeof usb);assert(count==(n+2)/3);assert(!gaia_usb_encode(b,n,1,usb,4));
  for(size_t i=0;i<count;i++){uint8_t rt[]={0x1f,0xfe,0,0};assert(!gaia_usb_feed(&rx,rt,1));assert(gaia_usb_feed(&rx,usb+i*4,1)==(i+1==count));}
  assert(rx.len==n&&!memcmp(rx.bytes,b,n));assert(gaia_decode_block(rx.bytes,rx.len,dev,block,data,sizeof data));assert(data[s[3]-1]==s[3]-1);b[n-2]^=1;assert(!gaia_decode_block(b,n,dev,block,data,sizeof data));
 }
 const uint8_t start[]={4,0xf0,0x41,0x10}, orphan[]={4,0,0,0};
 assert(gaia_usb_feed(&rx,orphan,0)==0);
 assert(gaia_usb_feed(&rx,start,0)==0);
 size_t k=gaia_usb_encode(id,sizeof id,0,usb,sizeof usb);
 assert(gaia_usb_feed(&rx,usb,0)==-1&&rx.active&&rx.len==3);
 for(size_t i=1;i<k;i++)assert(gaia_usb_feed(&rx,usb+i*4,0)==(i+1==k));
 assert(gaia_identity_reply(rx.bytes,rx.len,&dev));
 assert(gaia_dump_range(128+60,2,b)==17&&b[6]==0x11&&b[9]==1&&b[10]==60&&b[14]==2);
 assert(b[15]==gaia_checksum(b+7,8));
 assert(!gaia_dump_range(62,1,b)&&!gaia_dump_range(128,17,b));
 const uint8_t bad[]={4,0xf0,0x41,0xf7};assert(gaia_usb_feed(&rx,bad,0)==-1);assert(!rx.active);printf("GAIA codec: identity, read requests, validated temporary edits, USB roundtrip and rejection PASS\n");return 0;}
