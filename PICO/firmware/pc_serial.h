#pragma once
#include <stdbool.h>
void pc_serial_init(void);
void pc_serial_poll(bool allowed);
bool pc_serial_active(void);
