#ifndef MIDI_RX_H
#define MIDI_RX_H
#include <stdint.h>
#include <stdatomic.h>
#include <stdbool.h>
#include <string.h>
#include "midi_wire.h"

/* One producer (USB core), one consumer (SIO core). Never reset live indices.
 * Each record: milliseconds since boot (LE32), USB-MIDI event packet (4 bytes).
 * Full queue drops newest; counters wrap modulo 2^32. */
#define RX_CAP 128u
#define RX_REPLY 64u
#define RX_BATCH 6u
typedef struct {
    atomic_uint wr,rd,dropped,malformed;
    uint8_t event[RX_CAP][8];
} midi_rx_queue;
static inline void rx_le32(uint8_t *p,uint32_t v){
    for(unsigned i=0;i<4;i++)p[i]=(uint8_t)(v>>(8*i));
}
static inline bool rx_push(midi_rx_queue *q,uint32_t ms,const uint8_t p[4]){
    uint8_t serial[3];
    if(!midi_wire_decode(p,serial)){
        atomic_fetch_add_explicit(&q->malformed,1,memory_order_relaxed);return false;
    }
    unsigned w=atomic_load_explicit(&q->wr,memory_order_relaxed);
    unsigned r=atomic_load_explicit(&q->rd,memory_order_acquire);
    if(w-r>=RX_CAP){atomic_fetch_add_explicit(&q->dropped,1,memory_order_relaxed);return false;}
    // Mask only the array index. Keeping the full counters lets w-r tell
    // a full ring from an empty one. Publish wr after all eight bytes exist.
    uint8_t *e=q->event[w&(RX_CAP-1)];rx_le32(e,ms);memcpy(e+4,p,4);
    atomic_store_explicit(&q->wr,w+1,memory_order_release);return true;
}
static inline void rx_ingest(midi_rx_queue *q,uint32_t ms,const uint8_t *p,unsigned n){
    if(n>64||(n&3u)){atomic_fetch_add_explicit(&q->malformed,1,memory_order_relaxed);return;}
    for(unsigned i=0;i<n;i+=4)rx_push(q,ms,p+i);
}
static inline void rx_discard(midi_rx_queue *q){
    unsigned w=atomic_load_explicit(&q->wr,memory_order_acquire);
    atomic_store_explicit(&q->rd,w,memory_order_release);
}
static inline void rx_reply(midi_rx_queue *q,uint8_t flags,bool drain,uint8_t out[RX_REPLY]){
    unsigned r=atomic_load_explicit(&q->rd,memory_order_relaxed);
    unsigned w=atomic_load_explicit(&q->wr,memory_order_acquire);
    unsigned avail=w-r,n=drain?(avail<RX_BATCH?avail:RX_BATCH):0;
    memset(out,0,RX_REPLY);memcpy(out,"RXM!",4);out[4]=1;out[5]=flags;
    out[6]=(uint8_t)n;out[7]=(uint8_t)(avail-n);
    rx_le32(out+8,atomic_load_explicit(&q->dropped,memory_order_relaxed));
    rx_le32(out+12,atomic_load_explicit(&q->malformed,memory_order_relaxed));
    // MIDIMON starts at 16 + 4 = 20 to skip the header and timestamp.
    // Copy before advancing rd so USB cannot reuse a slot mid-copy.
    for(unsigned i=0;i<n;i++)memcpy(out+16+8*i,q->event[(r+i)&(RX_CAP-1)],8);
    if(n)atomic_store_explicit(&q->rd,r+n,memory_order_release);
}
#endif
