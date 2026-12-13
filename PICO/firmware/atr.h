#ifndef ATARI_ATR_H
#define ATARI_ATR_H
#include <stdbool.h>
#include <stdint.h>

typedef struct {
    uint32_t sectors;
    uint16_t sector_size;
} atr_geometry;

/* Read-only, canonical ATR; exact file length required. */
bool atr_parse(const uint8_t header[16], uint64_t file_size, atr_geometry *out);
bool atr_sector(const atr_geometry *g, uint32_t sector, uint64_t *offset, uint16_t *length);
#endif
