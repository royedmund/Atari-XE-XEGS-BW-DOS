#pragma once
#include <stdbool.h>
void pc_serial_init(void);
void pc_serial_poll(bool allowed);
bool pc_serial_active(void);
#include <stdint.h>
/* $6D/$68, AUX2=$53: RAM-resident PCSYNC only. */
bool pc_sync_reply(unsigned op,bool allowed,uint8_t reply[8]);
void pc_sync_service(void);

#ifdef ATARI_PC_TERMINAL
bool pc_terminal_reply(unsigned cmd,unsigned op,bool allowed,uint8_t *reply,unsigned *length);
#endif
