#ifndef SMF_SYSEX_H
#define SMF_SYSEX_H
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
/* Only complete validated F0 ... F7 messages reach this policy.
 * Default is GM mode messages and Roland GS DT1 temporary sound-area
 * writes with a valid checksum. Unknown manufacturer data is skipped.
 * Raw mode is opt-in for a trusted, matching synthesiser. Limit even
 * raw messages to 1024 bytes to bound synchronous USB work. */
static inline bool smf_sysex_allowed(const uint8_t *p,size_t n,bool raw){
    if(n<2||n>1024||p[n-1]!=0xf7)return false;
    for(size_t i=0;i+1<n;i++)if(p[i]&0x80)return false;
    if(raw)return true;
    if(n==5&&p[0]==0x7e&&p[2]==0x09&&(p[3]>=1&&p[3]<=3))return true;
    if(n>=10&&n<=256&&p[0]==0x41&&p[2]==0x42&&p[3]==0x12&&
       (p[4]==0x40||p[4]==0x41)){
        unsigned sum=0;
        for(size_t i=4;i+1<n;i++)sum+=p[i];
        unsigned low=((unsigned)p[5]<<7)|p[6];
        return !(sum&127u)&&n-9<=16384u-low;
    }
    return false;
}
typedef bool (*smf_packet_fn)(uint8_t cin,uint8_t a,uint8_t b,uint8_t c,void *ctx);
/* USB-MIDI 1.0 cable selection is delegated to the existing sound route.
 * CIN 4 = three-byte continuation; CIN 5/6/7 = final 1/2/3 bytes. */
static inline bool smf_sysex_packets(const uint8_t *p,size_t n,smf_packet_fn send,void *ctx){
    size_t total=n+1,pos=0;
    while(pos<total){
        size_t left=total-pos,used=left>3?3:left;
        uint8_t b[3]={0};
        for(size_t i=0;i<used;i++,pos++)b[i]=pos?p[pos-1]:0xf0;
        if(!send(left>3?4:(uint8_t)(4+used),b[0],b[1],b[2],ctx))return false;
    }
    return true;
}
#endif
