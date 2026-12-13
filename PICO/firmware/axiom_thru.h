#ifndef AXIOM_THRU_H
#define AXIOM_THRU_H
#include "piano_thru.h"
/* USB core only. Standard absolute MIDI channel voice passthrough, all 16
 * channels. The Axiom's own preset defines physical control assignments.
 * MMC broadcast short commands are local, never forwarded to the SC-55. */
typedef struct { uint16_t touched; bool mmc_prefix; uint8_t last_mmc; } axiom_live;
static inline bool axiom_panic(axiom_live *a,piano_send_fn send){
    bool ok=true;
    for(unsigned ch=0;ch<16;ch++)if(a->touched&(1u<<ch)){
        uint8_t s=(uint8_t)(0xb0|ch);
        if(!send(11,s,64,0,false))ok=false;
        if(!send(11,s,66,0,false))ok=false;
        if(!send(11,s,123,0,false))ok=false;
        if(!send(11,s,120,0,false))ok=false;
    }
    a->touched=0;a->mmc_prefix=false;return ok;
}
static inline bool axiom_start(axiom_live *a,piano_send_fn send){
    *a=(axiom_live){.touched=1};
    return piano_start(send);
}
static inline bool axiom_packet(axiom_live *a,piano_send_fn send,const uint8_t p[4]){
    uint8_t b[3];unsigned n=midi_wire_decode(p,b),cin=p[0]&15;
    if(!n){a->mmc_prefix=false;return true;}
    if(cin==15)return true; /* realtime does not interrupt MMC */
    if(cin==4 && p[1]==0xf0 && p[2]==0x7f && p[3]==0x7f){a->mmc_prefix=true;return true;}
    bool mmc=a->mmc_prefix && cin==7 && p[1]==6 && p[3]==0xf7;
    a->mmc_prefix=false;
    if(mmc){
        a->last_mmc=p[2];
        if(p[2]==1)return axiom_panic(a,send); /* STOP: local panic */
        return true; /* PLAY/REC/etc reserved until sequencer exists */
    }
    if(cin<8||cin>14)return true; /* no arbitrary SysEx/system forwarding */
    a->touched|=(uint16_t)(1u<<(p[1]&15));
    return send((uint8_t)cin,b[0],b[1],n==3?b[2]:0,false);
}
#endif
