#ifndef GAIA_CODEC_H
#define GAIA_CODEC_H
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
/* SH-01 MIDI implementation v1.01, 2010-09-01. Portable, no USB or SIO dependencies. */
enum { GAIA_MSG_MAX=280, GAIA_COMMON=0, GAIA_TONE1=1, GAIA_TONE2=2, GAIA_TONE3=3 };
typedef struct { uint8_t bytes[GAIA_MSG_MAX]; size_t len; bool active; } gaia_rx;
uint8_t gaia_checksum(const uint8_t *p,size_t n);
bool gaia_block(unsigned block,uint8_t address[4],uint8_t size[4]);
size_t gaia_identity_request(uint8_t out[6]);
bool gaia_identity_reply(const uint8_t *p,size_t n,uint8_t *device);
size_t gaia_read_block(uint8_t device,unsigned block,uint8_t out[17]);
bool gaia_decode_block(const uint8_t *p,size_t n,uint8_t device,unsigned block,uint8_t *out,size_t capacity);
/* Allowlisted temporary-patch fields only; no persistent/system writes. */
size_t gaia_set_tone(uint8_t device,unsigned tone,unsigned offset,unsigned value,uint8_t out[14]);
/* USB MIDI 1.0 single cable packetisation; returns packet count, zero on invalid or insufficient capacity. */
size_t gaia_usb_encode(const uint8_t *p,size_t n,unsigned cable,uint8_t *out,size_t capacity);
/* Feed a single USB-MIDI event packet; returns 1 complete, 0 ongoing/ignored, -1 malformed. */
int gaia_usb_feed(gaia_rx *rx,const uint8_t packet[4],unsigned cable);
#endif
