#ifndef SD_PLAYER_H
#define SD_PLAYER_H
#include <stdint.h>
#include <stdbool.h>
enum { MP_IDLE,MP_LOADING,MP_LOADED,MP_PLAYING,MP_DONE,MP_STOPPED,MP_ERROR };
enum { MP_E_NONE,MP_E_FILE,MP_E_SIZE,MP_E_SMF,MP_E_USB };
unsigned mp_state(void);
void mp_select(unsigned slot);
bool mp_select_entry(unsigned n);
void mp_directory_refresh(void);
void mp_browser_reply(unsigned op,unsigned n,uint8_t r[40]);
bool mp_browser_select(unsigned n);
void mp_directory_reply(unsigned n,uint8_t r[40]);
bool mp_directory_path(unsigned n,char path[24]);
void mp_load(void);
void mp_service(void);
bool mp_start(void);
bool mp_start_multi(bool muted,unsigned mode);
bool mp_start_filtered(bool mute_ch10);
void mp_stop(void);
bool mp_play(void);
void mp_abort(void);
void mp_reply(uint8_t r[8]);
#ifdef ATARI_TRACKER
void mp_tracker_reply(uint8_t r[56]);
void mp_peak_reply(uint8_t r[56]);
void mp_metadata_reply(unsigned channel,uint8_t r[40]);
#endif
#endif
