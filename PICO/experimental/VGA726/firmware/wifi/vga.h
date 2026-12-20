#pragma once
#include <stdbool.h>
#include <stdint.h>
bool vga_start(unsigned mode);
void vga_stop(void);
void vga_render(const uint8_t *cells,const uint8_t *attrs,unsigned cursor,bool live);
bool vg_control(unsigned op,unsigned value);
void vg_close(void);
void vg_directory(unsigned op,unsigned n,const uint8_t *r);
void vg_time(const uint8_t *r);
void vga_terminal_effects(bool reverse,bool blink);
