#include "../firmware/midi_wire.h"
#include <assert.h>
#include <stdio.h>
int main(void){midi_wire m;uint8_t p[4],d[3];uint32_t r=1234567;unsigned packets=0;midi_wire_reset(&m);for(unsigned i=0;i<1000000;i++){r^=r<<13;r^=r>>17;r^=r<<5;int rc=midi_wire_feed(&m,(uint8_t)r,p);assert(m.used<=2);if(rc==1){assert(midi_wire_decode(p,d)>0);packets++;}if(i%8191==0)midi_wire_reset(&m);}printf("PASS 1000000 pseudo-random input bytes, %u packets\n",packets);}
