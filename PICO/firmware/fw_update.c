/* Experimental RP2350 A/B updater. Core 0 exclusively owns FatFs.
 * Never writes the active partition. Requires a project-generated package.
 * Reference: Raspberry Pi pico-examples/pico_w/wifi/ota_update (BSD-3-Clause).
 */
#include <string.h>
#include "pico/stdlib.h"
#include "pico/bootrom.h"
#include "pico/flash.h"
#include "pico/sha256.h"
#include "boot/picobin.h"
#include "boot/picoboot.h"
#include "boot/uf2.h"
#include "hardware/regs/addressmap.h"
#include "ff.h"
#include <stdatomic.h>
#include "fw_update.h"

#define SLOT_A (XIP_BASE + 0x10000u)
#define SLOT_B (XIP_BASE + 0x110000u)
#define SLOT_SIZE 0x100000u
#ifdef ATARI_WIFI
#define MAX_IMAGE SLOT_SIZE
#else
#define MAX_IMAGE (256u * 1024u)
#endif
#define SECTOR 4096u
#define CONFIRM 0xa55au
enum { NONE, CHECKING, VALID, REJECTED, WRITING, STAGED, FAILED };
enum { E_FILE=1, E_FORMAT, E_VERSION, E_HASH, E_PARTITION, E_CORE,
       E_FLASH, E_VERIFY, E_DISABLED, E_BOOT };
/* Retained in the linked image and used by the package generator. */
static volatile const uint8_t build_tag[16] = {
#ifdef ATARI_WIFI
    'A','T','A','R','I','S','I','O','-','W','2','3','5',
#else
    'A','T','A','R','I','S','I','O','-','R','P','2','3',
#endif
    ATARI_FW_MAJOR,ATARI_FW_MINOR,ATARI_FW_PATCH
};
#ifdef ATARI_WIFI
static uint8_t first[SECTOR] __attribute__((aligned(4)));
static uint8_t block[SECTOR+15] __attribute__((aligned(4)));
static uint8_t expected[32];
static FIL stream;
static pico_sha256_state_t rolling;
static bool opened,hashing;
#else
static uint8_t image[MAX_IMAGE] __attribute__((aligned(4)));
#endif
static uint8_t work[SECTOR] __attribute__((aligned(4)));
static uint8_t verify[SECTOR] __attribute__((aligned(4)));
static atomic_bool core_ready, pause_requested, paused;
static unsigned state, error, phase;
static uint32_t size, target, offset, done;
static uint8_t candidate[3];
static bool tick_pending, reboot_pending, boot_ok;

void fw_core1_init(void) {
    atomic_store(&core_ready,flash_safe_execute_core_init());
}
void fw_core1_checkpoint(void) {
    if (atomic_load(&pause_requested)) {
        atomic_store(&paused,true);
        while (atomic_load(&pause_requested)) sleep_ms(1);
        atomic_store(&paused,false);
    }
}
static bool wait_core(bool pause) {
    uint64_t end=time_us_64()+2000000;
    while (!(pause ? atomic_load(&paused) : atomic_load(&core_ready))) {
        if(time_us_64()>=end) return false;
        sleep_ms(1);
    }
    return true;
}
void fw_boot_accept(bool disk_mounted) {
    boot_info_t info={0};
    boot_ok=disk_mounted && wait_core(false) &&
        rom_get_boot_info(&info) && (info.partition==0 || info.partition==1);
    if (!boot_ok) { error=E_BOOT; return; }
    if (rom_get_last_boot_type()==BOOT_TYPE_FLASH_UPDATE) {
        atomic_store(&pause_requested,true);
        if (!wait_core(true) || rom_explicit_buy(work,sizeof work)!=0) {
            boot_ok=false; error=E_BOOT;
        }
        atomic_store(&pause_requested,false);
    }
}
static uint32_t le32(const uint8_t *p) {
    return (uint32_t)p[0]|((uint32_t)p[1]<<8)|((uint32_t)p[2]<<16)|((uint32_t)p[3]<<24);
}
static unsigned version(const uint8_t *p) {
    return ((unsigned)p[0]<<16)|((unsigned)p[1]<<8)|p[2];
}
static bool select_target(void) {
    boot_info_t info={0}; resident_partition_t part;
    if(!boot_ok || !rom_get_boot_info(&info) || rom_get_b_partition(0)!=1) return false;
    if(info.partition!=0 && info.partition!=1) return false;
    uint32_t active=info.partition==0?SLOT_A:SLOT_B;
    uint32_t other=info.partition==0?SLOT_B:SLOT_A;
    if((uintptr_t)rom_flash_runtime_to_storage_addr(XIP_BASE)!=active) return false;
    if(rom_get_uf2_target_partition(work,sizeof work,RP2350_ARM_S_FAMILY_ID,&part)<0) return false;
    uint32_t loc=part.permissions_and_location;
    uint32_t start=XIP_BASE+(((loc&PICOBIN_PARTITION_LOCATION_FIRST_SECTOR_BITS)>>PICOBIN_PARTITION_LOCATION_FIRST_SECTOR_LSB)*SECTOR);
    uint32_t end=XIP_BASE+((((loc&PICOBIN_PARTITION_LOCATION_LAST_SECTOR_BITS)>>PICOBIN_PARTITION_LOCATION_LAST_SECTOR_LSB)+1)*SECTOR);
    if(start!=other || end!=other+SLOT_SIZE || size>SLOT_SIZE) return false;
    target=start; return true;
}
static void reject(unsigned e) { error=e; state=REJECTED; }
static void preflight(void) {
    static FIL file; UINT n; uint8_t header[48]; uint8_t installed[3];
    size=0; done=0; target=0; error=0; memset(candidate,0,3);
    if(f_open(&file,"0:/UPDATE/ATARISIO.UPD",FA_READ)!=FR_OK) { state=NONE; error=E_FILE; return; }
    if(f_read(&file,header,sizeof header,&n)!=FR_OK || n!=sizeof header ||
       memcmp(header,"ATUP2350",8)!=0 || header[11]!=1) {
        f_close(&file); reject(E_FORMAT); return;
    }
    memcpy(candidate,header+8,3);
    size=le32(header+12);
    if(size==0 || size>MAX_IMAGE || size%SECTOR || f_size(&file)!=sizeof header+size) {
        f_close(&file); reject(E_FORMAT); return;
    }
    for(unsigned i=0;i<3;i++) installed[i]=build_tag[13+i];
    if(version(candidate)<=version(installed)) { f_close(&file); reject(E_VERSION); return; }
#ifdef ATARI_WIFI
    // Scan the full image including markers split across two sectors.
    pico_sha256_state_t sha;sha256_result_t digest;
    if(pico_sha256_start_blocking(&sha,SHA256_BIG_ENDIAN,false)!=PICO_OK){
        f_close(&file);reject(E_HASH);return;
    }
    unsigned matches=0;
    bool ok=true;
    for(unsigned pos=0;pos<size;pos+=SECTOR){
        if(f_read(&file,block+15,SECTOR,&n)!=FR_OK||n!=SECTOR){ok=false;break;}
        pico_sha256_update_blocking(&sha,block+15,SECTOR);
        for(unsigned i=pos?0:15;i<SECTOR;i++){
            unsigned j=0;while(j<13&&block[i+j]==build_tag[j])j++;
            if(j==13){
                if(memcmp(block+i+13,candidate,3))ok=false;
                matches++;
            }
        }
        memcpy(block,block+SECTOR,15);
    }
    pico_sha256_finish(&sha,&digest);
    if(f_close(&file)!=FR_OK||!ok||matches!=1){reject(E_FORMAT);return;}
    if(memcmp(digest.bytes,header+16,32)){reject(E_HASH);return;}
    memcpy(expected,digest.bytes,32);
#else
    if(f_read(&file,image,size,&n)!=FR_OK || n!=size) { f_close(&file); reject(E_FILE); return; }
    if(f_close(&file)!=FR_OK) { reject(E_FILE); return; }
    /* Match the candidate's embedded project/version marker, not just its filename. */
    unsigned matches=0;
    for(uint32_t i=0;i+16<=size;i++) {
        unsigned j=0; while(j<13 && image[i+j]==build_tag[j]) j++;
        if(j==13) {
            if(memcmp(image+i+13,candidate,3)!=0) { reject(E_VERSION); return; }
            matches++;
        }
    }
    if(matches!=1) { reject(E_FORMAT); return; }
    pico_sha256_state_t sha; sha256_result_t digest;
    if(pico_sha256_start_blocking(&sha,SHA256_BIG_ENDIAN,false)!=PICO_OK) { reject(E_HASH); return; }
    pico_sha256_update_blocking(&sha,image,size);
    pico_sha256_finish(&sha,&digest);
    if(memcmp(digest.bytes,header+16,32)!=0) { reject(E_HASH); return; }
#endif
    if(!select_target()) { reject(E_PARTITION); return; }
    state=VALID;
}
static int flash_op(unsigned op,uint32_t addr,uint8_t *buf) {
    cflash_flags_t flags={.flags=(op<<CFLASH_OP_LSB)|
        (CFLASH_SECLEVEL_VALUE_SECURE<<CFLASH_SECLEVEL_LSB)|
        (CFLASH_ASPACE_VALUE_STORAGE<<CFLASH_ASPACE_LSB)};
    return rom_flash_op(flags,addr,SECTOR,buf);
}
static void fail(unsigned e) {
#ifdef ATARI_WIFI
    if(hashing){sha256_result_t d;pico_sha256_finish(&rolling,&d);hashing=false;}
    if(opened){f_close(&stream);opened=false;}
#endif
    error=e; state=FAILED; atomic_store(&pause_requested,false);
}
static void program_step(void) {
#if ATARI_UPDATE_FLASH
    if(phase==0) {
        if(!select_target()) { fail(E_PARTITION); return; }
        atomic_store(&pause_requested,true);
        if(!wait_core(true)) { fail(E_CORE); return; }
#ifdef ATARI_WIFI
        if(f_open(&stream,"0:/UPDATE/ATARISIO.UPD",FA_READ)!=FR_OK){fail(E_FILE);return;}
        opened=true;UINT n;
        if(f_lseek(&stream,48)!=FR_OK||f_read(&stream,first,SECTOR,&n)!=FR_OK||n!=SECTOR){fail(E_FILE);return;}
        if(pico_sha256_start_blocking(&rolling,SHA256_BIG_ENDIAN,false)!=PICO_OK){fail(E_HASH);return;}
        hashing=true;pico_sha256_update_blocking(&rolling,first,SECTOR);
#endif
        /* Invalidate old inactive image before changing any of its data. */
        if(flash_op(CFLASH_OP_VALUE_ERASE,target,NULL)!=0) { fail(E_FLASH); return; }
        offset=SECTOR; phase=1; return;
    }
    if(offset>=size) offset=0; /* publish the image's first sector last */
#ifdef ATARI_WIFI
    uint8_t *payload=offset?block:first;
    if(offset){
        UINT n;
        if(f_read(&stream,block,SECTOR,&n)!=FR_OK||n!=SECTOR){fail(E_FILE);return;}
        pico_sha256_update_blocking(&rolling,block,SECTOR);
    }else{
        sha256_result_t d;pico_sha256_finish(&rolling,&d);hashing=false;
        opened=false;
        if(f_close(&stream)!=FR_OK||memcmp(d.bytes,expected,32)){fail(E_HASH);return;}
    }
#else
    uint8_t *payload=image+offset;
#endif
    if(offset && flash_op(CFLASH_OP_VALUE_ERASE,target+offset,NULL)!=0) { fail(E_FLASH); return; }
    if(flash_op(CFLASH_OP_VALUE_PROGRAM,target+offset,payload)!=0) { fail(E_FLASH); return; }
    if(flash_op(CFLASH_OP_VALUE_READ,target+offset,verify)!=0 ||
        memcmp(verify,payload,SECTOR)!=0) { fail(E_VERIFY); return; }
    done+=SECTOR;
    if(offset==0) {
        state=STAGED;
        /* Hold USB and disks until explicit reboot. */
    } else offset+=SECTOR;
#else
    fail(E_DISABLED);
#endif
}
bool fw_busy(void) { return state==WRITING || state==STAGED; }
/* Core 0 only; caller excludes flash maintenance. Never reuse a cached
 * preflight image after the package file has been changed. */
void fw_invalidate_package(void) {
    if(fw_busy())return;
    state=NONE;error=0;size=0;done=0;target=0;tick_pending=false;
    memset(candidate,0,sizeof candidate);
}
bool fw_command(uint8_t cmd,uint16_t aux,uint8_t r[16]) {
    if(cmd==0x46 && aux==0) {
        if(!fw_busy() && state!=CHECKING) { state=CHECKING; tick_pending=true; }
    } else if(cmd==0x47 && aux==CONFIRM) {
        if(state==VALID) {
#if ATARI_UPDATE_FLASH
            state=WRITING; done=0; phase=0; error=0; tick_pending=true;
#else
            fail(E_DISABLED);
#endif
        }
    } else if(cmd==0x48 && aux==0) {
        if(state==WRITING) tick_pending=true;
    } else if(cmd==0x4a && aux==CONFIRM) {
        if(state==STAGED) reboot_pending=true;
    } else return false;
    memset(r,0,16); memcpy(r,"FWUP",4);
    r[4]=1; r[5]=(uint8_t)state; r[6]=(uint8_t)error;
    r[7]=(uint8_t)(size ? (done*100u/size) : 0);
    for(unsigned i=0;i<3;i++) r[8+i]=build_tag[13+i];
    memcpy(r+11,candidate,3);
    r[14]=ATARI_UPDATE_FLASH?1:0;
    return true;
}
void fw_tick(void) {
    if(reboot_pending) {
        reboot_pending=false;
        if(rom_reboot(REBOOT2_FLAG_REBOOT_TYPE_FLASH_UPDATE,500,target,0)!=0) fail(E_BOOT);
        else while(true) tight_loop_contents();
    }
    if(!tick_pending) return;
    tick_pending=false;
    if(state==CHECKING) preflight();
    else if(state==WRITING) program_step();
}
