#include <assert.h>
#include <stdio.h>
#include "../firmware/realtime.h"

int main(void){
    uint8_t r[RT_BYTES],peak[56]={0},meta[40]={0};
    for(unsigned op=0;op<256;op++)
        for(unsigned high=0;high<256;high++)
            assert(rt_valid(op,high)==(op<=1&&high==0));
    for(unsigned caps=0;caps<16;caps++)
        for(unsigned flags=0;flags<8;flags++){
            assert(rt_allowed(0,0,caps,flags));
            assert(rt_allowed(1,0,caps,flags)==((caps&1)&&flags==1));
            assert(!rt_allowed(2,0,caps,flags));
            assert(!rt_allowed(0,1,caps,flags));
        }
    rt_header(r,RT_DISCOVER,255,15,RT_WIFI_ACTIVE|RT_MAINTENANCE,1);
    assert(!memcmp(r,"RT1!",4)&&r[35]==255&&r[36]==15&&r[37]==6&&r[38]==0&&r[39]==0);
    for(unsigned i=8;i<35;i++)assert(r[i]==0);
    rt_header(r,RT_PLAYER,0,15,RT_MIDI_ACTIVE,2);
    peak[4]=3;peak[5]=128;peak[6]=64;
    for(unsigned i=0;i<16;i++)peak[9+i*3]=127-i;
    memcpy(meta+4,"01:0203:04",10);meta[14]=7;
    rt_player(r,peak,meta);
    assert(r[4]==3&&r[5]==128&&r[6]==64&&r[7]==2);
    for(unsigned i=0;i<16;i++)assert(r[8+i]==127-i);
    assert(!memcmp(r+24,"01:0203:04",10)&&r[34]==7);
    assert(r[35]==0&&r[36]==15&&r[37]==1&&r[38]==1&&r[39]==0);
    puts("PASS RT1 discovery, all AUX combinations, status, channel peaks, clock and sequence wrap");
}
