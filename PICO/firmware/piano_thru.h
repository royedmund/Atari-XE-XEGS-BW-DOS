#ifndef PIANO_THRU_H
#define PIANO_THRU_H
#include <stdbool.h>
#include <stdint.h>
#include "midi_wire.h"
/* Called only on USB core. Channel 1 note events only. No SysEx, clock,
 * program changes or controller forwarding in this first commissioning test. */
typedef bool (*piano_send_fn)(uint8_t,uint8_t,uint8_t,uint8_t,bool);
static inline bool piano_panic(piano_send_fn send){
    bool a=send(11,0xb0,64,0,false);
    bool b=send(11,0xb0,123,0,false);
    bool c=send(11,0xb0,120,0,false);
    return a&&b&&c;
}
static inline bool piano_start(piano_send_fn send){
    return piano_panic(send)&&send(11,0xb0,0,0,false)&&
        send(11,0xb0,32,0,false)&&send(12,0xc0,0,0,false);
}
static inline bool piano_packet(piano_send_fn send,const uint8_t p[4]){
    uint8_t b[3];
    if(!midi_wire_decode(p,b))return true;
    if(p[1]!=0x90&&p[1]!=0x80)return true;
    return send(p[1]>>4,p[1],p[2],p[3],false);
}
#endif
