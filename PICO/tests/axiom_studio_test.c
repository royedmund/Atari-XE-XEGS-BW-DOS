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
    /* Import unknown manufacturer SysEx between notes. Its delta time
     * and trailing silence survive flattening; no SysEx is recorded. */
    static const uint8_t mixed[]={
        'M','T','h','d',0,0,0,6,0,0,0,1,0,96,
        'M','T','r','k',0,0,0,20,
        0,0x90,60,90,48,0xf0,5,0x43,0x73,0x11,0x50,0xf7,
        48,0x80,60,0,48,0xff,0x2f,0
    };
    assert(axsmf_decode(&loaded,mixed,sizeof mixed));
    assert(loaded.count==2&&loaded.duration==750&&loaded.events[0].ms==0&&loaded.events[1].ms==500);
    assert(loaded.events[0].p[1]==0x90&&loaded.events[1].p[1]==0x80);
    n=notes;assert(axseq_command(&loaded,&a,send,2,2000));
    assert(axseq_tick(&loaded,&a,send,2000)&&notes==n+1);
    assert(axseq_tick(&loaded,&a,send,2499)&&notes==n+1);
    assert(axseq_tick(&loaded,&a,send,2500)&&notes==n+2);
    assert(axseq_tick(&loaded,&a,send,2750)&&loaded.state==AX_READY);
    assert(!axsmf_decode(&loaded,mixed,sizeof mixed-1)&&loaded.state==AX_EMPTY);
    puts("PASS MMC, SMF round trip, unknown SysEx import/replay timing, malformed/capacity rejection");
}
