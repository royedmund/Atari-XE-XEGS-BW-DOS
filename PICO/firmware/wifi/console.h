#pragma once
#include <stdint.h>
#include <stdbool.h>
typedef struct {
    char ssid[33],password[64],host[64],ntp[64],key[65];
    unsigned port;
    bool automatic,files,updates,sync,sydney;
} Settings;
bool parse_settings(Settings *cfg,char *data);
void telnet_out(const uint8_t *bytes,unsigned count);
void console_reset(void);
void console_feed(uint8_t c);
unsigned console_row(uint8_t *dest);
