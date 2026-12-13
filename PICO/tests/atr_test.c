#include <assert.h>
#include <stdio.h>
#include "../firmware/atr.h"

static void check(uint16_t size, uint32_t count, uint64_t bytes)
{
    uint8_t h[16] = {0x96, 0x02};
    uint32_t p = (uint32_t)(bytes / 16);
    h[2] = (uint8_t)p; h[3] = (uint8_t)(p >> 8);
    h[4] = (uint8_t)size; h[5] = (uint8_t)(size >> 8);
    h[6] = (uint8_t)(p >> 16); h[7] = (uint8_t)(p >> 24);
    atr_geometry g;
    uint64_t o; uint16_t n;
    assert(atr_parse(h, bytes + 16, &g));
    assert(g.sectors == count && g.sector_size == size);
    assert(!atr_sector(&g, 0, &o, &n));
    assert(!atr_sector(&g, count + 1, &o, &n));
    assert(atr_sector(&g, 1, &o, &n) && o == 16 && n == 128);
    assert(atr_sector(&g, 3, &o, &n) && o == 272 && n == 128);
    assert(atr_sector(&g, 4, &o, &n) && o == 400 && n == size);
    assert(atr_sector(&g, count, &o, &n) && o + n == bytes + 16);
    assert(!atr_parse(h, bytes + 15, &g));
    h[0] = 0;
    assert(!atr_parse(h, bytes + 16, &g));
}

int main(void)
{
    check(128, 720, 92160);
    check(128, 1040, 133120);
    check(256, 720, 183936);
    check(256, 8192, 384 + (8192 - 3) * 256);
    check(128, 65535, 65535u * 128u);
    check(256, 65535, 384u + (65535u - 3u) * 256u);
    puts("ATR geometry tests passed");
    return 0;
}
