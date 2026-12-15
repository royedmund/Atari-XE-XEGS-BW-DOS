#ifndef AXIOM_SMF_H
#define AXIOM_SMF_H
#include "axiom_seq.h"
#include "smf_player.h"
/* SMF format 0, PPQN 1000, tempo 1,000,000 us/quarter => 1ms/tick.
 * Open format 0/1 via existing tempo-aware merger; flatten to channel events.
 * SysEx is validated and skipped with timing preserved; the editable take
 * contains channel events only. Caller publishes scratch on complete success. */
#define AXSMF_MAX 65536u
static inline bool axsmf_put(uint8_t *d,size_t cap,size_t *n,const void *p,size_t len){
    if(*n>cap||len>cap-*n)return false;
    memcpy(d+*n,p,len);*n+=len;return true;
}
static inline bool axsmf_delta(uint8_t *d,size_t cap,size_t *n,uint32_t v){
    if(v>0x0fffffffu)return false;
    uint8_t b[4];unsigned i=4;b[--i]=(uint8_t)(v&127u);
    while((v>>=7)!=0)b[--i]=(uint8_t)((v&127u)|128u);
    return axsmf_put(d,cap,n,b+i,4-i);
}
static inline size_t axsmf_encode(const axiom_seq *q,uint8_t *d,size_t cap){
    static const uint8_t header[]={'M','T','h','d',0,0,0,6,0,0,0,1,3,232,'M','T','r','k',0,0,0,0};
    static const uint8_t tempo[]={0,0xff,0x51,3,0x0f,0x42,0x40},eot[]={0xff,0x2f,0};
    size_t n=0;uint32_t last=0;
    if(q->state!=AX_READY||!q->count||q->count>AXSEQ_CAP||q->duration>AXSEQ_LIMIT_MS)return 0;
    if(!axsmf_put(d,cap,&n,header,sizeof header)||!axsmf_put(d,cap,&n,tempo,sizeof tempo))return 0;
    for(unsigned i=0;i<q->count;i++){
        const axseq_event *e=&q->events[i];uint8_t b[3];unsigned cin=e->p[0]&15,k=midi_wire_decode(e->p,b);
        if(cin<8||cin>14||!k||e->ms<last||e->ms>q->duration)return 0;
        if(!axsmf_delta(d,cap,&n,e->ms-last)||!axsmf_put(d,cap,&n,b,k))return 0;
        last=e->ms;
    }
    if(!axsmf_delta(d,cap,&n,q->duration-last)||!axsmf_put(d,cap,&n,eot,sizeof eot))return 0;
    uint32_t len=(uint32_t)(n-22);
    for(unsigned i=0;i<4;i++)d[18+i]=(uint8_t)(len>>(24-8*i));
    return n;
}
typedef struct {axiom_seq *q;uint64_t us;} axsmf_import;
static inline bool axsmf_wait(uint64_t us,void *ctx){
    axsmf_import *c=ctx;c->us+=us;return c->us<=1000ull*AXSEQ_LIMIT_MS;
}
static inline bool axsmf_send(uint8_t s,uint8_t a,uint8_t b,void *ctx){
    axsmf_import *c=ctx;axiom_seq *q=c->q;
    if(q->count>=AXSEQ_CAP)return false;
    axseq_event *e=&q->events[q->count++];e->ms=(uint32_t)(c->us/1000u);
    e->p[0]=s>>4;e->p[1]=s;e->p[2]=a;e->p[3]=b;return true;
}
static inline bool axsmf_decode(axiom_seq *scratch,const uint8_t *d,size_t n){
    axseq_reset(scratch);axsmf_import c={scratch,0};
    if(!n||n>AXSMF_MAX||smf_run(d,n,axsmf_wait,axsmf_send,&c)||!scratch->count){
        axseq_reset(scratch);return false;
    }
    scratch->duration=(uint32_t)(c.us/1000u);scratch->state=AX_READY;return true;
}
#endif
