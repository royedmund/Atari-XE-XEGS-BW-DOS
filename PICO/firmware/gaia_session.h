#ifndef GAIA_SESSION_H
#define GAIA_SESSION_H
#include "gaia_codec.h"
#include <stdatomic.h>
/* Core 0 submits/polls; core 1 exclusively owns USB and the payload. */
enum { GS_IDLE, GS_QUEUED, GS_WAIT, GS_DONE, GS_ERROR };
#define GAIA_REPLY 76
typedef struct { atomic_uint state,device; unsigned op; uint32_t start; gaia_rx rx; gaia_dump dump; uint8_t data[62],length; bool dump_started,repair_pending; unsigned repair_cursor,repair_off,repair_len,repair_tries; uint32_t repair_at; } gaia_session;
typedef bool (*gaia_send_fn)(uint8_t cin,uint8_t a,uint8_t b,uint8_t c,bool verbose);
/* Single core-0 caller. op 1 identify; 2 common; 3-5 tones; 6 full dump; 7-10 cached common/tones; 11 repair missing dump ranges. */
bool gaia_submit(gaia_session *s,unsigned op);
bool gaia_busy(const gaia_session *s);
void gaia_session_reply(const gaia_session *s,uint8_t out[GAIA_REPLY]);
void gaia_session_tick(gaia_session *s,uint32_t ms,gaia_send_fn send);
void gaia_session_receive(gaia_session *s,const uint8_t *p,size_t n);
void gaia_session_disconnect(gaia_session *s);
#endif
