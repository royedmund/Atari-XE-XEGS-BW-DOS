#pragma once
#include <stdatomic.h>
#include "smf_sysex.h"

/* Roland GS temporary part parameters, SC-55 factory Device ID 17 (10h).
 * Part 1 = block 1; Part 10 = block 0. Rx channel is address 40 1n 02,
 * value 10h means OFF. No GS reset and no song SysEx forwarding. */
enum { SC55_NONE, SC55_PENDING, SC55_SENDING, SC55_SENT, SC55_FAILED };
typedef void (*sc55_delay_fn)(unsigned ms,void *ctx);
static inline bool sc55_send_setup(smf_packet_fn send,sc55_delay_fn delay,void *ctx){
    static const uint8_t part[]={0x11,0x10};
    for(unsigned i=0;i<sizeof part;i++){
        uint8_t dt1[]={0x41,0x10,0x42,0x12,0x40,part[i],0x02,0x10,0,0xf7};
        unsigned sum=0;
        for(unsigned k=4;k<8;k++)sum+=dt1[k];
        dt1[8]=(uint8_t)((0u-sum)&127u);
        if(!smf_sysex_packets(dt1,sizeof dt1,send,ctx))return false;
        delay(40,ctx); // allow DIN serial drain and Roland parameter processing
    }
    return true;
}
static inline bool sc55_busy(unsigned state){return state==SC55_PENDING||state==SC55_SENDING;}
static inline bool sc55_can_play(unsigned state,bool routed){
    return !sc55_busy(state)&&(!routed||state==SC55_SENT);
}
/* Run only on USB core while idle. CAS prevents losing a newer launch
 * or resurrecting a cancelled session if the SIO core closes the UI. */
static inline bool sc55_service(atomic_uint *state,smf_packet_fn send,sc55_delay_fn delay,void *ctx){
    unsigned expected=SC55_PENDING;
    if(!atomic_compare_exchange_strong(state,&expected,SC55_SENDING))return true;
    bool ok=sc55_send_setup(send,delay,ctx);
    expected=SC55_SENDING;
    atomic_compare_exchange_strong(state,&expected,ok?SC55_SENT:SC55_FAILED);
    return ok;
}
/* USB controller reinitialisation invalidates an earlier setup. Core 1
 * requeues only an extant session; NONE never becomes PENDING. */
static inline void sc55_reconnect(atomic_uint *state){
    unsigned s=atomic_load(state);
    while(s==SC55_SENT||s==SC55_FAILED)
        if(atomic_compare_exchange_weak(state,&s,SC55_PENDING))break;
}
