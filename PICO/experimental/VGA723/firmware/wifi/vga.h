#pragma once
#include <stdbool.h>
#include <stdint.h>
bool vga_start(unsigned mode);
void vga_stop(void);
void vga_render(const uint8_t *cells,const uint8_t *attrs,unsigned cursor,bool live);
