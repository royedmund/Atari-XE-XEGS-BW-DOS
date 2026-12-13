#include "atr.h"

bool atr_parse(const uint8_t h[16], uint64_t file_size, atr_geometry *out)
{
    if (!h || !out || h[0] != 0x96 || h[1] != 0x02) return false;
    uint16_t size = (uint16_t)(h[4] | ((uint16_t)h[5] << 8));
    uint32_t paragraphs = (uint32_t)h[2] | ((uint32_t)h[3] << 8)
                        | ((uint32_t)h[6] << 16) | ((uint32_t)h[7] << 24);
    uint64_t data = (uint64_t)paragraphs * 16;
    uint64_t count;
    if (data + 16 != file_size || !data) return false;
    if (size == 128) {
        if (data % 128) return false;
        count = data / 128;
    } else if (size == 256) {
        if (data < 384 || (data - 384) % 256) return false;
        count = 3 + (data - 384) / 256;
    } else return false;
    /* SIO sector numbers are 16-bit. */
    if (!count || count > 65535) return false;
    out->sector_size = size;
    out->sectors = (uint32_t)count;
    return true;
}

bool atr_sector(const atr_geometry *g, uint32_t s, uint64_t *offset, uint16_t *length)
{
    if (!g || !offset || !length || !s || s > g->sectors ||
        (g->sector_size != 128 && g->sector_size != 256)) return false;
    if (s <= 3 || g->sector_size == 128) {
        *offset = 16 + (uint64_t)(s - 1) * 128;
        *length = 128;
    } else {
        *offset = 16 + 384 + (uint64_t)(s - 4) * 256;
        *length = 256;
    }
    return true;
}
