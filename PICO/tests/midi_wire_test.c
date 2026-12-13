#include "../firmware/midi_wire.h"
#include <assert.h>
#include <stdio.h>
static midi_wire m;
static uint8_t p[4];
static void pending(uint8_t b){assert(midi_wire_feed(&m,b,p)==0);}
static void packet(uint8_t b,uint8_t c,uint8_t x,uint8_t y,uint8_t z){
    assert(midi_wire_feed(&m,b,p)==1);
    assert(p[0]==c&&p[1]==x&&p[2]==y&&p[3]==z);
}
int main(void){
    midi_wire_reset(&m);
    assert(midi_wire_feed(&m,60,p)==-1);
    pending(0x90);pending(60);packet(100,9,0x90,60,100);
    pending(62);packet(0xf8,15,0xf8,0,0);packet(0,9,0x90,62,0);
    pending(0xc1);packet(7,12,0xc1,7,0);packet(8,12,0xc1,8,0);
    pending(0xf2);pending(1);packet(2,3,0xf2,1,2);
    assert(midi_wire_feed(&m,60,p)==-1);
    pending(0xf0);pending(0x41);packet(0x10,4,0xf0,0x41,0x10);
    pending(1);packet(0xfa,15,0xfa,0,0);packet(0xf7,6,1,0xf7,0);
    pending(0xf0);packet(0xf7,6,0xf0,0xf7,0);
    pending(0xf0);pending(1);packet(0xf7,7,0xf0,1,0xf7);
    pending(0xf0);pending(1);packet(2,4,0xf0,1,2);packet(0xf7,5,0xf7,0,0);
    pending(0xf0);pending(0x90);pending(64);packet(80,9,0x90,64,80);
    packet(0xf6,5,0xf6,0,0);
    uint8_t out[3];assert(midi_wire_decode(p,out)==1&&out[0]==0xf6);
    const uint8_t note[]={9,0x90,60,100},bad[]={9,0x80,60,0};
    assert(midi_wire_decode(note,out)==3&&out[2]==100);
    assert(!midi_wire_decode(bad,out));
    const uint8_t sysex[]={7,1,2,0xf7};assert(midi_wire_decode(sysex,out)==3&&out[2]==0xf7);
    midi_wire_reset(&m);assert(midi_wire_feed(&m,60,p)==-1);
    puts("PASS channel messages, running status, realtime, SysEx, system common and USB decoding");
}
