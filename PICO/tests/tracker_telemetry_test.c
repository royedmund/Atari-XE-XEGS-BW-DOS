#include "../firmware/tracker_telemetry.h"
#include <assert.h>
#include <stdio.h>
int main(void){
    tracker_telemetry t={0};uint8_t r[48];
    tracker_reset(&t);tracker_snapshot(&t,r);
    for(unsigned i=0;i<48;i++)assert(!r[i]);
    tracker_note(&t,0x90,60,90);tracker_note(&t,0x9f,72,100);
    tracker_note(&t,0x80,60,0);tracker_note(&t,0x90,62,0);
    tracker_snapshot(&t,r);assert(r[0]==60&&r[1]==90&&r[2]==1);
    assert(r[45]==72&&r[46]==100&&r[47]==1);
    tracker_note(&t,0x90,64,80);tracker_snapshot(&t,r);
    assert(r[0]==64&&r[1]==80&&r[2]==2);
    for(unsigned i=0;i<254;i++)tracker_note(&t,0x90,65,70);
    tracker_snapshot(&t,r);assert(r[2]==1);
    tracker_reset(&t);tracker_snapshot(&t,r);
    for(unsigned i=0;i<48;i++)assert(!r[i]);
    puts("PASS tracker channel snapshot, note filtering, wrap, reset");
}
