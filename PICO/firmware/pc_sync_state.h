#pragma once
#include <stdbool.h>
#include <stdint.h>
/* All state lives on core 0. Never unlock an uncertain install on timeout. */
enum { PCS_OFF=0, PCS_READY=1, PCS_REQUESTED=2, PCS_APPLYING=3,
       PCS_DONE=4, PCS_RELEASED=5, PCS_ERROR=6, PCS_TEST_ARMED=7 };
typedef struct {unsigned state;uint64_t last_poll;} pc_sync_state;
static inline bool pcs_locked(const pc_sync_state *s){
    return s->state!=PCS_OFF&&s->state!=PCS_RELEASED;
}
static inline bool pcs_fresh(const pc_sync_state *s,uint64_t now){
    return s->state==PCS_READY&&now-s->last_poll<10000000u;
}
static inline bool pcs_arm(pc_sync_state *s,bool idle,uint64_t now){
    if(!idle||(s->state!=PCS_OFF&&s->state!=PCS_RELEASED&&s->state!=PCS_READY))return false;
    s->state=PCS_READY;s->last_poll=now;return true;
}
static inline bool pcs_request(pc_sync_state *s,bool pending,uint64_t now){
    if(!pending||!pcs_fresh(s,now))return false;
    s->state=PCS_REQUESTED;return true;
}
static inline void pcs_poll(pc_sync_state *s,uint64_t now,bool allowed){
    if(s->state==PCS_READY)s->last_poll=now;
    if(s->state==PCS_REQUESTED&&allowed)s->state=PCS_APPLYING;
}
static inline void pcs_complete(pc_sync_state *s,bool ok){
    if(s->state==PCS_APPLYING)s->state=ok?PCS_DONE:PCS_ERROR;
}
static inline bool pcs_cancel(pc_sync_state *s,bool idle){
    if(!idle||s->state!=PCS_READY)return false;
    s->state=PCS_OFF;return true;
}
static inline bool pcs_release(pc_sync_state *s){
    if(s->state==PCS_DONE)s->state=PCS_RELEASED;
    return s->state==PCS_RELEASED;
}
