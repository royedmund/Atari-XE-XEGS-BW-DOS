#ifndef AXIOM_SEQ_H
#define AXIOM_SEQ_H
#include "axiom_thru.h"
#include <string.h>
/* Core 1 owns all take data. One volatile take, no FAT or SIO access. */
#ifndef AXSEQ_CAP
#define AXSEQ_CAP 4096u
#endif
#define AXSEQ_LIMIT_MS 600000u
enum { AX_EMPTY,AX_RECORD,AX_READY,AX_PLAY,AX_FULL,AX_ERROR };
enum { AX_STOP=1,AX_PLAY_CMD=2,AX_LOOP_CMD=3,AX_RECORD_CMD=6 };
typedef struct { uint32_t ms; uint8_t p[4]; } axseq_event;
typedef struct {
    axseq_event events[AXSEQ_CAP];
    uint16_t count,pos;
    uint8_t state;
    bool loop;
    uint32_t start,duration;
} axiom_seq;
static inline void axseq_reset(axiom_seq *q){q->count=q->pos=0;q->state=AX_EMPTY;q->start=q->duration=0;q->loop=false;}
static inline uint32_t axseq_elapsed(const axiom_seq *q,uint32_t now){
    if(q->state==AX_RECORD||q->state==AX_PLAY)return now-q->start;
    return q->duration;
}
static inline bool axseq_stop(axiom_seq *q,axiom_live *a,piano_send_fn send,uint32_t now){
    if(q->state==AX_RECORD){q->duration=now-q->start;q->state=q->count?AX_READY:AX_EMPTY;}
    else if(q->state==AX_PLAY)q->state=AX_READY;
    if(!axiom_panic(a,send)){q->state=AX_ERROR;return false;}
    return true;
}
static inline bool axseq_command(axiom_seq *q,axiom_live *a,piano_send_fn send,unsigned cmd,uint32_t now){
    if(cmd==AX_STOP)return axseq_stop(q,a,send,now);
    if(cmd==AX_LOOP_CMD){q->loop=!q->loop;return true;}
    if(cmd==AX_RECORD_CMD && q->state!=AX_RECORD && q->state!=AX_PLAY){
        if(!axiom_panic(a,send)){q->state=AX_ERROR;return false;}
        q->count=q->pos=0;q->duration=0;q->start=now;q->state=AX_RECORD;
    }else if(cmd==AX_PLAY_CMD&&q->state==AX_READY&&q->count){
        if(!axiom_panic(a,send)){q->state=AX_ERROR;return false;}
        q->pos=0;q->start=now;q->state=AX_PLAY;
    }
    return true;
}
static inline bool axseq_limit(axiom_seq *q,axiom_live *a,piano_send_fn send,uint32_t now){
    q->duration=now-q->start;q->state=AX_FULL;
    if(!axiom_panic(a,send)){q->state=AX_ERROR;return false;}
    return true;
}
static inline bool axseq_packet(axiom_seq *q,axiom_live *a,piano_send_fn send,const uint8_t p[4],uint32_t now){
    unsigned cin=p[0]&15;uint8_t b[3];
    bool voice=cin>=8&&cin<=14&&midi_wire_decode(p,b);
    if(q->state==AX_PLAY&&voice){a->mmc_prefix=false;return true;} /* no overdub yet */
    if(q->state==AX_RECORD&&voice&&(q->count==AXSEQ_CAP||now-q->start>=AXSEQ_LIMIT_MS))return axseq_limit(q,a,send,now);
    a->last_mmc=0;
    if(!axiom_packet(a,send,p)){q->state=AX_ERROR;return false;}
    if(a->last_mmc)return axseq_command(q,a,send,a->last_mmc,now);
    if(q->state==AX_RECORD&&voice){
        axseq_event *e=&q->events[q->count++];e->ms=now-q->start;
        e->p[0]=(uint8_t)cin;e->p[1]=b[0];e->p[2]=b[1];e->p[3]=(cin==12||cin==13)?0:b[2];
    }
    return true;
}
/* Cooperative bounded playback: service input/lease between batches. */
static inline bool axseq_tick(axiom_seq *q,axiom_live *a,piano_send_fn send,uint32_t now){
    uint32_t elapsed=now-q->start;
    if(q->state==AX_RECORD&&elapsed>=AXSEQ_LIMIT_MS)return axseq_limit(q,a,send,now);
    if(q->state!=AX_PLAY)return true;
    for(unsigned budget=0;budget<8&&q->pos<q->count;budget++){
        const axseq_event *e=&q->events[q->pos];if(e->ms>elapsed)break;
        if(!axiom_packet(a,send,e->p)){q->state=AX_ERROR;return false;}
        q->pos++;
    }
    if(q->pos==q->count&&elapsed>=q->duration){
        if(q->loop&&q->duration){
            if(!axiom_panic(a,send)){q->state=AX_ERROR;return false;}
            q->pos=0;q->start=now; /* no catch-up bursts across loop boundary */
            return true;
        }
        return axseq_stop(q,a,send,now);
    }
    return true;
}
#endif
