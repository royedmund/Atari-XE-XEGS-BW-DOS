#pragma once
#include <stdbool.h>
#include <stdint.h>
void sio_disk_mount(void);
bool sio_disk_mounted(void);
void sio_disk_command(uint8_t cmd,uint16_t sector);
bool sio_disk_unit_mounted(unsigned unit);
void sio_disk_unit_command(unsigned unit,uint8_t cmd,uint16_t sector);
/* Read-only PC maintenance gateway; all access remains on core 0. */
bool sio_disk_geometry(unsigned unit,uint32_t *sectors,uint16_t *sector_size);
bool sio_disk_read_pc(unsigned unit,uint32_t sector,uint8_t data[256],uint16_t *length);
bool sio_disk_patch_available(void);
bool sio_disk_patch_drive_available(unsigned unit);
bool sio_disk_patch_validate(const char *path,unsigned unit);
bool sio_disk_patch_fault(void);
bool sio_disk_patch_prepare(unsigned unit);
unsigned sio_disk_patch_result(void);
const char *sio_disk_patch_detail(void);
bool sio_disk_patch_apply_pending(void);
bool sio_disk_patch_arm_test(void);

/* Diagnostic read of an aligned 512-byte block within D1; never writes or clears a FatFs error. */
uint8_t sio_disk_probe_d1(void);
uint8_t sio_disk_last_read_error(void);
