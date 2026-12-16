#ifndef GAIA_SESSION_H
#define GAIA_SESSION_H
#include "gaia_codec.h"
#include <stdatomic.h>
/* Core 0 submits/polls; core 1 exclusively owns USB and the payload. */
enum { GS_IDLE, GS_QUEUED, GS_WAIT, GS_DONE, GS_ERROR };
#define GAIA_REPLY 76
#define GAIA_EDIT_BASE 0x20
#define GAIA_EDIT_FIELDS 13
#define GAIA_EDIT_COUNT (3*GAIA_EDIT_FIELDS)
#define GAIA_EDIT_ERROR_LEN 7
enum { GE_CACHE=1, GE_TX, GE_TIMEOUT, GE_COMMON_CHANGED, GE_TONE_CHANGED, GE_VERIFY_CHANGED, GE_DISCONNECT, GE_VALUE, GE_GATE_FW, GE_GATE_RX, GE_GATE_FAULT, GE_GATE_PLAY, GE_GATE_LEASE, GE_GATE_LIVE, GE_GATE_XFER, GE_GATE_BUSY, GE_GATE_DEVICE, GE_GATE_COMMAND, GE_GATE_VALUE };
typedef struct { atomic_uint state,device,profile; unsigned op; uint32_t start; gaia_rx rx; gaia_dump dump; uint8_t data[62],length; bool dump_started,repair_pending; unsigned repair_cursor,repair_off,repair_len,repair_tries; uint32_t repair_at; uint8_t aux, edit_stage, edit_index, edit_value, edit_old, restore_cursor, undo_index, undo_value; bool edit_valid,undo_valid,edit_wrote,edit_short,edit_pending; uint8_t edit_read_off,edit_read_len,edit_actual[62]; uint32_t edit_read_at; uint8_t original[GAIA_EDIT_COUNT]; } gaia_session;
typedef bool (*gaia_send_fn)(uint8_t cin,uint8_t a,uint8_t b,uint8_t c,bool verbose);
/* Single core-0 caller. op 1 identify; 2 common; 3-5 tones; 6 full dump; 7-10 cached common/tones; 11 repair missing dump ranges. */
/* Read-only SIO capability handshake and structured admission refusal. */
#define GAIA_CAP_OP 14
#define MIDI_DISCOVER_OP 15
#define MIDI_PROFILE_OP 16
bool midi_profile_reply(gaia_session *s,unsigned id,uint8_t out[GAIA_REPLY]);
enum { GG_FW=1, GG_RX=2, GG_FAULT=4, GG_PLAY=8, GG_LEASE=16, GG_LIVE=32, GG_XFER=64 };
unsigned gaia_admit_reason(const gaia_session *s,unsigned op,unsigned value,unsigned gates);
void gaia_admission_reply(unsigned op,unsigned value,unsigned reason,uint8_t out[GAIA_REPLY]);
void gaia_capability_reply(unsigned major,unsigned minor,unsigned patch,uint8_t out[GAIA_REPLY]);
bool gaia_submit(gaia_session *s,unsigned op);
bool gaia_submit_aux(gaia_session *s,unsigned op,unsigned value);
bool gaia_edit_field(unsigned index,unsigned *tone,unsigned *offset,unsigned *max);
bool gaia_busy(const gaia_session *s);
void gaia_session_reply(const gaia_session *s,uint8_t out[GAIA_REPLY]);
void gaia_session_tick(gaia_session *s,uint32_t ms,gaia_send_fn send);
void gaia_session_receive(gaia_session *s,const uint8_t *p,size_t n);
void gaia_session_disconnect(gaia_session *s);
#endif
