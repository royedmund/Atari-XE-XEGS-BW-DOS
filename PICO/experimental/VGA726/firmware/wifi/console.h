#pragma once
#include <stdint.h>
#include <stdbool.h>
typedef struct {
    char ftp[64],path[128],user[48],pass[64];
    char ssid[33],password[64],host[64],ntp[64];
    unsigned port;
    int offset_hours;
    bool fixed_offset;
    bool files,updates,sync,sydney;
} Settings;
bool parse_settings(Settings *cfg,char *data);
void telnet_out(const uint8_t *bytes,unsigned count);
void console_reset(void);
void console_feed(uint8_t c);
unsigned console_row(uint8_t *dest);
void console_start(bool wide);
unsigned console_scrolls(void);
unsigned console_batch(uint8_t dest[40],bool quiet_cursor);
void console_size80(bool tall);
const uint8_t *console_attrs(void);
void console_raw(uint8_t c);
const uint8_t *console_cells(unsigned *pos);
bool console_reverse(void);
void console_serial(bool wired);
void console_key(uint8_t key);
