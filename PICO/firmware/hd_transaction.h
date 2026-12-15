/* Included by sio_disk.c. D2-D4 cold-boot transaction, core 0 only.
 * Pending patch must match every original sector. Rename to armed journal
 * BEFORE any mutation. Armed journal at boot means interrupted apply:
 * roll back, never replay forward. Invalid journal blocks mounting.
 */
#ifdef ATARI_PICOHD
/* Keep pending/armed names in the same directory for FatFs rename.
 * V0.5.1 used UPDATE; recover there too, but never accept both generations. */
#define HD_PENDING "0:/TEMP/HDWRITE.PND"
#define HD_ARMED "0:/TEMP/HDWRITE.JRN"
#define HD_LEGACY_PENDING "0:/UPDATE/HDWRITE.PND"
#define HD_LEGACY_ARMED "0:/UPDATE/HDWRITE.JRN"
#define HD_TEMP "0:/TEMP/HDPART.TMP"
#define HD_LIMIT 512u
#define HD_HDR 148u
#define HD_REC 524u
static bool hd_recovery_fault;
static unsigned hd_boot_result; /* 0 idle, 1 applied, 2 rolled back */
static const char *hd_detail="NONE";
/* Core 0 only, non-reentrant. Avoid exceeding the Pico's main stack during
 * nested FatFs operations. The working buffers are not persistent state. */
static FIL hd_journal_file;
static uint8_t hd_h[HD_HDR],hd_r[HD_REC],hd_cur[256],hd_verify[256];
static uint16_t hd_seen[HD_LIMIT];
const char *sio_disk_patch_detail(void){return hd_detail;}
static uint32_t hd_crc(const uint8_t *p,unsigned n){
    uint32_t c=~0u;while(n--){c^=*p++;for(unsigned i=0;i<8;i++)c=(c>>1)^((c&1)?0xedb88320u:0);}return ~c;
}
static bool hd_read(FIL *f,void *p,UINT n){
    UINT done=0;return f_read(f,p,n,&done)==FR_OK&&done==n;
}
static bool hd_target(unsigned unit){
    if(unit<2||unit>4)return false;
    disk_unit *d=get_unit(unit);return d&&d->mounted&&d->writable&&d->file==&hard_image&&d->geom.sector_size==256;
}
static bool hd_raw_write(unsigned unit,unsigned sec,const uint8_t *p,uint16_t len){
    disk_unit *d=get_unit(unit);uint64_t pos;uint16_t need;UINT n=0;
    if(!hd_target(unit)||sec==2||sec==3||!atr_sector(&d->geom,sec,&pos,&need)||need!=len)return false;
    pos+=d->base;
    return f_lseek(d->file,(FSIZE_t)pos)==FR_OK&&f_write(d->file,p,len,&n)==FR_OK&&n==len&&
           f_sync(d->file)==FR_OK&&read_sector(d,(FSIZE_t)pos,hd_verify,len)&&!memcmp(p,hd_verify,len);
}
static bool hd_record_ok(unsigned unit,const uint8_t *r){
    unsigned sec=r[0]|((unsigned)r[1]<<8),len=r[2]|((unsigned)r[3]<<8);
    disk_unit *d=get_unit(unit);
    if(sec<1||sec>d->geom.sectors||sec==2||sec==3||len!=(sec==1?128:256)||
        hd_le32(r+4)!=hd_crc(r+12,len)||hd_le32(r+8)!=hd_crc(r+268,len))return false;
    if(sec==1)for(unsigned i=0;i<128;i++)
        if(!((i>=13&&i<=14)||(i>=18&&i<=21)||i==38)&&r[12+i]!=r[268+i])return false;
    return true;
}
/* Full preflight before writes; mode 0=verify only, 1=apply, 2=rollback.
 * Mode 3 (test builds only): apply one changed sector, leave armed journal.
 * Torn sector not equal to either recorded version => fail closed.
 */
/* Legacy PHDJ051 NUL is permanently bound to D4; new tags bind D2/D3.
 * Expected unit comes from HDBEGIN for live validation. Boot recovery
 * uses the CRC-protected on-disk tag, not volatile state. */
static bool hd_patch(const char *path,unsigned mode,unsigned expected_unit){
    hd_detail="TARGET";
#ifndef ATARI_HD_ROLLBACK_TEST
    if(mode>2)return false;
#else
    if(mode>3)return false;
#endif
    FIL *j=&hd_journal_file;
    uint8_t *h=hd_h,*r=hd_r,*cur=hd_cur;
    uint16_t len;
    hd_detail="OPEN";
    if(f_open(j,path,FA_READ)!=FR_OK)return false;
    bool ok=false;unsigned count=0;bool boot_record=false;
    hd_detail="HEADER_READ";
    if(!hd_read(j,h,HD_HDR))goto done;
    hd_detail="MAGIC";
    unsigned unit=0;
    if(!memcmp(h,"PHDJ051",8))unit=4;
    else if(!memcmp(h,"PHDJ0572",8))unit=2;
    else if(!memcmp(h,"PHDJ0573",8))unit=3;
    else goto done;
    hd_detail="HEADER_CRC";
    if(hd_le32(h+144)!=hd_crc(h,144))goto done;
    hd_detail="TARGET";
    if((expected_unit&&unit!=expected_unit)||(mode==3&&unit!=4)||!hd_target(unit))goto done;
    hd_detail="GEOMETRY";
    if(hd_le32(h+8)!=get_unit(unit)->geom.sectors)goto done;
    count=hd_le32(h+12);
    hd_detail="LENGTH";
    if(!count||count>HD_LIMIT||(mode==3&&count<2)||f_size(j)!=HD_HDR+(FSIZE_t)count*HD_REC)goto done;
    hd_detail="BOOT_READ";
    if(!sio_disk_read_pc(unit,1,cur,&len)||len!=128)goto done;
    hd_detail="BOOT_FORMAT";
    if(h[16+7]!=0x80||h[16+32]!=0x20)goto done;
    hd_detail="STALE_BOOT";
    if(mode!=2&&memcmp(cur,h+16,128))goto done;
    hd_detail="DISK_ID";
    if(mode==2&&(memcmp(cur+22,h+16+22,8)||cur[39]!=h[16+39]||memcmp(cur,h+16,9)))goto done;
    for(unsigned i=0;i<count;i++){
        hd_detail="RECORD_READ";
        if(!hd_read(j,r,HD_REC))goto done;
        hd_detail="RECORD_INVALID";
        if(!hd_record_ok(unit,r))goto done;
        unsigned sec=r[0]|((unsigned)r[1]<<8),n=r[2]|((unsigned)r[3]<<8);
        hd_detail="DUPLICATE";
        for(unsigned k=0;k<i;k++)if(hd_seen[k]==sec)goto done;
        hd_seen[i]=(uint16_t)sec;
        hd_detail="BOOT_RECORD";
        if(sec==1){if(memcmp(r+12,h+16,128))goto done;boot_record=true;}
        hd_detail="SECTOR_READ";
        if(!sio_disk_read_pc(unit,sec,cur,&len)||len!=n)goto done;
        hd_detail="STALE_SECTOR";
        if(memcmp(cur,r+12,n)&&(mode!=2||memcmp(cur,r+268,n)))goto done;
    }
    hd_detail="NO_BOOT_RECORD";
    if(!boot_record)goto done;
    if(mode){
        hd_detail="SEEK";
        if(f_lseek(j,HD_HDR)!=FR_OK)goto done;
        for(unsigned i=0;i<count;i++){
            hd_detail="REPLAY_READ";
            if(!hd_read(j,r,HD_REC)||!hd_record_ok(unit,r))goto done;
            hd_detail="REPLAY_WRITE";
            uint16_t n=(uint16_t)(r[2]|((unsigned)r[3]<<8));
            if(mode==3&&(!memcmp(r+12,r+268,n)||hd_seen[i]!=1)){
                hd_detail="TEST_FIRST_RECORD";goto done;
            }
            if(!hd_raw_write(unit,hd_seen[i],r+(mode==2?12:268),n))goto done;
            if(mode==3)break; /* f_sync and readback completed; do not delete journal */
        }
    }
    ok=true;hd_detail="OK";
done:
    if(f_close(j)!=FR_OK){ok=false;hd_detail="CLOSE";}
    return ok;
}
static int hd_exists(const char *p){
    FILINFO i;FRESULT r=f_stat(p,&i);
    if(r==FR_NO_FILE||r==FR_NO_PATH)return 0;
    return r==FR_OK&&!(i.fattrib&AM_DIR)?1:-1;
}
bool sio_disk_patch_drive_available(unsigned unit){
#ifdef ATARI_HD_EXPERIMENTAL_WRITE
    return !hd_recovery_fault&&hd_target(unit)&&hd_exists(HD_PENDING)==0&&hd_exists(HD_ARMED)==0&&
           hd_exists(HD_LEGACY_PENDING)==0&&hd_exists(HD_LEGACY_ARMED)==0;
#else
    (void)unit;return false;
#endif
}
bool sio_disk_patch_available(void){
    return sio_disk_patch_drive_available(2)||sio_disk_patch_drive_available(3)||sio_disk_patch_drive_available(4);
}
bool sio_disk_patch_prepare(unsigned unit){
    if(!sio_disk_patch_drive_available(unit))return false;
    FRESULT r=f_mkdir("0:/TEMP");
    if(r!=FR_OK&&r!=FR_EXIST)return false;
    FILINFO info;
    return f_stat("0:/TEMP",&info)==FR_OK&&(info.fattrib&AM_DIR)&&hd_exists(HD_TEMP)==0;
}
bool sio_disk_patch_validate(const char *p,unsigned unit){hd_detail="UNAVAILABLE";return sio_disk_patch_drive_available(unit)&&hd_patch(p,0,unit);}
unsigned sio_disk_patch_result(void){return hd_boot_result;}
bool sio_disk_patch_fault(void){return hd_recovery_fault;}
static bool hd_boot_recover(void){
    int pending=hd_exists(HD_PENDING),armed=hd_exists(HD_ARMED);
    int legacy_pending=hd_exists(HD_LEGACY_PENDING),legacy_armed=hd_exists(HD_LEGACY_ARMED);
    if(pending<0||armed<0||legacy_pending<0||legacy_armed<0||
       pending+armed+legacy_pending+legacy_armed>1)goto bad;
    const char *pp=legacy_pending?HD_LEGACY_PENDING:HD_PENDING;
    const char *jp=legacy_pending||legacy_armed?HD_LEGACY_ARMED:HD_ARMED;
    if(armed||legacy_armed){
        if(!hd_patch(jp,2,legacy_armed?4:0)||f_unlink(jp)!=FR_OK)goto bad;
        hd_boot_result=2;
    }else if(pending||legacy_pending){
#ifdef ATARI_HD_EXPERIMENTAL_WRITE
        if(!hd_patch(pp,0,legacy_pending?4:0)||f_rename(pp,jp)!=FR_OK||
           !hd_patch(jp,1,legacy_pending?4:0)||f_unlink(jp)!=FR_OK)goto bad;
        hd_boot_result=1;
#else
        goto bad;
#endif
    }
    /* An incomplete upload never modified the disk. Remove only our own
       unarmed temporary name, after resolving every journal. */
    int temp=hd_exists(HD_TEMP);
    if(temp<0||(temp&&f_unlink(HD_TEMP)!=FR_OK))goto bad;
    return true;
bad:
    hd_recovery_fault=true;return false;
}
bool sio_disk_patch_arm_test(void){
#ifdef ATARI_HD_ROLLBACK_TEST
    if(hd_recovery_fault||hd_exists(HD_PENDING)!=1||hd_exists(HD_ARMED)!=0||
       hd_exists(HD_LEGACY_PENDING)!=0||hd_exists(HD_LEGACY_ARMED)!=0)return false;
    hd_boot_result=0;
    if(hd_patch(HD_PENDING,0,4)&&f_rename(HD_PENDING,HD_ARMED)==FR_OK&&
       hd_patch(HD_ARMED,3,4))return true;
    hd_recovery_fault=true;return false;
#else
    return false;
#endif
}
bool sio_disk_patch_apply_pending(void){
#ifdef ATARI_HD_EXPERIMENTAL_WRITE
    if(hd_recovery_fault||hd_exists(HD_PENDING)!=1||hd_exists(HD_ARMED)!=0||
       hd_exists(HD_LEGACY_PENDING)!=0||hd_exists(HD_LEGACY_ARMED)!=0)return false;
    hd_boot_result=0;
    return hd_boot_recover()&&hd_boot_result==1;
#else
    return false;
#endif
}
#else
static bool hd_boot_recover(void){return true;}
bool sio_disk_patch_arm_test(void){return false;}
bool sio_disk_patch_apply_pending(void){return false;}
bool sio_disk_patch_available(void){return false;}
bool sio_disk_patch_drive_available(unsigned unit){(void)unit;return false;}
bool sio_disk_patch_prepare(unsigned unit){(void)unit;return false;}
unsigned sio_disk_patch_result(void){return 0;}
bool sio_disk_patch_validate(const char *p,unsigned unit){(void)p;(void)unit;return false;}
bool sio_disk_patch_fault(void){return false;}
const char *sio_disk_patch_detail(void){return "UNSUPPORTED";}
#endif
