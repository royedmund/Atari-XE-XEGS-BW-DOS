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
int smf_run(const uint8_t *data,size_t size,smf_wait_fn wait,smf_send_fn send,void *ctx);
#endif
