#pragma once
#include <stdbool.h>
#include <stdint.h>

bool pc_files_busy(void);
void pc_files_poll(void);
bool pc_sync_reply(unsigned op,bool allowed,uint8_t reply[8]);
void pc_sync_service(void);
bool pc_wifi_ready(void);
void pc_network(char *cmd,char *reply,bool allowed,bool updates);
void pc_network_end(void);
