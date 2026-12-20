#pragma once
#include <stdint.h>
#include <string.h>
/* SIO core only. Time-based release keeps the same response at PAL and NTSC
 * frame rates and after variable-length SIO transactions. */
typedef struct {
    uint64_t stamp[16];
    uint8_t height[16];
} MusicMeters;
static inline void music_levels(MusicMeters *m,uint64_t now,const uint8_t peaks[48],
                                uint8_t out[16]){
    for(unsigned i=0;i<16;i++){
        unsigned velocity=peaks[3*i+1];
        unsigned attack=(velocity*23u+126u)/127u;
        uint64_t elapsed=(now-m->stamp[i])/24000u;
        unsigned h=elapsed>=m->height[i]?0:m->height[i]-(unsigned)elapsed;
        m->stamp[i]+=elapsed*24000u;
        if(attack && attack>=h){
            h=attack;
            m->stamp[i]=now;
        }
        out[i]=m->height[i]=(uint8_t)h;
    }
}
