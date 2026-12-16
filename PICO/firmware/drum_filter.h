#ifndef DRUM_FILTER_H
#define DRUM_FILTER_H
#include <stdint.h>
#include <stdbool.h>

/* Called only for decoded SMF channel voice messages. Keep the stop/panic
 * path independent so all channels still get sustain off and all notes off. */
static inline bool drum_event_allowed(uint8_t status,bool mute_ch10){
    return !mute_ch10 || (status & 15u)!=9u;
}
#endif
