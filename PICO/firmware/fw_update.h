#pragma once
#include <stdbool.h>
#include <stdint.h>
void fw_core1_init(void);
void fw_core1_checkpoint(void);
void fw_boot_accept(bool disk_mounted);
bool fw_busy(void);
bool fw_command(uint8_t command, uint16_t aux, uint8_t reply[16]);
void fw_tick(void);

void fw_invalidate_package(void);
