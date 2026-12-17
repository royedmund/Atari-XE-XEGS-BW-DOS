#pragma once
#include <stdint.h>
#include <stdbool.h>
extern bool wifi_active;
void wifi_boot(void);
void wifi_stop(void);
void wifi_poll(bool allowed);
bool wifi_reply(uint8_t arg,uint8_t tag,uint8_t *out);
void wifi_files(bool allowed,bool enabled,const char *key,bool updates);
