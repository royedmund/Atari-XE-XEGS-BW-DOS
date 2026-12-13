#include <assert.h>
#include <stdio.h>
#include "../firmware/piano_thru.h"
static unsigned n,fail;
static uint8_t logbuf[32][4];
static bool send(uint8_t c,uint8_t s,uint8_t a,uint8_t b,bool verbose){
    (void)verbose;assert(n<32);logbuf[n][0]=c;logbuf[n][1]=s;logbuf[n][2]=a;logbuf[n][3]=b;
    return ++n!=fail;
}
int main(void){
    assert(piano_start(send)&&n==6&&logbuf[5][1]==0xc0&&logbuf[5][2]==0);
    uint8_t on[]={9,0x90,60,100},off[]={8,0x80,60,0},zero[]={9,0x90,60,0};
    assert(piano_packet(send,on)&&piano_packet(send,off)&&piano_packet(send,zero)&&n==9);
    assert(logbuf[6][3]==100&&logbuf[7][1]==0x80&&logbuf[8][3]==0);
    uint8_t other[]={9,0x91,60,100},cc[]={11,0xb0,64,127},bad[]={9,0x90,128,0};
    assert(piano_packet(send,other)&&piano_packet(send,cc)&&piano_packet(send,bad)&&n==9);
    fail=10;assert(!piano_panic(send)&&n==12&&logbuf[11][2]==120);
    fail=13;assert(!piano_packet(send,on));
    puts("PASS piano selection, velocity, release, filtering and best-effort panic");
}
