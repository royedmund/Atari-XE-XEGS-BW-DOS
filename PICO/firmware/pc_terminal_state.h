#pragma once
#include <stdbool.h>
#include <stdint.h>
/* Core 0 only. Once raw ownership starts, never return unsolicited bytes to
 * the deployment parser. Quarantine survives close/lease loss until reboot. */
enum { TERM_PC=0, TERM_RAW=1, TERM_QUARANTINE=2 };
typedef struct {unsigned state,rate;uint64_t last;} term_session;
static inline bool term_open(term_session *s,bool idle,unsigned rate,uint64_t now){
    if(s->state!=TERM_PC||!idle||(rate!=1&&rate!=2&&rate!=4))return false;
    s->state=TERM_RAW;s->rate=rate;s->last=now;return true;
}
static inline void term_expire(term_session *s,uint64_t now){
    if(s->state==TERM_RAW&&now-s->last>=10000000u)s->state=TERM_QUARANTINE;
}
static inline bool term_touch(term_session *s,uint64_t now){
    term_expire(s,now);
    if(s->state!=TERM_RAW)return false;
    s->last=now;return true;
}
static inline bool term_close(term_session *s){
    if(s->state==TERM_RAW)s->state=TERM_QUARANTINE;
    return s->state==TERM_QUARANTINE;
}
static inline bool term_parser_allowed(const term_session *s){return s->state==TERM_PC;}
