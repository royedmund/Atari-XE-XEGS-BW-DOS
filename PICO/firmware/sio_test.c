/* Identification-only SIO peripheral. No USB host or MIDI yet.
 * External non-inverting open-drain TX and safe input interfaces required.
 * Independently power Pico; do not connect Atari +5V.
 */
#include <stdint.h>
#include <stdbool.h>
#include "pico/stdlib.h"
#include "hardware/uart.h"
#ifdef ATARI_SD_DISK
#include "sio_disk.h"
#endif
#ifdef ATARI_USB_SCALE
#include <stdatomic.h>
#include "pico/multicore.h"
#include "usb_hcd.h"
#include "otg_midi.h"
#endif
#ifndef MIDI_DEVICE
#define MIDI_DEVICE 0x6d
#endif
#define PORT uart0
#define TX_PIN 0
#define RX_PIN 1
#define CMD_PIN 2

static uint8_t checksum(const uint8_t *p, unsigned n)
{
    unsigned sum = 0;
    while (n--) {
        sum += *p++;
        sum = (sum & 255u) + (sum >> 8);
    }
    return (uint8_t)sum;
}

static void send_bytes(const uint8_t *p, unsigned n)
{
    uart_write_blocking(PORT, p, n);
    uart_tx_wait_blocking(PORT);
}

static void send_byte(uint8_t b) { send_bytes(&b, 1); }

#ifdef ATARI_USB_SCALE
/* Only core 1 touches the native USB controller. Core 0 remains responsive
 * to Atari SIO during enumeration and the entire scale. */
enum { USB_WAIT=0, USB_READY=1, USB_PLAYING=2, USB_DONE=3, USB_ERROR=4 };
static atomic_uint usb_state = ATOMIC_VAR_INIT(USB_WAIT);
static unsigned usb_status(void) {
    return atomic_load_explicit(&usb_state, memory_order_acquire);
}
static void usb_set(unsigned s) {
    atomic_store_explicit(&usb_state, s, memory_order_release);
}
static unsigned request_scale(void) {
    unsigned s = usb_status();
    if (s == USB_READY || s == USB_DONE) {
        if (atomic_compare_exchange_strong_explicit(&usb_state, &s,
                USB_PLAYING, memory_order_acq_rel, memory_order_acquire))
            return USB_PLAYING;
    }
    return s; /* Busy requests coalesce; not ready/error cannot enqueue. */
}
static bool play_scale(void) {
    static const uint8_t notes[] =
        {60,62,64,65,67,69,71,72,71,69,67,65,64,62,60};
    if (!otg_send(0xb,0xb0,120,0,false) ||
        !otg_send(0xc,0xc0,0,0,false)) return false;
    sleep_ms(100);
    for (unsigned i=0; i<sizeof notes; ++i) {
        if (!otg_send(9,0x90,notes[i],90,false)) return false;
        sleep_ms(240);
        if (!otg_send(8,0x80,notes[i],0,false)) return false;
        sleep_ms(60);
    }
    return true;
}
static void usb_worker(void) {
    for (;;) {
        usb_set(USB_WAIT);
        hcd_init();
        while (hcd_port_speed()!=HCD_SPEED_FULL) sleep_ms(20);
        sleep_ms(150);
        if (hcd_port_speed()!=HCD_SPEED_FULL) continue;
        hcd_bus_reset();
        if (!otg_enumerate() || !otg_sound_ready()) {
            usb_set(USB_ERROR);
        } else {
            usb_set(USB_READY);
            while (hcd_port_speed()==HCD_SPEED_FULL) {
                if (usb_status()==USB_PLAYING) {
                    if (!play_scale()) { usb_set(USB_ERROR); break; }
                    usb_set(USB_DONE);
                }
                sleep_ms(2);
            }
        }
        /* No blind replay after an ambiguous transfer failure. Replug USB
         * to recover. Use SC-55 panic/reset if a note was left sounding. */
        while (hcd_port_speed()!=HCD_SPEED_NONE) sleep_ms(20);
    }
}
#endif

int main(void)
{
    uint8_t frame[5];
#ifdef ATARI_USB_SCALE
#ifdef ATARI_SD_DISK
    static const uint8_t id[8] = {'M','I','D','I',0,3,3,0};
#else
    static const uint8_t id[8] = {'M','I','D','I',0,2,1,0};
#endif
#else
    static const uint8_t id[8] = {'M','I','D','I',0,1,0,0};
#endif
    /* Steady LED confirms firmware has reached main(), even if SIO is idle. */
    gpio_init(PICO_DEFAULT_LED_PIN);
    gpio_set_dir(PICO_DEFAULT_LED_PIN, GPIO_OUT);
    gpio_put(PICO_DEFAULT_LED_PIN, true);

    uart_init(PORT, 19200);
    uart_set_format(PORT, 8, 1, UART_PARITY_NONE);
    uart_set_hw_flow(PORT, false, false);
    gpio_set_function(TX_PIN, GPIO_FUNC_UART);
    gpio_set_function(RX_PIN, GPIO_FUNC_UART);
    gpio_init(CMD_PIN);
    gpio_set_dir(CMD_PIN, GPIO_IN);
    gpio_pull_up(CMD_PIN);
#ifdef ATARI_USB_SCALE
    multicore_launch_core1(usb_worker);
#endif
#ifdef ATARI_SD_DISK
    sio_disk_mount();
#endif
    /* Wait for an idle bus rather than starting mid-command. */
    while (!gpio_get(CMD_PIN)) tight_loop_contents();
    while (true) {
        unsigned n = 0;
        bool invalid = false;
        while (gpio_get(CMD_PIN)) {
            if (uart_is_readable(PORT)) (void)uart_getc(PORT);
        }
        uint64_t deadline = time_us_64() + 20000;
        while (!gpio_get(CMD_PIN)) {
            while (uart_is_readable(PORT)) {
                uint8_t b = (uint8_t)uart_getc(PORT);
                if (n < sizeof frame) frame[n++] = b;
                else invalid = true;
            }
            if (time_us_64() >= deadline) {
                invalid = true;
                break;
            }
        }
        if (invalid) {
            while (!gpio_get(CMD_PIN)) {
                if (uart_is_readable(PORT)) (void)uart_getc(PORT);
            }
            continue;
        }
        /* The last byte should have finished before /COMMAND rises. */
        while (uart_is_readable(PORT)) {
            uint8_t b = (uint8_t)uart_getc(PORT);
            if (n < sizeof frame) frame[n++] = b;
            else invalid = true;
        }
        if (invalid || n != sizeof frame ||
            checksum(frame, 4) != frame[4])
            continue;
#ifdef ATARI_SD_DISK
        if (frame[0] == 0x31) {
            if (sio_disk_mounted()) {
                sleep_us(1000);
                if (gpio_get(CMD_PIN)) sio_disk_command(frame[1], (uint16_t)(frame[2] | ((uint16_t)frame[3]<<8)));
            }
            continue;
        }
#endif
        if (frame[0] != MIDI_DEVICE) continue;
        sleep_us(1000);
        if (!gpio_get(CMD_PIN)) continue;
        const uint8_t *reply = id;
#ifdef ATARI_USB_SCALE
        uint8_t status[8] = {0};
#endif
        if (frame[2] || frame[3]) {
            send_byte(0x4e);
            continue;
        }
        switch (frame[1]) {
        case 0x49: break;
#ifdef ATARI_USB_SCALE
        case 0x55: /* U: USB status, never triggers playback */
            status[0]='U'; status[1]='S'; status[2]='B'; status[3]='!';
            status[4]=(uint8_t)usb_status();
            reply=status;
            break;
        case 0x43: /* C: request C-major scale */
            status[0]='S'; status[1]='C'; status[2]='A'; status[3]='L';
            status[4]=(uint8_t)request_scale();
            reply=status;
            break;
#endif
        default:
            send_byte(0x4e);
            continue;
        }
        send_byte(0x41);
        sleep_us(1000);
        send_byte(0x43);
        sleep_us(1000);
        send_bytes(reply, sizeof id);
        send_byte(checksum(reply, sizeof id));
    }
}
