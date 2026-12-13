#include "midi_desc.h"
#include <string.h>
bool midi_parse_config(const uint8_t *d,uint16_t n,midi_config_t *out){
 memset(out,0,sizeof *out);
 if(n<9||d[0]<9||d[1]!=2||!d[5]||((uint16_t)d[2]+256u*d[3])!=n)return false;
 midi_config_t c={0};c.config=d[5];bool active=false,found=false;uint8_t last=0;
 for(unsigned i=0;i<n;){
  unsigned k=d[i];if(k<2||i+k>n)return false;
  const uint8_t *p=d+i;
  if(p[1]==4){
   if(k<9)return false;
   if(active&&c.out_ep&&c.out_cables&&!found){*out=c;found=true;}
   memset(&c,0,sizeof c);c.config=d[5];c.interface=p[2];
   active=p[3]==0&&p[5]==1&&p[6]==3&&p[7]==0;last=0;
  }else if(p[1]==5){
   if(k<7)return false;
   last=0;
   if(active&&(p[3]&3)==2){
    uint16_t m=p[4]+256u*p[5];
    if(!(p[2]&15)||(p[2]&0x70)||!(m==8||m==16||m==32||m==64))return false;
    if(p[2]&128){if(c.in_ep)return false;c.in_ep=p[2];c.in_mps=m;last=2;}
    else{if(c.out_ep)return false;c.out_ep=p[2];c.out_mps=m;last=1;}
   }
  }else if(active&&p[1]==0x25&&last){
   if(k<4||p[2]!=1||p[3]==0||p[3]>16||k<4u+p[3])return false;
   if(last==1)c.out_cables=p[3];else c.in_cables=p[3];
   last=0;
  }
  i+=k;
 }
 if(active&&c.out_ep&&c.out_cables&&!found){*out=c;found=true;}
 return found;
}
