"""Drive the actual firmware dispatcher with mock clock and disk APIs."""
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
#define ATARI_FW_PATCH 7
static uint64_t mock_time;
#define time_us_64() mock_time
typedef unsigned FIL,FRESULT,UINT;
typedef struct {unsigned fattrib;} FILINFO;
enum {FR_OK,FR_NO_FILE,AM_DIR,AM_HID,AM_RDO,AM_SYS};
#include <string.h>
enum { FR_EXIST=8, FA_WRITE=2, FA_CREATE_NEW=4, FA_READ=1 };
static bool updates;
static unsigned opens,renames,unlinks,collision_count,open_error;
static FRESULT mock_open(const char *path,unsigned flags){
    assert(flags==(FA_WRITE|FA_CREATE_NEW));
    assert(!strcmp(path,opens?"0:/UPDATE/UPD00001.TMP":"0:/UPDATE/SERPART.TMP"));
    return ++opens<=collision_count?FR_EXIST:open_error;
}
#define f_open(f,p,m) mock_open(p,m)
#define f_close(...) 0
#define f_read(...) 1
#define f_write(...) 1
#define f_sync(...) 0
#define f_size(...) 0
#define f_unlink(p) (assert(!strcmp(p,"0:/UPDATE/UPD00001.TMP")),unlinks++,0)
#define f_rename(p,d) (assert(!strcmp(p,"0:/UPDATE/UPD00001.TMP")&&!strcmp(d,"0:/UPDATE/ATARISIO.UPD")),renames++,0)
#define f_stat(...) FR_NO_FILE
#define fw_invalidate_package()
#define PC_MIDI_DIR "0:/MIDI/"
#define XFER_DIR "0:/TRANSFER/"
#define transfer_area_entry(...) 1
#define pc_midi_name(...) false
#define transfer_safe_name(...) false
#define xfer_name(raw,safe) (memcpy(safe,raw,13),true)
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
#include "pc_files.c"

static void check(const char *request,const char *expected){
    char cmd[300],reply[544];
    strcpy(cmd,request);
    pc_network(cmd,reply,true,updates);
    if(strcmp(reply,expected)){
        fprintf(stderr,"%s expected %s got %s\n",request,expected,reply);
        assert(false);
    }
}
int main(void){
    uint8_t buf[8];
    assert(pc_sync_reply(1,true,buf));
    check("PING","PICO-PC 2\n");
    check("HDBEGIN 2","GEOM 65535 256\n");
    assert(hd_unit==2);
    check("HDEND","OK\n");
    pc_network_end();
    check("PING","PICO-PC 2\n");
    check("HDBEGIN 2","GEOM 65535 256\n");
    assert(pc_files_busy());
    pc_network_end();
    assert(!hd_unit);
    check("HDBEGIN 2","GEOM 65535 256\n");
    mock_time=11000000;pc_files_poll();assert(!hd_unit);
    check("PING","ERR SYNC STALE\n");
    assert(pc_sync_reply(0,true,buf));
    check("PING","PICO-PC 2\n");
    const char *put="PUTR UPDATE ATARISIO.UPD 4144 00000000";
    check(put,"ERR DISABLED\n");
    assert(!opens);
    updates=true;collision_count=1;
    check(put,"OK\n");
    assert(opens==2&&active);
    check("ABORT","OK\n");
    assert(!active&&unlinks==1&&!renames);
    opens=0;
    check(put,"OK\n");
    mock_time+=11000000;
    pc_files_poll();
    assert(!active&&unlinks==2&&!renames);
    assert(pc_sync_reply(0,true,buf));
    opens=0;collision_count=0;open_error=7;
    check(put,"ERR STAGE FATFS 7 0:/UPDATE/SERPART.TMP\n");
    assert(!active&&opens==1&&unlinks==2&&!renames);
    opens=0;collision_count=1;open_error=0;
    check(put,"OK\n");
    offset=size;crc=~want_crc; /* simulate completed DATA blocks */
    check("END","OK\n");
    assert(renames==1&&!active);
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
    for header in ('pico/stdlib.h','ff.h','fw_update.h',
                   'sio_disk.h','xfer_name.h','transfer_dir.h'):
        (root/header).parent.mkdir(exist_ok=True,parents=True)
        (root/header).touch()
    (root/'pc_files.c').write_bytes((fw/'pc_files.c').read_bytes())
    (root/'dispatch.c').write_text(test)
    subprocess.run(['cc','-std=c11','-fsanitize=undefined','-I',str(root),'-I',str(fw),
                    str(root/'dispatch.c'),'-o',str(root/'dispatch')],check=True)
    subprocess.run([str(root/'dispatch')],check=True)
