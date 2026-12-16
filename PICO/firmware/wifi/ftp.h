#pragma once
#include "console.h"
void ftp_begin(const Settings *c);
void ftp_poll(void);
void ftp_stop(void);
const char *ftp_status(void);
