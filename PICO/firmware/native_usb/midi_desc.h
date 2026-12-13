// MIT. USB MIDI 1.0 descriptor selection, hardware-independent.
#pragma once
#include <stdint.h>
#include <stdbool.h>
typedef struct {
 uint8_t config, interface, out_ep, in_ep, out_cables, in_cables;
 uint16_t out_mps, in_mps;
} midi_config_t;
bool midi_parse_config(const uint8_t *d, uint16_t n, midi_config_t *out);
