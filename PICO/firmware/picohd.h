#ifndef PICOHD_H
#define PICOHD_H
#include <stdint.h>
#include <stdbool.h>
#include <string.h>
#define PICOHD_HEADER 512u
#define PICOHD_COUNT 4u
typedef struct { uint32_t offset, length, flags; } hd_partition;
static inline uint32_t hd_le32(const uint8_t *p) {
    return (uint32_t)p[0]|((uint32_t)p[1]<<8)|((uint32_t)p[2]<<16)|((uint32_t)p[3]<<24);
}
/* Private v1 container, not APT. Embedded canonical ATRs, 512-aligned.
 * Require exactly four ordered, non-overlapping extents and zero padding. */
static inline bool hd_parse(const uint8_t h[PICOHD_HEADER], uint64_t size, hd_partition p[PICOHD_COUNT]) {
    if(memcmp(h,"PICOHD1\0",8)||hd_le32(h+8)!=1||hd_le32(h+12)!=PICOHD_COUNT) return false;
    uint64_t end=PICOHD_HEADER;
    for(unsigned i=0;i<PICOHD_COUNT;i++) {
        const uint8_t *e=h+16+16*i;
        uint32_t off=hd_le32(e), len=hd_le32(e+4), flags=hd_le32(e+8);
        uint64_t aligned=(end+511u)&~(uint64_t)511u;
        if(off!=aligned||len<144||len>16776592u||flags!=(i==0?1u:0u)||hd_le32(e+12)) return false;
        end=(uint64_t)off+len;
        if(end>size) return false;
        p[i]=(hd_partition){off,len,flags};
    }
    for(unsigned i=80;i<PICOHD_HEADER;i++) if(h[i]) return false;
    return size==end;
}
#endif
