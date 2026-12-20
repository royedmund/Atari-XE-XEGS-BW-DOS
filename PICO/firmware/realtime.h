#ifndef PICO_REALTIME_H
#define PICO_REALTIME_H
#include <stdint.h>
#include <stdbool.h>
#include <string.h>

/* RT1 is an additive, polled SIO service. No asynchronous bus ownership. */
enum { RT_COMMAND=0x73, RT_BYTES=40, RT_DISCOVER=0, RT_PLAYER=1 };
enum { RT_CAP_PLAYER=1, RT_CAP_RX=2, RT_CAP_WIFI=4, RT_CAP_GAIA=8, RT_CAP_GFX=16, RT_CAP_MUSIC=32 };
enum { RT_MIDI_ACTIVE=1, RT_WIFI_ACTIVE=2, RT_MAINTENANCE=4 };
static inline bool rt_valid(unsigned op,unsigned high){
    return high==0 && op<=RT_PLAYER;
}
static inline bool rt_allowed(unsigned op,unsigned high,uint8_t caps,uint8_t flags){
    return rt_valid(op,high) && (op==RT_DISCOVER ||
           ((caps&RT_CAP_PLAYER) && (flags&RT_MIDI_ACTIVE) &&
            !(flags&(RT_WIFI_ACTIVE|RT_MAINTENANCE))));
}
static inline void rt_header(uint8_t r[RT_BYTES],unsigned op,uint8_t seq,
                             uint8_t caps,uint8_t flags,uint8_t usb){
    memset(r,0,RT_BYTES);memcpy(r,"RT1!",4);
    r[7]=usb;r[35]=seq;r[36]=caps;r[37]=flags;r[38]=(uint8_t)op;
}
static inline void rt_player(uint8_t r[RT_BYTES],const uint8_t peaks[56],
                             const uint8_t meta[40]){
    memcpy(r+4,peaks+4,3);
    for(unsigned ch=0;ch<16;ch++)r[8+ch]=peaks[9+3*ch];
    memcpy(r+24,meta+4,11);
}
#endif
