// Derived from usbmsc, Copyright (c) 2026 Dave Robins. MIT; see LICENSE-usbmsc.
#pragma once
#include <stdint.h>
#include <stdbool.h>
#ifdef __cplusplus
extern "C" {
#endif

typedef enum {
    HCD_OK = 0,
    HCD_ERR_STALL,        // endpoint returned STALL
    HCD_ERR_TIMEOUT,      // device not responding / software timeout
    HCD_ERR_DATA,         // CRC, bit-stuff, DATA-seq, overflow
    HCD_ERR_DISCONNECT,   // device went away mid-transfer
    HCD_NO_DATA,          // confirmed bulk IN NAK
} hcd_result_t;

typedef enum {
    HCD_SPEED_NONE = 0,
    HCD_SPEED_LOW  = 1,
    HCD_SPEED_FULL = 2,
} hcd_speed_t;

void        hcd_init(void);
hcd_speed_t hcd_port_speed(void);   // current SIE_STATUS.SPEED
void        hcd_bus_reset(void);    // drive USB reset + recovery delay

// EP0 max packet size used by control transfers (8 until first descriptor read).
void hcd_set_ep0_mps(uint8_t mps);

// Blocking control transfer. setup = 8-byte setup packet. data/inout_len for
// the data stage (NULL/0 for none); *inout_len in = buffer size, out = actual.
// For OUT data stages the caller must supply exactly wLength bytes.
hcd_result_t hcd_control_xfer(uint8_t dev_addr, const uint8_t setup[8],
                              void *data, uint16_t *inout_len);

hcd_result_t hcd_midi_packet(uint8_t addr, uint8_t ep, uint8_t *toggle, void *buf, uint16_t len, uint16_t *actual, uint32_t timeout_ms);
uint32_t hcd_status_raw(void);

#ifdef __cplusplus
}
#endif
