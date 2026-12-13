#include <assert.h>
#include <stdio.h>
#define AXSEQ_CAP 4u
#include "../firmware/axiom_seq.h"
static axiom_seq q;
static axiom_live a;
static unsigned calls,notes,fail;
static uint8_t last[4];
static bool send(uint8_t c,uint8_t s,uint8_t x,uint8_t y,bool verbose){
    (void)verbose;calls++;last[0]=c;last[1]=s;last[2]=x;last[3]=y;
    if(c==8||c==9)notes++;
    return calls!=fail;
}
static void mmc(unsigned cmd,uint32_t t){
    uint8_t h[]={4,0xf0,0x7f,0x7f},p[]={7,6,(uint8_t)cmd,0xf7};
    assert(axseq_packet(&q,&a,send,h,t)&&axseq_packet(&q,&a,send,p,t));
}
int main(void){
    uint8_t on[]={9,0x90,60,100},off[]={9,0x90,60,0},cc[]={11,0xb0,7,90},bad[]={9,0x90,128,0};
    axseq_reset(&q);mmc(6,100);assert(q.state==AX_RECORD);
    assert(axseq_packet(&q,&a,send,on,120));assert(axseq_packet(&q,&a,send,cc,150));
    assert(axseq_packet(&q,&a,send,bad,160));assert(axseq_packet(&q,&a,send,off,250));
    mmc(1,300);assert(q.state==AX_READY&&q.count==3&&q.duration==200&&q.events[0].ms==20&&q.events[2].ms==150);
    mmc(2,1000);unsigned n=notes;assert(q.state==AX_PLAY);
    assert(axseq_tick(&q,&a,send,1019)&&notes==n);
    assert(axseq_tick(&q,&a,send,1020)&&notes==n+1&&last[3]==100);
    assert(axseq_packet(&q,&a,send,on,1030)&&notes==n+1); /* no live overlay */
    assert(axseq_tick(&q,&a,send,1150)&&notes==n+2&&last[3]==0);
    assert(axseq_tick(&q,&a,send,1200)&&q.state==AX_READY);
    mmc(2,2000);mmc(1,2001);assert(q.state==AX_READY);
    mmc(6,3000);for(unsigned i=0;i<AXSEQ_CAP;i++)assert(axseq_packet(&q,&a,send,on,3001+i));
    assert(axseq_packet(&q,&a,send,on,3010)&&q.state==AX_FULL&&q.count==AXSEQ_CAP);mmc(2,4000);assert(q.state==AX_FULL);
    mmc(6,UINT32_MAX-10);assert(axseq_packet(&q,&a,send,on,5)&&q.events[0].ms==16);
    assert(axseq_tick(&q,&a,send,AXSEQ_LIMIT_MS)&&q.state==AX_FULL);
    mmc(6,50);fail=calls+1;assert(!axseq_packet(&q,&a,send,on,51)&&q.state==AX_ERROR);
    puts("PASS record, timestamps, replay, STOP, no overdub, overflow, wrap, time limit, send failure");
}
