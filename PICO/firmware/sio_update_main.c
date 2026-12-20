/* Independent A/B updater-enabled SIO/MIDI target.
 * External non-inverting open-drain TX and safe input interfaces required.
 * Independently power Pico; do not connect Atari +5V.
 */
#include <stdint.h>
#include <stdbool.h>
#include "realtime.h"
#include "pico/stdlib.h"
#include "hardware/uart.h"
#ifdef ATARI_WIFI
#include "pc_files.h"
#include "wifi.h"
#include "hardware/resets.h"
#include "midi_demand.h"
#endif
#ifdef ATARI_SD_DISK
#include "sio_disk.h"
#include "fw_update.h"
#ifdef ATARI_FILE_TRANSFER
#include "sio_xfer.h"
#endif
#ifdef ATARI_SD_PLAYER
#include "sd_player.h"
#endif
#endif
#ifdef ATARI_USB_SCALE
#include <stdatomic.h>
#include "pico/multicore.h"
#include "usb_hcd.h"
#include "otg_midi.h"
#ifdef ATARI_GAIA_STUDIO
#include "gaia_session.h"
static gaia_session gs;
#endif
#ifdef ATARI_MIDIMON
#include "midi_rx.h"
#include "piano_thru.h"
#include "axiom_thru.h"
#include "axiom_seq.h"
#ifdef ATARI_SD_PLAYER
#include "axiom_files.h"
#endif
#endif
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
static void command_ack(bool sent){if(!sent)send_byte(0x41);}
static void command_reject(bool sent){send_byte(sent?0x45:0x4e);}

#ifdef ATARI_USB_SCALE
/* Only core 1 touches the native USB controller. Core 0 remains responsive
 * to Atari SIO during enumeration and the entire scale. */
enum { USB_WAIT=0, USB_READY=1, USB_PLAYING=2, USB_DONE=3, USB_ERROR=4 };
static atomic_uint usb_state = ATOMIC_VAR_INIT(USB_WAIT);
#ifdef ATARI_MIDIMON
static midi_rx_queue rxq;
static atomic_bool rx_requested,rx_available,rx_fault;
enum { LIVE_NONE=0, LIVE_PIANO=1, LIVE_AXIOM=2, LIVE_STARTING=3 };
static atomic_uint live_requested,live_active;
static axiom_live axiom;
static axiom_seq take;
static atomic_uint seq_mailbox,seq_summary,seq_elapsed,seq_duration;
#ifdef ATARI_SD_PLAYER
static atomic_uint seq_file_gate; /* 0 idle, 1 request, 2 granted, 3 refused */
#endif
static atomic_uint rx_last_poll;
static uint32_t rx_ms(void){return (uint32_t)(time_us_64()/1000u);}
static bool rx_lease(void){
    if(!atomic_load_explicit(&rx_requested,memory_order_acquire))return false;
    uint32_t last=atomic_load_explicit(&rx_last_poll,memory_order_acquire);
    return (uint32_t)(rx_ms()-last)<2000u;
}
/* Core 1 owns the take; core 0 only reads atomic telemetry and posts a
 * single command. State/count are packed together; time is approximate UI
 * telemetry, not used to schedule playback. */
static void seq_publish(void){
    atomic_store(&seq_elapsed,axseq_elapsed(&take,rx_ms()));
    atomic_store(&seq_duration,take.duration);
    atomic_store(&seq_summary,((unsigned)take.count<<8)|take.state|(take.loop?0x80u:0));
}
static void seq_reset(void){
    axseq_reset(&take);atomic_store(&seq_mailbox,0);seq_publish();
}
/* Core 1 owns live output and touched-channel state. The SIO core
 * requests a mode; STARTING also blocks playback/flash until init completes. */
static bool piano_busy(void){
#ifdef ATARI_GAIA_STUDIO
    if(gaia_busy(&gs))return true;
#endif
    return atomic_load(&live_requested)||atomic_load(&live_active);
}
static void live_cleanup(void){
    unsigned active=atomic_load(&live_active);
    bool ok=true;
    if(active==LIVE_PIANO)ok=piano_panic(otg_send);
    if(active==LIVE_AXIOM){ok=axiom_panic(&axiom,otg_send);seq_reset();}
    if(!ok)atomic_store(&rx_fault,true);
    atomic_store(&live_active,LIVE_NONE);
}
static void live_service(void){
    if(!rx_lease()||atomic_load(&rx_fault)||!atomic_load(&rx_available)){
        atomic_store(&live_requested,LIVE_NONE);live_cleanup();return;
    }
    unsigned wanted=atomic_load(&live_requested);
    if(atomic_load(&live_active)==wanted)return;
    live_cleanup();
    if(!wanted||atomic_load(&rx_fault)||!rx_lease()||atomic_load(&live_requested)!=wanted)return;
    atomic_store(&live_active,LIVE_STARTING);
    if(atomic_load(&live_requested)!=wanted||!rx_lease()){
        atomic_store(&live_active,LIVE_NONE);return;
    }
    if(wanted==LIVE_AXIOM)seq_reset();
    bool ok=wanted==LIVE_AXIOM?axiom_start(&axiom,otg_send):piano_start(otg_send);
    atomic_store(&live_active,wanted);
    if(!ok){
        atomic_store(&rx_fault,true);atomic_store(&live_requested,LIVE_NONE);live_cleanup();
    }
}
#ifdef ATARI_SD_PLAYER
/* No FatFs on USB core. Grant only when idle; ownership transfers using
 * seq_cst atomics. The SIO core renews the lease before returning ownership. */
static void seq_file_service(void){
    if(atomic_load(&seq_file_gate)!=1)return;
    bool ok=atomic_load(&live_active)==LIVE_AXIOM&&atomic_load(&live_requested)==LIVE_AXIOM&&
        rx_lease()&&!atomic_load(&rx_fault)&&!atomic_load(&seq_mailbox)&&
        take.state!=AX_RECORD&&take.state!=AX_PLAY;
    if(ok&&!axiom_panic(&axiom,otg_send)){atomic_store(&rx_fault,true);ok=false;}
    unsigned expected=1;
    if(!atomic_compare_exchange_strong(&seq_file_gate,&expected,ok?2u:3u)||!ok)return;
    while(atomic_load(&seq_file_gate)==2)sleep_ms(1);
    seq_publish();
}
static bool seq_file_acquire(void){
    unsigned expected=0;
    if(!atomic_compare_exchange_strong(&seq_file_gate,&expected,1))return false;
    uint64_t end=time_us_64()+200000u;
    while(atomic_load(&seq_file_gate)==1&&time_us_64()<end)sleep_ms(1);
    expected=1;atomic_compare_exchange_strong(&seq_file_gate,&expected,0);
    if(atomic_load(&seq_file_gate)==2)return true;
    atomic_store(&seq_file_gate,0);return false;
}
static void seq_file_release(void){
    atomic_store(&rx_last_poll,rx_ms());
    atomic_store(&seq_file_gate,0);
}
/* Z: 40-byte reply. AUX2 operation, AUX1 index. Directory snapshot
 * shares the existing MIDI browser. Never mutate a file without a gate. */
static void seq_file_reply(unsigned op,unsigned index,uint8_t reply[40]){
    memset(reply,0,40);memcpy(reply,"AXF!",4);
    if(op>8||index>64||(op==2&&index)||((op==1||op==3)&&!index)){
        reply[4]=AXF_NAME;return;
    }
    if(op==0&&index){mp_directory_reply(index,reply);memcpy(reply,"AXF!",4);if(reply[4])reply[4]=AXF_DIR;return;}
    if(!seq_file_acquire()){reply[4]=AXF_BUSY;return;}
    if(op>=4){
        char path[24]={0};
        reply[4]=(uint8_t)axfile_tutor(&take,op,index,path);
        if(!reply[4])memcpy(reply+8,path+9,strlen(path+9));
    }else if(op==0){
        mp_directory_refresh();mp_directory_reply(0,reply);memcpy(reply,"AXF!",4);
        if(reply[4])reply[4]=AXF_DIR;
    }else{
        char path[24]={0};
        if(op!=2&&!mp_directory_path(index,path))reply[4]=AXF_NAME;
        else if(op==1)reply[4]=(uint8_t)axfile_open(&take,path);
        else reply[4]=(uint8_t)axfile_save(&take,path,op==3);
        if(path[0])memcpy(reply+8,path+8,strlen(path+8));
    }
    seq_file_release();
}
#endif
static void rx_service(void){
#ifdef ATARI_SD_PLAYER
    seq_file_service();
#endif
    live_service();
    if(!rx_lease()||!atomic_load(&rx_available)||atomic_load(&rx_fault))return;
    if(atomic_load(&live_active)==LIVE_AXIOM && atomic_load(&live_requested)==LIVE_AXIOM){
        unsigned cmd=atomic_exchange(&seq_mailbox,0);
        if((cmd&&!axseq_command(&take,&axiom,otg_send,cmd,rx_ms()))||
            !axseq_tick(&take,&axiom,otg_send,rx_ms())){
            atomic_store(&rx_fault,true);atomic_store(&live_requested,LIVE_NONE);live_cleanup();return;
        }
        seq_publish();
    }
    uint8_t packet[64];uint16_t n=0;
    int rc=otg_receive(packet,&n);
    if(rc<0){atomic_store(&rx_fault,true);atomic_store(&live_requested,LIVE_NONE);live_cleanup();return;}
    if(rc>0&&rx_lease()){
        uint32_t received=rx_ms();rx_ingest(&rxq,received,packet,n);
        unsigned mode=atomic_load(&live_active);
        if(n<=64&&!(n&3u)&&(mode==LIVE_PIANO||mode==LIVE_AXIOM)){
            for(unsigned i=0;i<n&&rx_lease()&&atomic_load(&live_requested)==mode;i+=4){
                bool ok=mode==LIVE_AXIOM?axseq_packet(&take,&axiom,otg_send,packet+i,received):piano_packet(otg_send,packet+i);
                if(!ok){
                    atomic_store(&rx_fault,true);atomic_store(&live_requested,LIVE_NONE);live_cleanup();break;
                }
            }
        }
    }
}
#endif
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
#ifdef ATARI_WIFI
/* A GAIA editor can pause indefinitely for user input between two
 * requests. Keep its device and undo cache until DOS resumes disk I/O. */
static bool gaia_foreground;
static void midi_idle_check(void) {
    if(gaia_foreground)return;
    if(!midi_running() || time_us_64()<midi_deadline)return;
    if(usb_status()==USB_PLAYING
#ifdef ATARI_MIDIMON
       || piano_busy() || rx_lease()
#endif
    ){
        midi_deadline=time_us_64()+30000000;
        return;
    }
    midi_stop_request();
}
#else
static bool midi_running(void){return true;}
#endif

static void usb_worker(void) {
    fw_core1_init();
    for (;;) {
        fw_core1_checkpoint();
#ifdef ATARI_WIFI
        if(!midi_running()){
            if(atomic_load(&midi_mode)==MIDI_STOPPING){
                reset_block_num(RESET_USBCTRL);
                usb_set(USB_WAIT);
#ifdef ATARI_MIDIMON
                atomic_store(&rx_available,false);
                atomic_store(&rx_requested,false);
                rx_discard(&rxq);
#endif
                atomic_store(&midi_mode,MIDI_OFF);
            }
            /* Remain available for flash lockout without touching USB. */
            sleep_ms(10);
            continue;
        }
#endif
        usb_set(USB_WAIT);
#ifdef ATARI_MIDIMON
        atomic_store(&rx_available,false);atomic_store(&rx_fault,false);
#endif
#ifdef ATARI_SD_PLAYER
        mp_abort();
#endif
        hcd_init();
        while (midi_running() && hcd_port_speed()!=HCD_SPEED_FULL) { fw_core1_checkpoint(); sleep_ms(20); }
        if(!midi_running())continue;
        sleep_ms(150);
        if (!midi_running() || hcd_port_speed()!=HCD_SPEED_FULL) continue;
        hcd_bus_reset();
        if (!otg_enumerate() || !otg_sound_ready()) {
            usb_set(USB_ERROR);
        } else {
#ifdef ATARI_MIDIMON
            atomic_store(&rx_available,otg_has_input());
#endif
            usb_set(USB_READY);
            while (midi_running() && hcd_port_speed()==HCD_SPEED_FULL) {
                fw_core1_checkpoint();
                if (usb_status()==USB_PLAYING) {
#ifdef ATARI_MIDIMON
                    atomic_store(&live_requested,LIVE_NONE);live_cleanup();
#endif
                    bool ok;
#ifdef ATARI_SD_PLAYER
                    if (mp_state()==MP_PLAYING) ok=mp_play();
                    else ok=play_scale();
#else
                    ok=play_scale();
#endif
                    if (!ok) { usb_set(USB_ERROR); break; }
                    usb_set(USB_DONE);
                }
#ifdef ATARI_MIDIMON
                else {
#ifdef ATARI_GAIA_STUDIO
                    if(gaia_busy(&gs)){
                        gaia_session_tick(&gs,rx_ms(),otg_send);
                        if(gaia_busy(&gs)){
                            uint8_t buf[64];uint16_t n=0;
                            int rc=otg_receive(buf,&n);
                            if(rc<0)break;
                            else if(rc>0&&n<=sizeof buf)gaia_session_receive(&gs,buf,n);
                            sleep_us(100);
                            continue;
                        }
                    }else
#endif
                    rx_service();
                }
#endif
                sleep_ms(2);
            }
        }
 #ifdef ATARI_MIDIMON
        atomic_store(&rx_available,false);
#ifdef ATARI_GAIA_STUDIO
        gaia_session_disconnect(&gs);
#endif
        atomic_store(&live_requested,LIVE_NONE);atomic_store(&live_active,LIVE_NONE);
        atomic_store(&rx_requested,false);seq_reset();
#endif
        /* No blind replay after an ambiguous transfer failure. Replug USB
         * to recover. Use SC-55 panic/reset if a note was left sounding. */
        while (midi_running() && hcd_port_speed()!=HCD_SPEED_NONE) { fw_core1_checkpoint(); sleep_ms(20); }
    }
}
#endif

int main(void)
{
    uint8_t frame[5];
#ifdef ATARI_USB_SCALE
#ifdef ATARI_SD_DISK
#ifdef ATARI_SD_PLAYER
#ifdef ATARI_TRACKER
    static const uint8_t id[8] = {'M','I','D','I',ATARI_FW_MAJOR,ATARI_FW_MINOR,255,ATARI_FW_PATCH};
#else
    static const uint8_t id[8] = {'M','I','D','I',ATARI_FW_MAJOR,ATARI_FW_MINOR,31,ATARI_FW_PATCH};
#endif
#else
    static const uint8_t id[8] = {'M','I','D','I',ATARI_FW_MAJOR,ATARI_FW_MINOR,7,ATARI_FW_PATCH};
#endif
#else
    static const uint8_t id[8] = {'M','I','D','I',0,2,1,0};
#endif
#else
    static const uint8_t id[8] = {'M','I','D','I',0,1,0,0};
#endif
    /* Steady LED confirms firmware has reached main(), even if SIO is idle. */
#ifndef ATARI_WIFI
    gpio_init(PICO_DEFAULT_LED_PIN);
    gpio_set_dir(PICO_DEFAULT_LED_PIN, GPIO_OUT);
    gpio_put(PICO_DEFAULT_LED_PIN, true);
#endif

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
    /* A journal fault is a media-recovery state, not grounds to boot an
     * older image that might expose an inconsistent partition. The disk
     * recovery gate remains closed even if the firmware is accepted. */
    fw_boot_accept(sio_disk_mounted()||sio_disk_patch_fault());
#endif
    /* Wait for an idle bus rather than starting mid-command. */
    while (!gpio_get(CMD_PIN)) tight_loop_contents();
    while (true) {
        unsigned n = 0;
        bool invalid = false;
        while (gpio_get(CMD_PIN)) {
#ifdef ATARI_SD_PLAYER
            mp_service();
            if(!gpio_get(CMD_PIN))break;
#endif
            if (uart_is_readable(PORT)) (void)uart_getc(PORT);
#ifdef ATARI_WIFI
            if (!wifi_active) {
                static uint16_t divider;
                if(++divider==0)midi_idle_check();
                continue;
            }
            bool allowed = !fw_busy() && !sio_xfer_active() && usb_status()!=USB_PLAYING;
#ifdef ATARI_MIDIMON
            allowed = allowed && !piano_busy();
#endif
            pc_files_poll();
            if(gpio_get(CMD_PIN))wifi_poll(allowed);
#endif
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
#ifdef ATARI_WIFI
        /* Read-only service discovery precedes the radio shutdown and disk
         * ownership gates. Neither operation starts USB or Wi-Fi. The
         * destructive player peak poll is allowed only for active MIDI. */
        if(frame[0]==MIDI_DEVICE&&frame[1]==RT_COMMAND){
            static uint8_t seq;
            uint8_t reply[RT_BYTES],caps=RT_CAP_WIFI;
            bool busy=fw_busy()||sio_xfer_active()||pc_files_busy();
            uint8_t flags=(midi_running()?RT_MIDI_ACTIVE:0)|
                          (wifi_active?RT_WIFI_ACTIVE:0)|(busy?RT_MAINTENANCE:0);
#if defined(ATARI_SD_PLAYER) && defined(ATARI_TRACKER)
            caps|=RT_CAP_PLAYER;
#endif
#ifdef ATARI_MIDIMON
            caps|=RT_CAP_RX;
#endif
#ifdef ATARI_GAIA_STUDIO
            caps|=RT_CAP_GAIA;
#endif
            sleep_us(1000);
            if(!gpio_get(CMD_PIN))continue;
            if(!rt_allowed(frame[2],frame[3],caps,flags)){
                send_byte(0x4e);continue;
            }
            rt_header(reply,frame[2],++seq,caps,flags,(uint8_t)usb_status());
#if defined(ATARI_SD_PLAYER) && defined(ATARI_TRACKER)
            if(frame[2]==RT_PLAYER){
                uint8_t peaks[56],meta[40];
                mp_peak_reply(peaks);mp_metadata_reply(1,meta);
                rt_player(reply,peaks,meta);
                midi_deadline=time_us_64()+30000000;
            }
#endif
            send_byte(0x41);sleep_us(1000);send_byte(0x43);sleep_us(1000);
            send_bytes(reply,sizeof reply);send_byte(checksum(reply,sizeof reply));
            continue;
        }
#endif
#ifdef ATARI_WIFI
        /* Explicit PC upload maintenance session: do not start SIO operations
         * (including MIDI/flash) while the staging file is open. */
        /* PCSYNC's single private command remains available while ordinary
         * Atari SIO is locked. All other commands follow the existing gate. */
        if(frame[0]==MIDI_DEVICE&&frame[1]==0x68&&frame[3]==0x53){
            bool allowed=!fw_busy()&&!sio_xfer_active()&&usb_status()!=USB_PLAYING;
#ifdef ATARI_MIDIMON
            allowed=allowed&&!piano_busy();
#endif
            uint8_t reply[8];
            sleep_us(1000);
            if(!gpio_get(CMD_PIN))continue;
            if(!pc_sync_reply(frame[2],allowed,reply)){send_byte(0x4e);continue;}
            send_byte(0x41);sleep_us(1000);send_byte(0x43);sleep_us(1000);
            send_bytes(reply,sizeof reply);send_byte(checksum(reply,sizeof reply));
            pc_sync_service();
            continue;
        }
        if(frame[0]==MIDI_DEVICE&&frame[1]==0x71){
            uint8_t row[48];
            sleep_us(1000);
            if(!gpio_get(CMD_PIN))continue;
            if(fw_busy()||sio_xfer_active()||usb_status()==USB_PLAYING||
#ifdef ATARI_MIDIMON
               piano_busy()||
#endif
               (!wifi_active&&pc_files_busy())){send_byte(0x4e);continue;}
            // ACK promptly. Radio initialisation may take longer than T2.
            send_byte(0x41);sleep_us(1000);
            if(!wifi_active){
#ifdef ATARI_SD_PLAYER
                mp_stop();
#endif
                midi_stop_request();
                if(!midi_wait_stopped()){send_byte(0x45);continue;}
            }
            if(!wifi_reply(frame[2],frame[3],row)){send_byte(0x45);continue;}
            send_byte(0x43);sleep_us(1000);
            send_bytes(row,48);send_byte(checksum(row,48));continue;
        }
        /* A MIDI command must first ACK before a potentially slow radio
         * shutdown. A locked PC transfer retains ownership. */
        if(wifi_active && !(frame[0]==MIDI_DEVICE && midi_command(frame[1])))wifi_stop();
        if(pc_files_busy()) continue;
#endif
#ifdef ATARI_SD_DISK
        if (frame[0] == 0x31
#ifdef ATARI_FOUR_DRIVES
            || (frame[0]>=0x32 && frame[0]<=0x34)
#endif
#ifdef ATARI_PICOHD
            || frame[0]==0x38
#endif
        ) {
#ifdef ATARI_WIFI
            gaia_foreground=false;
#endif
            unsigned unit=frame[0]-0x30;
            if(!sio_disk_unit_mounted(unit))continue;
            /* Allow read/status during maintenance so a failed host session can reload PICOUPD; forbid writes. */
            if (fw_busy() && (frame[1]==0x50 || frame[1]==0x57)) { sleep_us(1000); if(gpio_get(CMD_PIN)) send_byte(0x4e); continue; }
            if (sio_disk_unit_mounted(unit)) {
                sleep_us(1000);
                if (gpio_get(CMD_PIN)) sio_disk_unit_command(unit,frame[1], (uint16_t)(frame[2] | ((uint16_t)frame[3]<<8)));
            }
            continue;
        }
#endif
        if (frame[0] != MIDI_DEVICE) continue;
        sleep_us(1000);
        if (!gpio_get(CMD_PIN)) continue;
        bool early_ack=false;
#ifdef ATARI_WIFI
        /* Radio shutdown and cold USB discovery can take
         * longer than the SIO command ACK window. Bound the data wait. */
        if(midi_command(frame[1])){
            if(fw_busy() || sio_xfer_active()){send_byte(0x4e);continue;}
            if(!midi_running()){
                send_byte(0x41);early_ack=true;
            }
            if(wifi_active)wifi_stop();
#ifdef ATARI_GAIA_STUDIO
            if(frame[1]!=0x6c)gaia_foreground=false;
            else if(frame[2])gaia_foreground=frame[2]<GAIA_CAP_OP || frame[2]>=GAIA_EDIT_BASE;
#endif
            if(!midi_start()){send_byte(0x45);continue;}
            if(early_ack){
                uint64_t end=time_us_64()+750000;
                while(usb_status()==USB_WAIT && time_us_64()<end)sleep_ms(1);
            }
        }
#endif
#ifdef ATARI_GAIA_STUDIO
        /* GSH protocol uses previously unused 0x6c, not legacy G (updater). */
        if(frame[1]==0x6c){
            unsigned op=frame[2];uint8_t reply[GAIA_REPLY];
            if(op==GAIA_CAP_OP&&!frame[3]&&!fw_busy()){
                gaia_capability_reply(ATARI_FW_MAJOR,ATARI_FW_MINOR,ATARI_FW_PATCH,reply);
            }else if(op==MIDI_PROFILE_OP){
                if(fw_busy()||!midi_profile_reply(&gs,frame[3],reply)){command_reject(early_ack);continue;}
            }else if(!op){
                if(frame[3]||fw_busy()){command_reject(early_ack);continue;}
                gaia_session_reply(&gs,reply);
            }else{
                unsigned gates=(fw_busy()?GG_FW:0)|(!atomic_load(&rx_available)?GG_RX:0)|
                    (atomic_load(&rx_fault)?GG_FAULT:0)|(usb_status()==USB_PLAYING?GG_PLAY:0)|
                    (rx_lease()?GG_LEASE:0)|
                    ((atomic_load(&live_requested)||atomic_load(&live_active))?GG_LIVE:0);
#ifdef ATARI_FILE_TRANSFER
                if(sio_xfer_active())gates|=GG_XFER;
#endif
                unsigned reason=gaia_admit_reason(&gs,op,frame[3],gates);
                if(!reason&&!gaia_submit_aux(&gs,op,frame[3])){reason=gaia_admit_reason(&gs,op,frame[3],gates);if(!reason)reason=GE_GATE_BUSY;}
                if(reason){
                    if(op==12||op==13||(op>=GAIA_EDIT_BASE&&op<GAIA_EDIT_BASE+GAIA_EDIT_COUNT))
                        gaia_admission_reply(op,frame[3],reason,reply);
                    else{command_reject(early_ack);continue;}
                }else gaia_session_reply(&gs,reply);
            }
            command_ack(early_ack);sleep_us(1000);send_byte(0x43);sleep_us(1000);
            send_bytes(reply,sizeof reply);send_byte(checksum(reply,sizeof reply));continue;
        }
        /* No competing MIDI, updater or FAT transfer commands during a request. */
        if(gaia_busy(&gs)){command_reject(early_ack);continue;}
#endif
#ifdef ATARI_FILE_TRANSFER
        if((frame[1]>=0x60 && frame[1]<=0x65)||frame[1]==0x67){
            if(fw_busy() || (usb_status()==USB_PLAYING && frame[1]!=0x65)){
                command_reject(early_ack);continue;
            }
            sio_xfer_command(frame[1],(uint16_t)(frame[2]|((uint16_t)frame[3]<<8)));
            continue;
        }
        if(sio_xfer_active() && (frame[1]==0x47 || frame[1]==0x50 || frame[1]==0x43)){
            command_reject(early_ack);continue;
        }
#endif
#ifdef ATARI_MIDIMON
        if(piano_busy() && (frame[1]==0x47 || frame[1]==0x4a || frame[1]==0x50 || frame[1]==0x43)){
            command_reject(early_ack);continue;
        }
#endif
        if (frame[1]==0x46 || frame[1]==0x47 || frame[1]==0x48 || frame[1]==0x4a) {
            uint8_t fw[16];
            uint16_t aux=(uint16_t)(frame[2]|((uint16_t)frame[3]<<8));
            if ((frame[1]==0x47 && usb_status()==USB_PLAYING) || !fw_command(frame[1],aux,fw)) { command_reject(early_ack); continue; }
            command_ack(early_ack); sleep_us(1000); send_byte(0x43); sleep_us(1000);
            send_bytes(fw,sizeof fw); send_byte(checksum(fw,sizeof fw));
            fw_tick(); continue;
        }
#ifdef ATARI_MIDIMON
#ifdef ATARI_SD_PLAYER
        if(frame[1]==0x5a){ /* Z: AXIOM SD file browser */
            uint8_t reply[40];
            if(fw_busy()||usb_status()==USB_PLAYING){command_reject(early_ack);continue;}
#ifdef ATARI_FILE_TRANSFER
            if(sio_xfer_active()){command_reject(early_ack);continue;}
#endif
            command_ack(early_ack);
            seq_file_reply(frame[3],frame[2],reply);
            sleep_us(1000);send_byte(0x43);sleep_us(1000);
            send_bytes(reply,sizeof reply);send_byte(checksum(reply,sizeof reply));continue;
        }
#endif
        if(frame[1]==0x59){ /* Y: Axiom sequencer status / transport */
            unsigned op=frame[2];
            if(frame[3]>1||fw_busy()||(op!=0&&op!=AX_STOP&&op!=AX_PLAY_CMD&&op!=AX_LOOP_CMD&&op!=AX_RECORD_CMD)){
                command_reject(early_ack);continue;
            }
            if(op){
                if(atomic_load(&live_active)!=LIVE_AXIOM||atomic_load(&live_requested)!=LIVE_AXIOM||!rx_lease()||atomic_load(&rx_fault)){
                    command_reject(early_ack);continue;
                }
                if(op==AX_STOP)atomic_store(&seq_mailbox,op);
                else {
                    unsigned expected=0;
                    if(!atomic_compare_exchange_strong(&seq_mailbox,&expected,op)){command_reject(early_ack);continue;}
                }
            }
            uint8_t reply[16]={'A','X','S','!',(uint8_t)(frame[3]+1)};
            unsigned summary=atomic_load(&seq_summary);
            reply[5]=(uint8_t)(frame[3]?summary:summary&0x7fu);reply[6]=(uint8_t)(summary>>8);reply[7]=(uint8_t)(summary>>16);
            rx_le32(reply+8,atomic_load(&seq_elapsed));rx_le32(reply+12,atomic_load(&seq_duration));
            command_ack(early_ack);sleep_us(1000);send_byte(0x43);sleep_us(1000);
            send_bytes(reply,sizeof reply);send_byte(checksum(reply,sizeof reply));continue;
        }
        if(frame[1]==0x52){ /* R: native receive discovery / poll / stop */
            uint8_t reply[RX_REPLY];
            unsigned op=frame[2];
            if(frame[3]||op>4||fw_busy()||(op>=3 && (usb_status()==USB_PLAYING ||
                !atomic_load(&rx_available)||atomic_load(&rx_fault)))){command_reject(early_ack);continue;}
            if(op==1||op==3||op==4){
                atomic_store_explicit(&rx_last_poll,rx_ms(),memory_order_release);
                atomic_store_explicit(&rx_requested,true,memory_order_release);
                atomic_store(&live_requested,op==4?LIVE_AXIOM:op==3?LIVE_PIANO:LIVE_NONE);
            }else if(op==2){
                atomic_store(&live_requested,LIVE_NONE);
                atomic_store_explicit(&rx_requested,false,memory_order_release);
                rx_discard(&rxq);
            }
            uint8_t flags=(atomic_load(&rx_available)?1:0)|
                (usb_status()==USB_PLAYING?2:0)|(atomic_load(&rx_fault)?4:0)|
                (rx_lease()?8:0)|(atomic_load(&live_active)==LIVE_PIANO?16:0)|
                (atomic_load(&live_active)==LIVE_AXIOM?32:0);
            rx_reply(&rxq,flags,op==1||op==3||op==4,reply);
            command_ack(early_ack);sleep_us(1000);send_byte(0x43);sleep_us(1000);
            send_bytes(reply,sizeof reply);send_byte(checksum(reply,sizeof reply));continue;
        }
#endif
#ifdef ATARI_SD_PLAYER
#ifdef ATARI_TRACKER
        if(frame[1]==0x4d){ /* M: counter and selected GM instrument */
            uint8_t reply[40];
            if(frame[3]||frame[2]<1||frame[2]>16){command_reject(early_ack);continue;}
            mp_metadata_reply(frame[2],reply);
            command_ack(early_ack);sleep_us(1000);send_byte(0x43);sleep_us(1000);
            send_bytes(reply,sizeof reply);send_byte(checksum(reply,sizeof reply));continue;
        }
        if(frame[1]==0x54 || frame[1]==0x56) { /* T: legacy snapshot; V: interval peaks */
            uint8_t reply[56];
            if(frame[2]||frame[3]) {command_reject(early_ack);continue;}
            if(frame[1]==0x56){mp_peak_reply(reply);reply[7]=(uint8_t)usb_status();}
            else mp_tracker_reply(reply);
            command_ack(early_ack);sleep_us(1000);send_byte(0x43);sleep_us(1000);
            send_bytes(reply,sizeof reply);send_byte(checksum(reply,sizeof reply));
            continue;
        }
#endif
        if(frame[1]==0x44) { /* D: refresh or read directory snapshot */
            unsigned index=frame[2],op=frame[3];
            uint8_t reply[40];
            if(index>64||op>5||fw_busy()||(op&&usb_status()==USB_PLAYING)) {
                command_reject(early_ack); continue;
            }
            command_ack(early_ack);
            if(op)mp_browser_reply(op,index,reply);
            else{
                if(!index)mp_directory_refresh();
                mp_directory_reply(index,reply);
            }
            sleep_us(1000); send_byte(0x43); sleep_us(1000);
            send_bytes(reply,sizeof reply);send_byte(checksum(reply,sizeof reply));
            continue;
        }
        if(frame[1]==0x4c || frame[1]==0x4e || frame[1]==0x50 || frame[1]==0x51 || frame[1]==0x58) {
            unsigned aux=frame[2]|((unsigned)frame[3]<<8);
            uint8_t reply[8];
            if ((frame[1]==0x4c && (aux<1||aux>9)) ||
                (frame[1]==0x4e && (frame[2]<1||frame[2]>64||frame[3]>1)) ||
                (frame[1]!=0x4c && frame[1]!=0x4e && aux && !(frame[1]==0x50 && (aux==10||(aux>=80&&aux<=83)))) ||
                (fw_busy() && frame[1]!=0x51)) { command_reject(early_ack); continue; }
            if(frame[1]==0x4c) {
                if(usb_status()!=USB_PLAYING) mp_select(aux);
            } else if(frame[1]==0x4e) {
                if(usb_status()==USB_PLAYING||!(frame[3]?mp_browser_select(frame[2]):mp_select_entry(frame[2]))) {command_reject(early_ack);continue;}
            } else if(frame[1]==0x50) {
                unsigned expected=usb_status();
                if((expected==USB_READY||expected==USB_DONE)&&mp_start_multi(aux==10||(aux&1),aux<80?0:1+(aux-80)/2)) {
                    if(!atomic_compare_exchange_strong_explicit(&usb_state,&expected,USB_PLAYING,
                          memory_order_acq_rel,memory_order_acquire)) mp_abort();
                }
            } else if(frame[1]==0x58) mp_stop();
            mp_reply(reply); reply[7]=(uint8_t)usb_status();
            command_ack(early_ack); sleep_us(1000); send_byte(0x43); sleep_us(1000);
            send_bytes(reply,sizeof reply); send_byte(checksum(reply,sizeof reply));
            if(frame[1]==0x4c||frame[1]==0x4e) mp_load();
            continue;
        }
#endif
        const uint8_t *reply = id;
#ifdef ATARI_USB_SCALE
        uint8_t status[8] = {0};
#endif
        if (frame[2] || frame[3]) {
            command_reject(early_ack);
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
            if(fw_busy()) { command_reject(early_ack); continue; }
            status[4]=(uint8_t)request_scale();
            reply=status;
            break;
#endif
        default:
            command_reject(early_ack);
            continue;
        }
        command_ack(early_ack);
        sleep_us(1000);
        send_byte(0x43);
        sleep_us(1000);
        send_bytes(reply, sizeof id);
        send_byte(checksum(reply, sizeof id));
    }
}
