/* Core 0 owns the file and parser. Core 1 only consumes published events.
 * Storage overlays the short-song RAM buffer. No heap or SD calls on USB. */
#ifndef JUKEBOX_STREAM_H
#define JUKEBOX_STREAM_H
#include <stdint.h>
#include <stdbool.h>
#include <string.h>
#include <stdatomic.h>
#include "smf_sysex.h"

#define JS_TRACKS 128u
#define JS_CACHE 256u
#define JS_CAP 1024u
typedef struct {
    uint64_t tick;
    uint32_t pos,end;
    unsigned at,used;
    uint8_t running,cache[JS_CACHE];
    bool live,split,voiced;
} JsTrack;
typedef struct {
    uint64_t due;
    uint8_t cin,s,a,b;
} JsEvent;
typedef struct {
    JsTrack tracks[JS_TRACKS];
    JsEvent queue[JS_CAP];
    atomic_uint head,tail;
    uint8_t payload[1024];
    uint64_t last,total,rem;
    unsigned count,fmt,tempo,div,fixed,sequence;
    uint32_t length,offset,left,payload_size;
    unsigned indexed;
    JsTrack *pending;
    bool validate,ended,first,recovered;
} JsStream;

/* Supplied by the FatFs adapter. Fail closed on a short read. */
static bool js_read(uint32_t pos,uint8_t *out,unsigned size);
static uint32_t js_be(const uint8_t *p){
    return (uint32_t)p[0]<<24|(uint32_t)p[1]<<16|(uint32_t)p[2]<<8|p[3];
}
static bool js_byte(JsTrack *t,uint8_t *v){
    if(t->pos>=t->end)return false;
    if(t->at==t->used){
        unsigned n=t->end-t->pos;
        if(n>JS_CACHE)n=JS_CACHE;
        if(!js_read(t->pos,t->cache,n))return false;
        t->at=0;t->used=n;
    }
    *v=t->cache[t->at++];t->pos++;
    return true;
}
static bool js_vlq(JsTrack *t,uint32_t *v){
    *v=0;
    for(unsigned i=0;i<4;i++){
        uint8_t b;
        if(!js_byte(t,&b))return false;
        *v=(*v<<7)|(b&127);
        if(!(b&128))return true;
    }
    return false;
}
static bool js_next(JsTrack *t){
    uint32_t d;
    if(!js_vlq(t,&d)||t->pos==t->end)return false;
    t->tick+=d;
    return true;
}
static bool js_open(JsStream *j,uint32_t size,bool validate){
    uint8_t h[14];
    memset(j,0,sizeof *j);
    atomic_init(&j->head,0);atomic_init(&j->tail,0);
    j->validate=validate;
    if(size<14||!js_read(0,h,14)||memcmp(h,"MThd",4))return false;
    uint32_t len=js_be(h+4);
    if(len<6||len>size-8)return false;
    j->fmt=h[8]*256u+h[9];j->count=h[10]*256u+h[11];
    j->tempo=500000;j->div=h[12]*256u+h[13];
    if(j->fmt>2||!j->count||j->count>JS_TRACKS||
       (!j->fmt&&j->count!=1)||!j->div)return false;
    if(h[12]&128){
        unsigned fps=256u-h[12];
        if(!h[13]||(fps!=24&&fps!=25&&fps!=29&&fps!=30))return false;
        j->fixed=fps==29?1001000000u:1000000u;
        j->div=(fps==29?30000u:fps)*h[13];
    }
    j->offset=8+len;j->length=size;
    return true;
}
static bool js_index(JsStream *j){
    uint8_t h[8];
    uint32_t p=j->offset;
    if(j->length-p<8||!js_read(p,h,8)||memcmp(h,"MTrk",4))return false;
    uint32_t len=js_be(h+4);p+=8;
    if(!len||len>j->length-p)return false;
    JsTrack *t=&j->tracks[j->indexed++];
    t->pos=p;t->end=p+len;t->live=true;j->offset=p+len;
    if(j->indexed==j->count&&j->offset<j->length)j->recovered=true;
    return js_next(t);
}
static unsigned js_depth(JsStream *j){
    unsigned head=atomic_load_explicit(&j->head,memory_order_acquire);
    return head-atomic_load_explicit(&j->tail,memory_order_acquire);
}
static bool js_push(uint8_t cin,uint8_t s,uint8_t a,uint8_t b,void *ctx){
    JsStream *j=ctx;
    unsigned head=atomic_load_explicit(&j->head,memory_order_relaxed);
    if(head-atomic_load_explicit(&j->tail,memory_order_acquire)>=JS_CAP)return false;
    j->queue[head%JS_CAP]=(JsEvent){j->total,cin,s,a,b};
    atomic_store_explicit(&j->head,head+1,memory_order_release);
    return true;
}
static bool js_pop(JsStream *j,JsEvent *e){
    unsigned tail=atomic_load_explicit(&j->tail,memory_order_relaxed);
    if(tail==atomic_load_explicit(&j->head,memory_order_acquire))return false;
    *e=j->queue[tail%JS_CAP];
    atomic_store_explicit(&j->tail,tail+1,memory_order_release);
    return true;
}
/* Never search arbitrary bytes for a new event. Only recover at known boundaries. */
static bool js_finish(JsStream *j,JsTrack *t,bool warning){
    if(t->split)return false;
    j->recovered|=warning;
    t->live=false;
    if(j->fmt==2){j->sequence++;j->last=0;j->tempo=500000;}
    return true;
}
static bool js_advance(JsStream *j,JsTrack *t){
    return t->pos==t->end?js_finish(j,t,true):js_next(t);
}
static bool js_payload(JsStream *j){
    JsTrack *t=j->pending;
    uint32_t n=j->payload_size;
    uint8_t b=0;
    unsigned budget=JS_CACHE;
    while(j->left&&budget--){
        unsigned i=n-j->left--;
        if(!js_byte(t,&b)||(b>=128&&(i+1!=n||b!=0xf7)))return false;
        if(i<sizeof j->payload)j->payload[i]=b;
    }
    if(j->left)return true;
    j->pending=NULL;
    t->split=!n||b!=0xf7;
#ifdef ATARI_SMF_RAW_SYSEX
    const bool raw=true;
#else
    const bool raw=false;
#endif
    if(!j->validate&&j->first&&!t->split&&n<=sizeof j->payload&&
       smf_sysex_allowed(j->payload,n,raw)&&
       !smf_sysex_packets(j->payload,n,js_push,j))return false;
    return js_advance(j,t);
}
/* The producer reserves space for a complete 1025-byte USB SysEx burst.
 * CIN zero is a private end marker and preserves trailing silence. */
static bool js_step(JsStream *j){
    if(j->indexed<j->count)return js_index(j);
    if(j->pending)return js_payload(j);
    JsTrack *t=NULL;
    if(j->fmt==2){
        if(j->sequence<j->count)t=&j->tracks[j->sequence];
    }else for(unsigned i=0;i<j->count;i++){
        JsTrack *q=&j->tracks[i];
        if(q->live&&(!t||q->tick<t->tick))t=q;
    }
    if(!t){
        j->ended=true;
        return true;
    }
    uint64_t num=(t->tick-j->last)*(j->fixed?j->fixed:j->tempo)+j->rem;
    uint64_t delta=num/j->div;
    if(delta>UINT64_MAX-j->total)return false;
    j->total+=delta;j->rem=num%j->div;j->last=t->tick;
    uint8_t s,a=0,b=0;
    if(!js_byte(t,&s))return false;
    bool running=s<128;
    if(running){a=s;s=t->running;if(!s)return false;}
    else t->running=s<0xf0?s:0;
    if(s<0xf0){
        if(t->split)return false;
        unsigned need=(!running)+((s&0xe0)!=0xc0);
        if(need>t->end-t->pos)
            return t->voiced&&delta<=2000000&&js_finish(j,t,true);
        if(!running&&!js_byte(t,&a))return false;
        if((s&0xe0)!=0xc0&&!js_byte(t,&b))return false;
        if((a|b)&128){
            if(!t->voiced||delta>2000000)return false;
            if(t->pos!=t->end){
                static const uint8_t end[]={0,0xff,0x2f,0};
                if(t->end-t->pos!=sizeof end)return false;
                for(unsigned i=0;i<sizeof end;i++){
                    uint8_t v;
                    if(!js_byte(t,&v)||v!=end[i])return false;
                }
            }
            return js_finish(j,t,true);
        }
        t->voiced=true;
        if(!j->validate&&!js_push(s>>4,s,a,b,j))return false;
    }else{
        uint32_t n;
        if(s==0xff&&!js_byte(t,&a))return false;
        if(!js_vlq(t,&n)||n>t->end-t->pos)return false;
        if(s==0xff&&a==0x2f){
            return !n&&js_finish(j,t,t->pos!=t->end);
        }else if(s==0xff&&a==0x51){
            if(n!=3)return false;
            j->tempo=0;
            while(n--){if(!js_byte(t,&b))return false;j->tempo=j->tempo*256u+b;}
            if(!j->tempo)return false;
        }else if(s==0xf0||(s==0xf7&&t->split)){
            if(s==0xf0&&t->split)return false;
            j->pending=t;j->first=s==0xf0;j->payload_size=j->left=n;
            return js_payload(j);
        }else if(s==0xff||s==0xf7){
            t->pos+=n;
            if(n<=t->used-t->at)t->at+=n;
            else t->at=t->used=0;
        }else return false;
    }
    return js_advance(j,t);
}
#endif
