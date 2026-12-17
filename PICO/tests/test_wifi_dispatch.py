"""Drive the actual firmware dispatcher with mock UART, clock and disk APIs."""
from pathlib import Path
import subprocess
import tempfile

fw=Path(__file__).resolve().parents[1]/"firmware"
test=r'''
#include <assert.h>
#include <stdint.h>
#include <stdbool.h>
#define ATARI_WIFI
#define ATARI_FW_MAJOR 0
#define ATARI_FW_MINOR 7
#define ATARI_FW_PATCH 6
#define ATARI_PC_TERMINAL
static uint64_t mock_time;
static struct {unsigned dr,rsr;} hw;
#define uart_get_hw(...) (&hw)
#define uart_is_readable(...) false
#define uart_puts(...) assert(0)
#define uart_init(...)
#define uart_set_format(...)
#define uart_set_hw_flow(...)
#define gpio_set_function(...)
#define gpio_pull_up(...)
#define gpio_get(...) 1
#define irq_set_exclusive_handler(...)
#define irq_set_enabled(...)
#define uart_set_irq_enables(...)
#define uart_tx_wait_blocking(...)
#define uart_set_baudrate(...)
#define uart_putc_raw(...)
#define save_and_disable_interrupts() 0
#define restore_interrupts(...)
#define time_us_64() mock_time
typedef unsigned FIL,FRESULT,UINT;
typedef struct {unsigned fattrib;} FILINFO;
enum {FR_OK,FR_NO_FILE,AM_DIR,AM_HID,AM_RDO,AM_SYS};
#define f_open(...) 1
#define f_close(...) 0
#define f_read(...) 1
#define f_write(...) 1
#define f_sync(...) 0
#define f_size(...) 0
#define f_unlink(...) 0
#define f_rename(...) 0
#define f_stat(...) FR_NO_FILE
#define fw_invalidate_package()
#define PC_MIDI_DIR "0:/MIDI/"
#define XFER_DIR "0:/TRANSFER/"
#define transfer_area_entry(...) 1
#define pc_midi_name(...) false
#define transfer_safe_name(...) false
#define xfer_name(...) false
#define sio_disk_geometry(u,n,s) (*(n)=65535,*(s)=256,true)
#define sio_disk_patch_fault() false
#define sio_disk_patch_available() true
#define sio_disk_patch_drive_available(u) true
#define sio_disk_patch_result() 0
#define sio_disk_patch_apply_pending() true
#define sio_disk_patch_prepare(...) false
#define sio_disk_patch_validate(...) false
#define sio_disk_patch_detail() "TEST"
#define sio_disk_read_pc(...) false
#include "pc_serial.c"

static void check(const char *request,const char *expected){
    char cmd[300],reply[544];
    strcpy(cmd,request);
    pc_network(cmd,reply,true,false);
    if(strcmp(reply,expected)){
        fprintf(stderr,"%s expected %s got %s\n",request,expected,reply);
        assert(false);
    }
}
int main(void){
    uint8_t buf[8];
    assert(pc_sync_reply(1,true,buf));
    pc_rx[0]='X';pc_rx_head=1;pc_serial_poll(true);
    assert(used==1);
    check("PING","PICO-PC 2\n");
    check("HDBEGIN 2","GEOM 65535 256\n");
    assert(hd_unit==2);
    check("HDEND","OK\n");
    pc_network_end();
    pc_rx[1]=0x100;pc_rx_head=2;pc_serial_poll(true);
    assert(discard);
    check("PING","PICO-PC 2\n");
    pc_network_end();
    active=true;check("PING","ERR BUSY SERIAL_TRANSFER");
    pc_network_end();assert(active);active=false;
    hd_unit=2;check("PING","ERR BUSY SERIAL_DRIVE");
    pc_network_end();assert(hd_unit==2);hd_unit=0;
    mock_time=11000000;check("PING","ERR SYNC STALE\n");
    assert(pc_sync_reply(0,true,buf));
    check("PING","PICO-PC 2\n");
    hd_hold=true;
    check("HDINSTALL","OK\n");
    assert(pc_sync_reply(0,true,buf));pc_sync_service();
    assert(pc_sync_reply(3,true,buf));
    check("SYNCSTATUS","SYNC REBOOT_ACK\n");
    pc_network_end();
}
'''
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)
    for header in ('pico/stdlib.h','hardware/uart.h','hardware/structs/uart.h',
                   'hardware/irq.h','hardware/sync.h','ff.h','fw_update.h',
                   'sio_disk.h','xfer_name.h','transfer_dir.h'):
        (root/header).parent.mkdir(exist_ok=True,parents=True)
        (root/header).touch()
    (root/'pc_serial.c').write_bytes((fw/'pc_serial.c').read_bytes())
    (root/'dispatch.c').write_text(test)
    subprocess.run(['cc','-std=c11','-fsanitize=undefined','-I',str(root),'-I',str(fw),
                    str(root/'dispatch.c'),'-o',str(root/'dispatch')],check=True)
    subprocess.run([str(root/'dispatch')],check=True)
