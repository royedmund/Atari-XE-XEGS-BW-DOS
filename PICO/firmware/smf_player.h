#ifndef SMF_PLAYER_H
#define SMF_PLAYER_H
#include <stdint.h>
#include <stddef.h>
#include <stdbool.h>
/* Runs format 0/1 PPQN files, merging tracks by absolute tick.
 * Null callbacks perform validation without playback.
 * wait receives delta microseconds; send receives channel message.
 * Return 0 success, 1 invalid/unsupported, 2 stopped, 3 output failure.
 */
typedef bool (*smf_wait_fn)(uint64_t us, void *ctx);
typedef bool (*smf_send_fn)(uint8_t status,uint8_t a,uint8_t b,void *ctx);
/* SD playback accepts validated complete F0 events. A callback receives
 * bytes AFTER F0, including terminal F7. Segmented SysEx and standalone
 * F7 escape events are checked/skipped; the original strict API is kept
 * for the AXIOM editable sequence importer. */
typedef bool (*smf_sysex_fn)(const uint8_t *payload,size_t len,void *ctx);
int smf_run_ex(const uint8_t *data,size_t size,smf_wait_fn wait,smf_send_fn send,smf_sysex_fn sysex,void *ctx);
int smf_run(const uint8_t *data,size_t size,smf_wait_fn wait,smf_send_fn send,void *ctx);
#endif
