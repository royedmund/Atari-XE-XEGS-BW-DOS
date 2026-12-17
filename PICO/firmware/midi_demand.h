#pragma once
#include <stdatomic.h>
#include <stdbool.h>
#include <stdint.h>

/* Core 0 requests changes. Only the USB worker acknowledges a stopped
 * controller. Never cancel a stop while the worker is tearing down. */
enum { MIDI_OFF, MIDI_ON, MIDI_STOPPING };
static atomic_uint midi_mode;
static uint64_t midi_deadline;
static bool midi_command(uint8_t cmd) {
    switch(cmd) {
    case 0x43: case 0x44: case 0x4c: case 0x4d: case 0x4e:
    case 0x50: case 0x51: case 0x52: case 0x54: case 0x55:
    case 0x56: case 0x58: case 0x59: case 0x5a: case 0x6c:
        return true;
    default: return false;
    }
}
static bool midi_running(void) { return atomic_load(&midi_mode)==MIDI_ON; }
static void midi_stop_request(void) {
    unsigned on=MIDI_ON;
    atomic_compare_exchange_strong(&midi_mode,&on,MIDI_STOPPING);
}
static bool midi_wait_stopped(void) {
    uint64_t end=time_us_64()+1000000;
    while(atomic_load(&midi_mode)!=MIDI_OFF) {
        if(time_us_64()>=end)return false;
        sleep_ms(1);
    }
    return true;
}
static bool midi_start(void) {
    if(!midi_running()) {
        if(!midi_wait_stopped())return false;
        atomic_store(&midi_mode,MIDI_ON);
    }
    midi_deadline=time_us_64()+30000000;
    return true;
}
