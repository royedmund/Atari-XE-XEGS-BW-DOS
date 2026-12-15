#include "smf_player.h"
#include <string.h>
#define TRACK_MAX 32
#define MAX_US 1200000000ull
typedef struct {const uint8_t *p,*end;uint32_t tick;uint8_t running;bool live,sysex_open;} Track;
static uint16_t be16(const uint8_t *p){return (uint16_t)((p[0]<<8)|p[1]);}
static uint32_t be32(const uint8_t *p){return ((uint32_t)p[0]<<24)|((uint32_t)p[1]<<16)|((uint32_t)p[2]<<8)|p[3];}
static bool vlq(Track *t,uint32_t *v){
    *v=0;
    for(unsigned i=0;i<4;i++){
        if(t->p==t->end)return false;
        uint8_t b=*t->p++;*v=(*v<<7)|(b&127u);
        if(!(b&128u))return true;
    }
    return false;
}
static bool next(Track *t){
    uint32_t d;
    if(!vlq(t,&d)||d>UINT32_MAX-t->tick||t->p==t->end)return false;
    t->tick+=d;return true;
}
int smf_run_ex(const uint8_t *data,size_t size,smf_wait_fn wait,smf_send_fn send,smf_sysex_fn sysex,void *ctx){
    Track tr[TRACK_MAX]={0};
    if(!data||size<14||memcmp(data,"MThd",4))return 1;
    uint32_t h=be32(data+4);
    if(h<6||h>size-8)return 1;
    unsigned fmt=be16(data+8),n=be16(data+10),div=be16(data+12);
    if(fmt>1||!n||n>TRACK_MAX||(fmt==0&&n!=1)||!div||(div&0x8000))return 1;
    const uint8_t *p=data+8+h,*end=data+size;
    for(unsigned i=0;i<n;i++){
        if((size_t)(end-p)<8||memcmp(p,"MTrk",4))return 1;
        uint32_t len=be32(p+4);p+=8;
        if(len>(size_t)(end-p)||!len)return 1;
        tr[i].p=p;tr[i].end=p+len;tr[i].live=true;p+=len;
        if(!next(&tr[i]))return 1;
    }
    if(p!=end)return 1;
    uint32_t last=0,tempo=500000;uint64_t rem=0,total=0;
    Track *t=NULL;
    for(;;){
        /* A zero delta keeps this track first, including index-order ties. */
        if(!t || !t->live || t->tick!=last){
            t=NULL;
            for(unsigned i=0;i<n;i++){
                if(tr[i].live && (!t || tr[i].tick<t->tick)){
                    t=&tr[i];
                    if(t->tick==last)break;
                }
            }
            if(!t)return 0;
        }
        uint64_t us=0;
        if(t->tick!=last){
            uint64_t num=(uint64_t)(t->tick-last)*tempo+rem;
            us=num/div;
            rem=num%div;
            last=t->tick;
            if(us>MAX_US-total)return 1;
            total+=us;
        }
        /* Poll for cancellation even during a burst of simultaneous events. */
        if(wait&&!wait(us,ctx))return 2;
        if(t->p==t->end)return 1;
        uint8_t s=*t->p;
        if(s&128u){t->p++;if(s<0xf0)t->running=s;else t->running=0;}
        else {s=t->running;if(!s)return 1;}
        if(s==0xff){
            if(t->p==t->end)return 1;
            uint8_t kind=*t->p++;uint32_t len;
            if(!vlq(t,&len)||len>(size_t)(t->end-t->p))return 1;
            if(kind==0x2f){if(len||t->p!=t->end||t->sysex_open)return 1;t->live=false;continue;}
            if(kind==0x51){
                if(len!=3)return 1;
                tempo=((uint32_t)t->p[0]<<16)|((uint32_t)t->p[1]<<8)|t->p[2];
                if(!tempo)return 1;
            }
            t->p+=len;
        }else if(s==0xf0||s==0xf7){
            uint32_t len;
            if(!vlq(t,&len)||len>(size_t)(t->end-t->p))return 1;
            if(s==0xf0||t->sysex_open){
                if(s==0xf0&&t->sysex_open)return 1;
                bool complete=len&&t->p[len-1]==0xf7;
                for(uint32_t i=0;i<len-(complete?1u:0u);i++)if(t->p[i]&128u)return 1;
                /* An F0 containing its own EOX is safe to offer to the
                 * output policy. Never forward split messages or raw
                 * F7 escapes; preserve their delta times. */
                if(s==0xf0&&complete&&sysex&&!sysex(t->p,len,ctx))return 3;
                t->sysex_open=!complete;
            }
            t->p+=len;
        }else if(s>=0x80&&s<0xf0){
            if(t->sysex_open)return 1;
            unsigned count=((s&0xe0)==0xc0)?1:2;
            if((size_t)(t->end-t->p)<count)return 1;
            uint8_t a=*t->p++,b=count==2?*t->p++:0;
            if((a|b)&128u)return 1;
            if(send&&!send(s,a,b,ctx))return 3;
        }else return 1;
        if(!next(t))return 1;
    }
}

int smf_run(const uint8_t *data,size_t size,smf_wait_fn wait,smf_send_fn send,void *ctx){
    return smf_run_ex(data,size,wait,send,NULL,ctx);
}
