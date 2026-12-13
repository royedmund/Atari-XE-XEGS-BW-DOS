#include <assert.h>
#include <stdio.h>
#include "../firmware/player_metadata.h"
int main(void){
    player_metadata m={0}; uint8_t r[40];
    meta_reset(&m,225000000u);atomic_store(&m.elapsed,83000000u);
    meta_reply(&m,1,r);assert(!memcmp(r,"META01:2303:45",14)&&r[14]==7&&r[15]==1);
    assert(!memcmp(r+16,"NO PROGRAM CHANGE",17));
    meta_event(&m,0xc0,0,0);meta_reply(&m,1,r);assert(!memcmp(r+16,"Acoustic Grand Piano",20));
    meta_event(&m,0xb0,0,1);meta_event(&m,0xc0,40,0);meta_reply(&m,1,r);assert(!memcmp(r+16,"BANKED PROGRAM",14));
    meta_event(&m,0xb0,0,0);meta_event(&m,0xc0,40,0);meta_reply(&m,1,r);assert(!memcmp(r+16,"Violin",6));
    meta_reply(&m,10,r);assert(!memcmp(r+16,"GM DRUMS (ASSUMED)",18));
    atomic_store(&m.elapsed,300000000u);meta_reply(&m,1,r);assert(r[14]==20&&!memcmp(r+4,"03:45",5));
    meta_reset(&m,0);meta_reply(&m,16,r);assert(r[14]==0&&r[15]==16);puts("PASS metadata time, progress, program, bank, reset");
}
