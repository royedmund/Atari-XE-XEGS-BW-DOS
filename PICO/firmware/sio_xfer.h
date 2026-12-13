#pragma once
#include <stdint.h>
#include <stdbool.h>
bool sio_xfer_active(void);
void sio_xfer_command(uint8_t cmd,uint16_t aux);
