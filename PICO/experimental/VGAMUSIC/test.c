#include "meters.h"
#include "tracker_telemetry.h"
#include <assert.h>
#include <stdio.h>
int main(void){
    tracker_telemetry t;
    tracker_reset(&t);
    MusicMeters m={0};
    uint8_t raw[48],out[16];
    for(int i=0;i<16;i++)tracker_note(&t,0x90+i,60,i*8+1);
    tracker_note(&t,0x90,60,127);
    tracker_note(&t,0x90,70,7);
    tracker_note(&t,0x89,61,127);
    tracker_note(&t,0x99,62,0);
    tracker_peaks(&t,raw);
    music_levels(&m,100000,raw,out);
    assert(out[0]==23);
    for(unsigned i=1;i<16;i++)assert(out[i]==((8*i+1)*23+126)/127);
    tracker_peaks(&t,raw);
    music_levels(&m,123999,raw,out);assert(out[0]==23);
    music_levels(&m,124001,raw,out);assert(out[0]==22);
    music_levels(&m,196000,raw,out);assert(out[0]==19);
    music_levels(&m,900000,raw,out);
    for(int i=0;i<16;i++)assert(!out[i]);
    puts("PASS 16 independent channels, Note On peaks and timed decay");
}
