#include <assert.h>
#include <stdio.h>
#define AXSEQ_CAP 4u
#include "../firmware/axiom_smf.h"
static axiom_seq q,loaded;
static unsigned notes;
static bool send(uint8_t c,uint8_t s,uint8_t a,uint8_t b,bool v){
    (void)s;(void)a;(void)b;(void)v;if(c==8||c==9)notes++;return true;
}
int main(void){
    axiom_live a={0};uint8_t on[]={9,0x90,60,90},off[]={9,0x90,60,0};
    uint8_t head[]={4,0xf0,0x7f,0x7f},loop[]={7,6,3,0xf7};
    axseq_reset(&q);assert(axseq_command(&q,&a,send,6,100));
    assert(axseq_packet(&q,&a,send,on,100)&&axseq_packet(&q,&a,send,off,300));
    assert(axseq_command(&q,&a,send,1,400)&&q.duration==300);
    assert(axseq_packet(&q,&a,send,head,500)&&axseq_packet(&q,&a,send,loop,500)&&q.loop);
    assert(axseq_command(&q,&a,send,2,1000));unsigned n=notes;
    assert(axseq_tick(&q,&a,send,1000)&&notes==n+1);
    assert(axseq_tick(&q,&a,send,1300)&&q.state==AX_PLAY&&q.pos==0&&q.start==1300&&notes==n+2);
    assert(axseq_tick(&q,&a,send,1301)&&notes==n+3);
    assert(axseq_packet(&q,&a,send,head,1302)&&axseq_packet(&q,&a,send,loop,1302)&&!q.loop);
    assert(axseq_tick(&q,&a,send,1600)&&q.state==AX_READY&&notes==n+4);
    uint8_t data[256];size_t len=axsmf_encode(&q,data,sizeof data);assert(len>22);
    assert(axsmf_decode(&loaded,data,len)&&loaded.count==2&&loaded.duration==300);
    assert(!memcmp(q.events,loaded.events,2*sizeof(axseq_event)));
    assert(!axsmf_decode(&loaded,data,len-1)&&loaded.state==AX_EMPTY);
    assert(!axsmf_encode(&q,data,20));
    puts("PASS MMC loop toggle, repeated timing, loop disable, SMF round trip, malformed/capacity rejection");
}
