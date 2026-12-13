#include <assert.h>
#include <stdio.h>
#include <limits.h>
#include "../firmware/midi_rx.h"
static uint32_t get32(const uint8_t *p){return (uint32_t)p[0]|((uint32_t)p[1]<<8)|((uint32_t)p[2]<<16)|((uint32_t)p[3]<<24);}
int main(void){
    midi_rx_queue q={0};uint8_t b[64];
    const uint8_t packets[]={9,0x90,60,100,8,0x80,60,0,11,0xb0,1,64,12,0xc0,2,0,14,0xe0,0,64,15,0xf8,0,0,4,0xf0,1,2,6,3,0xf7,0};
    rx_ingest(&q,0x12345678,packets,sizeof packets);
    rx_reply(&q,1,false,b);assert(!memcmp(b,"RXM!",4)&&b[4]==1&&b[5]==1&&b[6]==0&&b[7]==8);
    rx_reply(&q,9,true,b);assert(b[6]==6&&b[7]==2);
    for(unsigned i=0;i<6;i++){assert(get32(b+16+8*i)==0x12345678);assert(!memcmp(b+20+8*i,packets+4*i,4));}
    rx_reply(&q,9,true,b);assert(b[6]==2&&b[7]==0&&!memcmp(b+20,packets+24,4)&&!memcmp(b+28,packets+28,4));
    rx_ingest(&q,0,packets,3);const uint8_t bad[]={9,0x80,60,100};rx_ingest(&q,0,bad,4);
    for(unsigned i=0;i<RX_CAP;i++)assert(rx_push(&q,i,packets));
    assert(!rx_push(&q,999,packets));rx_reply(&q,9,false,b);assert(b[7]==128&&get32(b+8)==1&&get32(b+12)==2);
    for(unsigned i=0;i<RX_CAP;){rx_reply(&q,9,true,b);assert(b[6]);for(unsigned j=0;j<b[6];j++)assert(get32(b+16+8*j)==i+j);i+=b[6];}
    rx_reply(&q,9,true,b);assert(!b[6]&&!b[7]);
    atomic_store(&q.wr,UINT_MAX-1);atomic_store(&q.rd,UINT_MAX-1);
    for(unsigned i=0;i<4;i++)assert(rx_push(&q,i,packets));
    rx_reply(&q,9,true,b);assert(b[6]==4&&b[7]==0);
    assert(rx_push(&q,77,packets));rx_discard(&q);rx_reply(&q,0,true,b);assert(!b[6]&&!b[7]);
    puts("PASS packet order, timestamp, note/CC/program/bend/realtime/SysEx, malformed, overflow, drain, index wrap");
}
